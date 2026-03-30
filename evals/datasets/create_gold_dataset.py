"""Bootstrap or merge a gold dataset from existing dossier JSON files."""

from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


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


def _norm_company(value: str) -> str:
    text = str(value or "").strip().lower()
    return "".join(ch for ch in text if ch.isalnum())


def _record_company(record: dict[str, Any]) -> str:
    if not isinstance(record, dict):
        return ""
    from_company = str(record.get("company") or "").strip()
    if from_company:
        return from_company
    inputs = record.get("inputs")
    if isinstance(inputs, dict):
        return str(inputs.get("company_name") or "").strip()
    return ""


def _has_expectations(record: dict[str, Any]) -> bool:
    expectations = record.get("expectations")
    return isinstance(expectations, dict) and len(expectations) > 0


def _has_dossier(record: dict[str, Any]) -> bool:
    dossier = record.get("dossier")
    return isinstance(dossier, dict) and len(dossier) > 0


def _domain_host(value: str) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw if "://" in raw else f"https://{raw}")
    host = (parsed.netloc or parsed.path or "").strip().lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def _domain_token(value: str) -> str:
    host = _domain_host(value)
    if not host:
        return ""
    return host.split(".")[0]


def _clean_fallback_name(value: str) -> str:
    stem = str(value or "")
    if "_" in stem:
        left, right = stem.split("_", 1)
        if left.isdigit():
            return right.strip()
    return stem.strip()


def _record_keys(record: dict[str, Any]) -> list[str]:
    keys: list[str] = []
    name = _record_company(record)
    if name:
        keys.append(f"name:{_norm_company(name)}")

    inputs = record.get("inputs")
    if isinstance(inputs, dict):
        website = str(inputs.get("known_website") or "").strip()
        if website:
            host = _domain_host(website)
            token = _domain_token(website)
            if host:
                keys.append(f"host:{host}")
            if token:
                keys.append(f"token:{token}")

    source_name = str(record.get("__source_name") or "").strip()
    if source_name:
        keys.append(f"name:{_norm_company(source_name)}")

    # Keep insertion order while removing duplicates/empties.
    out: list[str] = []
    seen: set[str] = set()
    for key in keys:
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(key)
    return out


def _best_record(existing: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    # Prefer records that preserve curated expectations.
    a_score = (
        1 if _has_expectations(existing) else 0,
        1 if _has_dossier(existing) else 0,
        1 if isinstance(existing.get("inputs"), dict) else 0,
    )
    b_score = (
        1 if _has_expectations(incoming) else 0,
        1 if _has_dossier(incoming) else 0,
        1 if isinstance(incoming.get("inputs"), dict) else 0,
    )

    winner = existing if a_score >= b_score else incoming
    loser = incoming if winner is existing else existing
    if not _has_dossier(winner) and _has_dossier(loser):
        winner["dossier"] = loser.get("dossier", {})
    if "inputs" not in winner and isinstance(loser.get("inputs"), dict):
        winner["inputs"] = loser["inputs"]
    winner.setdefault("expectations", {})
    return winner


def _dedupe_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    deduped: list[dict[str, Any]] = []
    key_to_idx: dict[str, int] = {}

    for record in records:
        if not isinstance(record, dict):
            continue
        keys = _record_keys(record)
        if not keys:
            deduped.append(record)
            continue

        target_idx = None
        for key in keys:
            if key in key_to_idx:
                target_idx = key_to_idx[key]
                break

        if target_idx is None:
            deduped.append(record)
            idx = len(deduped) - 1
            for key in keys:
                key_to_idx.setdefault(key, idx)
            continue

        merged = _best_record(deduped[target_idx], record)
        deduped[target_idx] = merged
        for key in keys:
            key_to_idx[key] = target_idx

    return deduped


def _resolve_file_path(script_dir: Path, raw_path: str) -> Path:
    candidate = Path(raw_path)
    if candidate.is_absolute():
        return candidate
    if candidate.exists():
        return candidate.resolve()
    dataset_candidate = (script_dir / raw_path).resolve()
    if dataset_candidate.exists():
        return dataset_candidate
    return dataset_candidate


def _resolve_output_path(script_dir: Path, raw_path: str) -> Path:
    candidate = Path(raw_path)
    if candidate.is_absolute():
        return candidate
    if candidate.exists():
        return candidate.resolve()
    if candidate.parent != Path(".") and candidate.parent.exists():
        return candidate.resolve()
    return (script_dir / candidate).resolve()


def _guess_location(dossier: dict[str, Any]) -> str | None:
    city = str(_dig(dossier, "company", "scale", "hq", "city") or "").strip()
    state = str(_dig(dossier, "company", "scale", "hq", "state") or "").strip()
    if city and state:
        return f"{city}, {state}"
    if city:
        return city
    if state:
        return state
    return None


def _record_from_dossier(dossier: dict[str, Any], fallback_name: str) -> dict[str, Any]:
    company_name = _company_name(dossier, fallback_name)
    website = _dig(dossier, "company", "identity", "website", "website")
    return {
        "inputs": {
            "company_name": company_name,
            "known_website": website if isinstance(website, str) and website.strip() else None,
            "known_location": _guess_location(dossier),
        },
        "dossier": dossier,
        "expectations": {},
        "__source_name": _clean_fallback_name(fallback_name),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input-glob",
        default="../../output/*.json",
        help="Glob pattern for dossier JSON files.",
    )
    parser.add_argument(
        "--existing",
        default="",
        help="Existing gold dataset JSON to merge into (preserve expectations).",
    )
    parser.add_argument(
        "--expectations-only",
        action="store_true",
        help="When merging, keep only existing rows that already have expectations.",
    )
    parser.add_argument(
        "--append-new",
        action="store_true",
        help="Append dossiers that do not match an existing row.",
    )
    parser.add_argument(
        "--output",
        default="gold_companies.json",
        help="Output dataset path.",
    )
    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent
    glob_pattern = args.input_glob
    if not Path(glob_pattern).is_absolute():
        glob_pattern = str((script_dir / glob_pattern).resolve())
    files = [Path(p) for p in sorted(glob.glob(glob_pattern))]

    loaded_records: list[dict[str, Any]] = []
    for file_path in files:
        try:
            dossier = json.loads(file_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(dossier, dict):
            continue
        loaded_records.append(_record_from_dossier(dossier, file_path.stem))

    output_records: list[dict[str, Any]]
    merged = 0
    appended = 0
    if args.existing:
        existing_path = _resolve_file_path(script_dir, args.existing)
        existing_raw = json.loads(existing_path.read_text(encoding="utf-8"))
        if not isinstance(existing_raw, list):
            raise ValueError("Existing dataset must be a JSON array.")
        output_records = [r for r in existing_raw if isinstance(r, dict)]
        if args.expectations_only:
            output_records = [r for r in output_records if _has_expectations(r)]

        index: dict[str, int] = {}
        for idx, record in enumerate(output_records):
            keys = _record_keys(record)
            for key in keys:
                if key not in index:
                    index[key] = idx
                else:
                    prev = output_records[index[key]]
                    if _has_expectations(record) and not _has_expectations(prev):
                        index[key] = idx

        for new_record in loaded_records:
            hit_idx = None
            for key in _record_keys(new_record):
                if key in index:
                    hit_idx = index[key]
                    break

            if hit_idx is not None:
                target = output_records[hit_idx]
                target["dossier"] = new_record.get("dossier", {})
                target.setdefault("inputs", new_record.get("inputs", {}))
                target.setdefault("expectations", {})
                merged += 1
            elif args.append_new:
                output_records.append(new_record)
                appended += 1

        output_records = _dedupe_records(output_records)
    else:
        output_records = loaded_records
        appended = len(loaded_records)

    for record in output_records:
        if isinstance(record, dict):
            record.pop("__source_name", None)

    output_path = _resolve_output_path(script_dir, args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(output_records, indent=2, ensure_ascii=True), encoding="utf-8")
    print(f"Loaded dossiers: {len(loaded_records)}")
    if args.existing:
        print(f"Merged into existing records: {merged}")
        print(f"Appended new records: {appended}")
    print(f"Wrote {len(output_records)} records to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
