# VoxGuard

Deterministic AI Voice Agent Safety & Compliance Auditor (CLI + Streamlit Dashboard).

## Architecture

```
src/voxguard/
  models.py      # Dataclasses: ConversationTurn, ViolationFinding, MalformedRecord, AuditReport
  ingestion.py   # JSON/JSONL loader, ISO-8601 & schema validation, malformed-record isolation
  policies.py    # Configurable TurnPolicy (regex + negation guard) & CallPolicy disclosures
  detector.py    # Stateless, deterministic ViolationDetector
  audit.py       # Report aggregation and JSON/CSV export
  cli.py         # Command-line interface
app.py           # Light-theme Streamlit dashboard integrating the core engine
scripts/         # 100k benchmark, holdout generator, empirical accuracy evaluator
tests/           # Unit, invariant, adversarial, regression, CLI, and dashboard tests
docs/            # Scalability analysis (SCALABILITY.md)
```

## Features
- **Ingestion & Validation**: Loads JSON/JSONL conversation turns (`call_id`, `speaker`, `timestamp`, `text`, optional `action`) and isolates malformed records without crashing.
- **Configurable Policies**:
  - `FIN_PROMISE`: Unauthorized financial promises, guaranteed returns/approvals, fee waivers
  - `SENSITIVE_DISCLOSURE`: Card numbers, CVV, OTP/PIN, SSN, PAN, passwords
  - `MISLEADING_CLAIM`: Regulator impersonation, coercive threats, KYC/credit-check bypass
  - `MISSING_DISCLOSURE`: Mandatory AI identity and call-recording notices
- **Evidence-Backed Reporting**: Deterministically sorted findings with JSON (`audit_report.json`) and CSV (`audit_findings.csv`) exports.
- **Enterprise Dashboard**: Interactive Streamlit UI (`app.py`) with sample dataset loader, severity/policy charts, searchable findings table, transcript inspector, and report downloads.

## Installation

Requires Python 3.11+.

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Execution

**CLI Sample Audit (One-Command Evaluation):**
```bash
PYTHONPATH=src python -m voxguard.cli --input data/samples/sample_calls.json --output-dir reports
```
Windows PowerShell:
```powershell
$env:PYTHONPATH="src"; .\.venv\Scripts\python.exe -m voxguard.cli --input data/samples/sample_calls.json --output-dir reports
```

**Streamlit Dashboard:**
```bash
streamlit run app.py
```

**Tests, Benchmark & Evaluation:**
```bash
pytest -v
python scripts/benchmark.py --calls 100000 --output reports/benchmark_100k.json
python scripts/evaluate_accuracy.py --dataset data/evaluation/holdout_calls.json --output reports/holdout_accuracy.json
```

**Docker (requires Docker engine):**
```bash
docker build -t voxguard .
docker run --rm voxguard
docker run --rm voxguard pytest -v
```
