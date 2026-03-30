"""Fail CI if evaluation quality gates are not met."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def _resolve_input_path(root: Path, raw_path: str) -> Path:
    candidate = Path(raw_path)
    if candidate.is_absolute():
        return candidate
    if candidate.exists() or candidate.parent.exists():
        return candidate.resolve()
    return (root / candidate).resolve()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", default="eval_report.json", help="Path to eval report JSON.")
    parser.add_argument("--min-pass-rate", type=float, default=0.8)
    parser.add_argument("--max-critical-failures", type=int, default=0)
    parser.add_argument("--max-major-failures", type=int, default=3)
    parser.add_argument("--min-samples", type=int, default=0)
    args = parser.parse_args()

    root = Path(__file__).resolve().parent
    report_path = _resolve_input_path(root, args.report)

    report = json.loads(report_path.read_text(encoding="utf-8"))
    summary = report.get("summary", {})
    failed_by_sev = summary.get("failed_by_severity", {})

    samples = int(summary.get("samples", 0))
    pass_rate = float(summary.get("pass_rate", 0.0))
    critical_failures = int(failed_by_sev.get("critical", 0))
    major_failures = int(failed_by_sev.get("major", 0))

    failures: list[str] = []
    if samples < args.min_samples:
        failures.append(f"samples {samples} < min-samples {args.min_samples}")
    if pass_rate < args.min_pass_rate:
        failures.append(f"pass_rate {pass_rate:.4f} < min-pass-rate {args.min_pass_rate:.4f}")
    if critical_failures > args.max_critical_failures:
        failures.append(
            f"critical_failures {critical_failures} > max-critical-failures {args.max_critical_failures}"
        )
    if major_failures > args.max_major_failures:
        failures.append(
            f"major_failures {major_failures} > max-major-failures {args.max_major_failures}"
        )

    if failures:
        print("QUALITY GATES FAILED")
        for line in failures:
            print(f"- {line}")
        return 1

    print("QUALITY GATES PASSED")
    print(f"- samples: {samples}")
    print(f"- pass_rate: {pass_rate:.4f}")
    print(f"- critical_failures: {critical_failures}")
    print(f"- major_failures: {major_failures}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
