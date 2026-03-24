"""Run evaluator suite on dossier records and emit a report."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

from evaluators.contact_quality import evaluate_contact_quality
from evaluators.hallucination import evaluate_hallucination
from evaluators.plausibility import evaluate_plausibility
from evaluators.rules import evaluate_rules


def _resolve_input_path(root: Path, raw_path: str) -> Path:
    candidate = Path(raw_path)
    if candidate.is_absolute():
        return candidate
    # Respect paths provided from current working directory, even if file
    # does not exist yet (for output paths).
    if candidate.exists() or candidate.parent.exists():
        return candidate.resolve()
    return (root / candidate).resolve()


def _load_dataset(dataset_path: Path) -> list[dict[str, Any]]:
    raw = json.loads(dataset_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("Dataset must be a JSON array.")
    return [row for row in raw if isinstance(row, dict)]


def _resolve_dossier(dataset_path: Path, item: dict[str, Any]) -> dict[str, Any] | None:
    dossier = item.get("dossier")
    if isinstance(dossier, dict):
        return dossier
    dossier_path = item.get("dossier_path")
    if isinstance(dossier_path, str) and dossier_path.strip():
        full = (dataset_path.parent / dossier_path).resolve()
        if not full.exists():
            return None
        loaded = json.loads(full.read_text(encoding="utf-8"))
        return loaded if isinstance(loaded, dict) else None
    return None


def _summarize(all_checks: list[dict[str, Any]], sample_count: int) -> dict[str, Any]:
    total = len(all_checks)
    passed = sum(1 for c in all_checks if c.get("passed"))
    failed = total - passed
    pass_rate = (passed / total) if total else 1.0
    sev_counter = Counter(
        c.get("severity", "unknown") for c in all_checks if not c.get("passed", False)
    )
    return {
        "samples": sample_count,
        "total_checks": total,
        "passed_checks": passed,
        "failed_checks": failed,
        "pass_rate": round(pass_rate, 4),
        "failed_by_severity": dict(sev_counter),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--dataset",
        default="datasets/gold_companies.json",
        help="Path to gold dataset JSON.",
    )
    parser.add_argument(
        "--out",
        default="eval_report.json",
        help="Path for output report JSON.",
    )
    args = parser.parse_args()

    root = Path(__file__).resolve().parent
    dataset_path = _resolve_input_path(root, args.dataset)

    items = _load_dataset(dataset_path)
    report_rows: list[dict[str, Any]] = []
    all_checks: list[dict[str, Any]] = []

    for idx, item in enumerate(items, start=1):
        company = str(item.get("company") or f"record_{idx}")
        dossier = _resolve_dossier(dataset_path, item)
        if dossier is None:
            report_rows.append(
                {
                    "company": company,
                    "status": "skipped",
                    "reason": "Missing dossier/dossier_path or file not found.",
                    "checks": [],
                }
            )
            continue

        checks: list[dict[str, Any]] = []
        checks.extend(evaluate_rules(dossier))
        checks.extend(evaluate_plausibility(dossier))
        checks.extend(evaluate_hallucination(dossier))
        checks.extend(evaluate_contact_quality(dossier))

        all_checks.extend(checks)
        report_rows.append(
            {
                "company": company,
                "status": "evaluated",
                "checks": checks,
            }
        )

    summary = _summarize(all_checks, sample_count=len(report_rows))
    report = {
        "dataset": str(dataset_path),
        "summary": summary,
        "results": report_rows,
    }

    out_path = _resolve_input_path(root, args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=True), encoding="utf-8")

    print(f"Evaluated samples: {summary['samples']}")
    print(f"Total checks: {summary['total_checks']}")
    print(f"Pass rate: {summary['pass_rate']}")
    print(f"Failed by severity: {summary['failed_by_severity']}")
    print(f"Report written to: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
