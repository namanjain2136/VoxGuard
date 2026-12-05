# Yubi Engineering Campus Challenge — Submission

**Candidate Name:** Naman Jain  
**Roll Number:** 23BCE1964  
**Institution:** VIT Chennai  
**Selected Problem:** Problem 4 — AI Voice Agent Safety & Invariant Verification  
**GitHub Repository:** https://github.com/namanjain2136/VoxGuard  
**Base Commit SHA:** `7550a63` *(update after final commit)*  

---

## 1. Problem Definition
Financial enterprises deploying AI voice agents face strict regulatory and reputational risk when agents make unauthorized financial promises, leak sensitive credentials/PII, impersonate regulators, or omit mandatory disclosures. Manual call QA does not scale, while LLM-based auditors add latency, cost, and non-determinism. VoxGuard addresses this by providing a deterministic, evidence-backed compliance auditing engine for voice agent transcripts.

## 2. Solution Approach with Use Case
VoxGuard ingests JSON/JSONL call transcripts (`call_id`, `speaker`, `timestamp`, `text`, optional `action`), validates schema integrity, and evaluates calls against four configurable policy categories: `FIN_PROMISE` (unauthorized guarantees/waivers), `SENSITIVE_DISCLOSURE` (card numbers, CVV, OTP/PIN, SSN, PAN, passwords), `MISLEADING_CLAIM` (regulatory impersonation, coercion, KYC bypass), and `MISSING_DISCLOSURE` (AI identity and call-recording notices).  
**Use Case:** A fintech compliance team runs VoxGuard on daily voice-bot logs via CLI or dashboard to isolate malformed records, flag risky calls with exact transcript evidence, and export JSON/CSV audit trails.

## 3. User Interface Design
The Streamlit dashboard (`app.py`, light enterprise theme in `.streamlit/config.toml`) integrates the core `voxguard` package without duplicating detection logic. Users can upload JSON/JSONL datasets or click **Load Sample**, optionally upload policy overrides, view KPI metrics (Total, Flagged, Clean Calls, Violations), inspect severity and policy distributions, filter findings via full-text search and multiselects, inspect full call transcripts with flagged turns highlighted, and download JSON/CSV reports.

## 4. System Architecture and Technical Approach
VoxGuard uses a modular Python 3.11+ `src/` layout with zero external runtime dependencies for the core engine:
- `models.py`: Immutable `ConversationTurn`, `ViolationFinding`, `MalformedRecord`, `IngestionResult`, and `AuditReport` dataclasses.
- `ingestion.py`: JSON/JSONL parsing, ISO-8601 timestamp validation, malformed-record isolation, and deterministic per-call turn sorting.
- `policies.py`: Compiled regex `PatternRule` (with optional `ignore_if_preceded_by` negation guard) and `CallPolicy` disclosure checks, overridable via JSON config.
- `detector.py`: Stateless `ViolationDetector` emitting deterministically sorted findings.
- `audit.py` & `cli.py`: Summary aggregation, JSON/CSV export, and CLI entrypoint.

## 5. Invariants, Concurrency and Edge Conditions
Automated invariant tests (`tests/test_invariants.py`) verify: (1) every finding references a registered `policy_id`, (2) every finding includes non-empty evidence and explanation, (3) clean calls produce zero findings, (4) malformed records are explicitly isolated and reported, and (5) repeated runs on identical input produce byte-identical output. Adversarial tests (`tests/test_adversarial.py`) cover mixed case, tabs/newlines, empty inputs, multi-violation turns, corrupt JSON, and customer-only calls. Call evaluation is stateless by `call_id`, enabling straightforward parallelization.

## 6. Empirical Benchmarks and Performance Metrics
- **Test Suite:** `pytest -v` passed **27/27 tests** (`3.45 s`) covering ingestion, policies, invariants, adversarial cases, CLI, evaluation regressions, and Streamlit `AppTest`.
- **100K Scale Benchmark** (`scripts/benchmark.py`, 100,000 synthetic 3-turn calls / 300,000 turns on Python 3.14.6, Windows 11): **11.5145 s** total runtime, **8,684.72 calls/sec** (`26,054.17 turns/sec`), per-call latency `p50=0.0973 ms`, `p95=0.1994 ms`, `p99=0.2722 ms`.
- **Independent Holdout Evaluation** (`data/evaluation/holdout_calls.json`, 200 synthetic calls / 800 call-policy pairs, evaluated without tuning): **95.8% precision**, **87.69% recall**, **91.57% F1** (`TP=114, FP=5, TN=665, FN=16`).  
*Limitations:* All datasets are synthetic; they do not reflect production ASR noise, accents, or multi-speaker overlap, so production accuracy is not claimed. Docker (`Dockerfile`) could not be executed locally because no container runtime (`docker`/`podman`) is installed on this host.

## 7. Trade-off Analysis and Scalability Limits
Deterministic regex rules trade semantic recall on paraphrased violations (seen in the 16 holdout false negatives, e.g., `"card security digits"` without `"CVV"`) for sub-millisecond latency, zero API cost, and explainable evidence. At 10x scale (1M calls / 3M turns), bottlenecks shift to single-core execution (~115 s projected), full-file JSON loading in RAM, and monolithic JSON report serialization; practical next steps are `ProcessPoolExecutor` sharding by `call_id`, streaming JSONL ingestion, and NDJSON/CSV streaming export (detailed in `docs/SCALABILITY.md`).

## 8. AI Assistance Audit Log
**Tool Used:** Antigravity AI coding assistant (Google Deepmind) for scaffolding, test generation, and evaluation scripting; all test, benchmark, and evaluation runs were executed locally.  
**Defect Diagnosis & Fix:** Adversarial whitespace/punctuation testing exposed a regex defect in `src/voxguard/policies.py` where `cvv_exposure` and `otp_or_pin` used `(?:is|:|=)?`, failing on `"cVv Is: 999"` because both `"is"` and `":"` were present. Diagnosis confirmed the quantifier allowed only one separator. The pattern was updated to `(?:is(?:\s*[:=])?|[:=])?` and locked in with `test_case_and_whitespace_variations` (`tests/test_adversarial.py`). Empirical evaluation also surfaced negated-promise false positives and `"100% approved"` false negatives, fixed and guarded in `tests/test_evaluation_regression.py`.
