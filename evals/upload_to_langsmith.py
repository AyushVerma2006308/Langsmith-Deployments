"""Upload gold_companies.json to LangSmith as a dataset."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from langsmith import Client


def _resolve_input_path(root: Path, raw_path: str) -> Path:
    candidate = Path(raw_path)
    if candidate.is_absolute():
        return candidate
    if candidate.exists():
        return candidate.resolve()
    dataset_candidate = (root / "datasets" / candidate).resolve()
    if dataset_candidate.exists():
        return dataset_candidate
    if candidate.parent.exists():
        return candidate.resolve()
    return (root / candidate).resolve()


def main() -> int:
    parser = argparse.ArgumentParser(description="Upload gold dataset to LangSmith.")
    parser.add_argument(
        "--input",
        default="datasets/gold_companies.json",
        help="Path to gold_companies.json.",
    )
    parser.add_argument(
        "--dataset-name",
        default="promo-gold-50",
        help="LangSmith dataset name.",
    )
    parser.add_argument(
        "--description",
        default="Gold standard dataset for Promo Signal Pipeline evaluators",
    )
    parser.add_argument(
        "--update",
        action="store_true",
        help="Update existing dataset (delete + recreate).",
    )
    args = parser.parse_args()

    root = Path(__file__).resolve().parent
    input_path = _resolve_input_path(root, args.input)

    client = Client()
    records = json.loads(input_path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("Input must be a JSON array.")

    existing = None
    try:
        existing = client.read_dataset(dataset_name=args.dataset_name)
    except Exception:
        existing = None

    if existing and args.update:
        client.delete_dataset(dataset_id=existing.id)
        print(f"Deleted existing dataset: {args.dataset_name}")
        existing = None
    elif existing and not args.update:
        print(f"Dataset '{args.dataset_name}' already exists. Use --update to replace it.")
        return 1

    dataset = client.create_dataset(
        dataset_name=args.dataset_name,
        description=args.description,
    )
    print(f"Created dataset: {args.dataset_name} (id={dataset.id})")

    created = 0
    for rec in records:
        if not isinstance(rec, dict):
            continue
        inputs = rec.get("inputs", {})
        outputs = {
            "dossier": rec.get("dossier", {}),
            "expectations": rec.get("expectations", {}),
        }
        if not isinstance(inputs, dict):
            continue

        client.create_example(
            inputs=inputs,
            outputs=outputs,
            dataset_id=dataset.id,
        )
        created += 1

    print(f"Uploaded {created} examples to '{args.dataset_name}'")
    print("View at: https://smith.langchain.com/datasets")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
