# VoxGuard Scalability Analysis

## 1. Measured 100K Benchmark Results

Measured via `scripts/benchmark.py --calls 100000 --output reports/benchmark_100k.json` on Python 3.14.6 (`Windows-11-10.0.26300-SP0`):

| Metric | Measured Value |
| --- | --- |
| Total Calls | 100,000 |
| Total Turns | 300,000 |
| Flagged Calls / Findings | 25,056 / 25,056 |
| Total Runtime | 11.5145 s |
| Throughput (Calls/sec) | 8,684.72 |
| Throughput (Turns/sec) | 26,054.17 |
| Latency p50 | 0.0973 ms |
| Latency p95 | 0.1994 ms |
| Latency p99 | 0.2722 ms |
| Latency mean / max | 0.1143 ms / 6.3186 ms |

## 2. Expected Bottlenecks at 10x Workload (1,000,000 Calls / 3,000,000 Turns)

1. **Single-Core CPU Execution**: `ViolationDetector.evaluate_all` evaluates calls sequentially on one Python thread (~115 s projected detection time alone, excluding ingestion/export).
2. **Full-File In-Memory Ingestion**: `load_file` reads the entire input file into memory (`read_text` + `json.loads`) and retains all `ConversationTurn` objects in `IngestionResult.conversations`. At 3M turns, peak RSS and Python GC overhead become significant.
3. **Repeated Regex Scans**: Every agent turn evaluates all turn-level `PatternRule` regexes sequentially, and `CallPolicy` scans agent turns across all disclosure patterns.
4. **Monolithic Report Serialization**: `AuditReport.to_dict()` and `json.dumps(..., indent=2)` materialize all findings in memory before writing to disk.

## 3. Practical Improvements (Without Unnecessary Infrastructure)

1. **Multiprocessing by `call_id` Shards**: Use `concurrent.futures.ProcessPoolExecutor` to evaluate call batches in parallel across CPU cores; each call is independent, requiring no shared state.
2. **Streaming JSONL Processing**: Process JSONL records in bounded batches or stream pre-grouped call records instead of holding 3M turns in memory simultaneously.
3. **Regex Pre-filtering & Early Disclosure Exit**: Add a fast combined alternation pre-check before running individual rules, and short-circuit `DisclosureRequirement` checks once satisfied in early turns.
4. **Streaming NDJSON / CSV Export**: Write findings incrementally to CSV/NDJSON instead of buffering a single large `audit_report.json` tree.
