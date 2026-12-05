"""Command-line interface for VoxGuard V1."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from voxguard.audit import export_csv, export_json, run_audit
from voxguard.ingestion import load_file
from voxguard.policies import load_policy_config


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="voxguard",
        description="VoxGuard V1 - Audit AI voice agent conversations for safety & compliance.",
    )
    parser.add_argument(
        "--input",
        "-i",
        required=True,
        help="Path to input conversation JSON or JSONL file.",
    )
    parser.add_argument(
        "--output-dir",
        "-o",
        default="reports",
        help="Directory where audit reports will be written (default: reports).",
    )
    parser.add_argument(
        "--config",
        "-c",
        default=None,
        help="Optional path to a JSON policy override configuration file.",
    )
    parser.add_argument(
        "--format",
        "-f",
        choices=("json", "csv", "both"),
        default="both",
        help="Output report format (default: both).",
    )
    parser.add_argument(
        "--prefix",
        default="audit",
        help="Output filename prefix (default: audit -> audit_report.json / audit_findings.csv).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        ingestion = load_file(args.input)
        config = load_policy_config(args.config) if args.config else None
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    report = run_audit(ingestion, config=config)
    out_dir = Path(args.output_dir)

    written: list[Path] = []
    if args.format in ("json", "both"):
        written.append(export_json(report, out_dir / f"{args.prefix}_report.json"))
    if args.format in ("csv", "both"):
        written.append(export_csv(report, out_dir / f"{args.prefix}_findings.csv"))

    print(
        f"VoxGuard Audit Complete: calls={report.total_calls} "
        f"(flagged={report.flagged_calls}, clean={report.clean_calls}), "
        f"violations={report.total_violations}, malformed={report.malformed_count}"
    )
    for path in written:
        print(f"Exported: {path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
