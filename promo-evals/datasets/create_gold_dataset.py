"""Bootstrap a gold dataset from existing dossier JSON files."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def _dig(data: dict[str, Any], *path: str, default: Any = None) -> Any:
    cur: Any = data
    for key in path:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(key)
    return default if cur is None else cur


def _company_name(dossier: dict[str, Any], fallback: str) -> str:
    return str(
        _dig(dossier, "company", "identity", "legal_name", "company")
        or _dig(dossier, "company", "identity", "legal_name", "official_legal_name")
        or fallback
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input-glob",
        default="../../output/*.json",
        help="Glob pattern for dossier JSON files.",
    )
    parser.add_argument(
        "--output",
        default="gold_companies.json",
        help="Output dataset path.",
    )
    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent
    files = sorted(script_dir.glob(args.input_glob))

    records: list[dict[str, Any]] = []
    for file_path in files:
        try:
            dossier = json.loads(file_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        records.append(
            {
                "company": _company_name(dossier, file_path.stem),
                "dossier": dossier,
                "expectations": {},
            }
        )

    output_path = Path(args.output)
    if not output_path.is_absolute():
        output_path = script_dir / output_path
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(records, indent=2, ensure_ascii=True), encoding="utf-8")
    print(f"Wrote {len(records)} records to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

