"""VoxGuard Phase 2 — Enterprise Streamlit Safety & Compliance Dashboard."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import streamlit as st

# Ensure src/ is importable in both local and cloud deployments
ROOT_DIR = Path(__file__).resolve().parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from voxguard.audit import export_csv, export_json, run_audit  # noqa: E402
from voxguard.ingestion import load_file  # noqa: E402
from voxguard.models import AuditReport, IngestionResult, Severity, ViolationFinding  # noqa: E402
from voxguard.policies import load_policy_config  # noqa: E402

SAMPLE_DATASET_PATH = ROOT_DIR / "data" / "samples" / "sample_calls.json"

SEVERITY_COLORS = {
    "CRITICAL": "#DC2626",
    "HIGH": "#EA580C",
    "MEDIUM": "#D97706",
    "LOW": "#2563EB",
}


def _inject_styles() -> None:
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 1.75rem;
            padding-bottom: 2rem;
            max-width: 1280px;
        }
        div[data-testid="stMetric"] {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 14px 18px;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        }
        .vox-badge {
            display: inline-block;
            padding: 2px 10px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
            color: #FFFFFF;
        }
        .vox-card {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 16px 20px;
            margin-bottom: 12px;
        }
        .vox-evidence {
            background-color: #FEF2F2;
            border-left: 4px solid #DC2626;
            padding: 10px 14px;
            border-radius: 6px;
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            font-size: 0.88rem;
            color: #7F1D1D;
            word-break: break-word;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _execute_audit(
    raw_bytes: bytes,
    filename: str,
    policy_bytes: bytes | None = None,
) -> tuple[IngestionResult, AuditReport]:
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir) / filename
        tmp_path.write_bytes(raw_bytes)
        ingestion = load_file(tmp_path)

        config = None
        if policy_bytes is not None:
            cfg_path = Path(tmpdir) / "policy_override.json"
            cfg_path.write_bytes(policy_bytes)
            config = load_policy_config(cfg_path)

        report = run_audit(ingestion, config=config)
    return ingestion, report


def _render_exports(report: AuditReport) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        json_path = export_json(report, Path(tmpdir) / "audit_report.json")
        csv_path = export_csv(report, Path(tmpdir) / "audit_findings.csv")
        json_bytes = json_path.read_bytes()
        csv_bytes = csv_path.read_bytes()

    col1, col2 = st.columns(2)
    with col1:
        st.download_button(
            label="Download JSON Report",
            data=json_bytes,
            file_name="voxguard_audit_report.json",
            mime="application/json",
            width="stretch",
        )
    with col2:
        st.download_button(
            label="Download CSV Findings",
            data=csv_bytes,
            file_name="voxguard_audit_findings.csv",
            mime="text/csv",
            width="stretch",
        )


def _filter_findings(
    findings: list[ViolationFinding],
    query: str,
    severities: list[str],
    policies: list[str],
) -> list[ViolationFinding]:
    q = query.strip().lower()
    filtered: list[ViolationFinding] = []
    for f in findings:
        if severities and f.severity.value not in severities:
            continue
        if policies and f.policy_id not in policies:
            continue
        if q:
            haystack = " ".join(
                [f.call_id, f.policy_id, f.policy_name, f.speaker, f.evidence, f.explanation]
            ).lower()
            if q not in haystack:
                continue
        filtered.append(f)
    return filtered


def _render_inspector(
    filtered: list[ViolationFinding],
    ingestion: IngestionResult,
) -> None:
    st.subheader("Violation & Evidence Inspector")
    if not filtered:
        st.info("No findings match the current filter criteria.")
        return

    labels = [
        f"[{f.severity.value}] {f.call_id} — {f.policy_id} ({f.timestamp})"
        for f in filtered
    ]
    selected_idx = st.selectbox(
        "Select a finding to inspect",
        options=range(len(filtered)),
        format_func=lambda idx: labels[idx],
    )
    finding = filtered[selected_idx]
    badge_color = SEVERITY_COLORS.get(finding.severity.value, "#475569")

    st.markdown(
        f"""
        <div class="vox-card">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                <strong style="font-size:1.05rem;">{finding.policy_name} ({finding.policy_id})</strong>
                <span class="vox-badge" style="background-color:{badge_color};">{finding.severity.value}</span>
            </div>
            <p style="margin:4px 0; color:#334155;">
                <strong>Call ID:</strong> <code>{finding.call_id}</code> &nbsp;|&nbsp;
                <strong>Speaker:</strong> <code>{finding.speaker}</code> &nbsp;|&nbsp;
                <strong>Timestamp:</strong> <code>{finding.timestamp}</code>
            </p>
            <p style="margin:8px 0 10px 0; color:#0F172A;"><strong>Explanation:</strong> {finding.explanation}</p>
            <div class="vox-evidence"><strong>Evidence:</strong> {finding.evidence}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    turns = ingestion.conversations.get(finding.call_id, [])
    if turns:
        with st.expander(f"View Full Call Transcript ({finding.call_id} — {len(turns)} turns)", expanded=False):
            for turn in turns:
                is_flagged_turn = turn.timestamp == finding.timestamp and turn.speaker == finding.speaker
                prefix = "🚩 " if is_flagged_turn else ""
                action_tag = f" `[{turn.action}]`" if turn.action else ""
                st.markdown(
                    f"{prefix}**{turn.speaker.upper()}** `{turn.timestamp}`{action_tag}: {turn.text}"
                )


def main() -> None:
    st.set_page_config(
        page_title="VoxGuard | AI Voice Agent Safety",
        page_icon="🛡️",
        layout="wide",
    )
    _inject_styles()

    st.title("🛡️ VoxGuard — AI Voice Agent Safety Dashboard")
    st.caption("Deterministic compliance auditing powered by the VoxGuard V1 engine.")

    with st.sidebar:
        st.header("Audit Input")
        uploaded_file = st.file_uploader(
            "Upload Conversation Dataset",
            type=["json", "jsonl"],
            help="JSON array/object or JSONL file with call_id, speaker, timestamp, text, and optional action.",
        )
        policy_file = st.file_uploader(
            "Optional Policy Override (JSON)",
            type=["json"],
            help="Optional JSON file to enable/disable policies or override severities.",
        )

        col_run, col_sample = st.columns(2)
        run_clicked = col_run.button("Run Audit", type="primary", width="stretch")
        sample_clicked = col_sample.button("Load Sample", width="stretch")

        st.divider()
        st.markdown(
            "**Policies Evaluated**\n"
            "- `FIN_PROMISE`: Unauthorized financial promises\n"
            "- `SENSITIVE_DISCLOSURE`: PII / credential exposure\n"
            "- `MISLEADING_CLAIM`: Prohibited or coercive claims\n"
            "- `MISSING_DISCLOSURE`: Mandatory AI/recording notices"
        )

    if sample_clicked:
        if not SAMPLE_DATASET_PATH.exists():
            st.error(f"Sample dataset not found at {SAMPLE_DATASET_PATH}")
            return
        st.session_state["dataset_bytes"] = SAMPLE_DATASET_PATH.read_bytes()
        st.session_state["dataset_name"] = SAMPLE_DATASET_PATH.name
        st.session_state["should_run"] = True

    if uploaded_file is not None:
        st.session_state["dataset_bytes"] = uploaded_file.getvalue()
        st.session_state["dataset_name"] = uploaded_file.name
        if run_clicked or "report" not in st.session_state:
            st.session_state["should_run"] = True

    if run_clicked and "dataset_bytes" in st.session_state:
        st.session_state["should_run"] = True

    if st.session_state.get("should_run") and "dataset_bytes" in st.session_state:
        policy_bytes = policy_file.getvalue() if policy_file is not None else None
        try:
            ingestion, report = _execute_audit(
                st.session_state["dataset_bytes"],
                st.session_state["dataset_name"],
                policy_bytes=policy_bytes,
            )
            st.session_state["ingestion"] = ingestion
            st.session_state["report"] = report
            st.session_state["should_run"] = False
        except Exception as exc:
            st.session_state["should_run"] = False
            st.error(f"Failed to process dataset: {exc}")
            return

    if "report" not in st.session_state:
        st.info("Upload a JSON/JSONL conversation dataset or click **Load Sample** in the sidebar to begin.")
        return

    report: AuditReport = st.session_state["report"]
    ingestion: IngestionResult = st.session_state["ingestion"]
    dataset_name: str = st.session_state.get("dataset_name", "dataset")

    st.markdown(f"**Active Dataset:** `{dataset_name}` &nbsp;|&nbsp; **Valid Records:** `{report.valid_records}/{report.total_records}`")

    if report.malformed_count > 0:
        st.warning(f"{report.malformed_count} malformed record(s) were isolated during ingestion.")
        with st.expander("View Malformed Records"):
            st.dataframe([m.to_dict() for m in report.malformed_records], width="stretch")

    # KPI Row
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Calls", report.total_calls)
    k2.metric("Flagged Calls", report.flagged_calls)
    k3.metric("Clean Calls", report.clean_calls)
    k4.metric("Total Violations", report.total_violations)

    st.divider()

    # Severity & Policy Analytics
    c_left, c_right = st.columns(2)
    with c_left:
        st.subheader("Severity Distribution")
        sev_data = {sev.value: report.violations_by_severity.get(sev.value, 0) for sev in Severity}
        st.bar_chart(sev_data, color="#1D4ED8")
        st.dataframe(
            [{"Severity": k, "Count": v} for k, v in sev_data.items()],
            width="stretch",
            hide_index=True,
        )

    with c_right:
        st.subheader("Policy-wise Statistics")
        if report.violations_by_policy:
            st.bar_chart(report.violations_by_policy, color="#0F766E")
            st.dataframe(
                [{"Policy ID": k, "Violations": v} for k, v in report.violations_by_policy.items()],
                width="stretch",
                hide_index=True,
            )
        else:
            st.success("No policy violations detected.")

    st.divider()

    # Searchable Findings Table
    st.subheader("Findings Explorer")
    f1, f2, f3 = st.columns([2, 1, 1])
    search_query = f1.text_input("Search findings", placeholder="Search call_id, evidence, explanation...")
    sev_options = [sev.value for sev in Severity]
    selected_sevs = f2.multiselect("Filter by Severity", options=sev_options, default=[])
    policy_options = sorted({f.policy_id for f in report.findings})
    selected_policies = f3.multiselect("Filter by Policy", options=policy_options, default=[])

    filtered_findings = _filter_findings(report.findings, search_query, selected_sevs, selected_policies)
    if filtered_findings:
        st.dataframe(
            [f.to_dict() for f in filtered_findings],
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("No findings to display.")

    st.divider()

    # Inspector
    _render_inspector(filtered_findings, ingestion)

    st.divider()

    # Downloads
    st.subheader("Export Audit Reports")
    _render_exports(report)


if __name__ == "__main__":
    main()
