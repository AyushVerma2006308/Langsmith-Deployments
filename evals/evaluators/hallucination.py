"""Hallucination and evidence-quality evaluators."""

from __future__ import annotations

from typing import Any


def _dig(data: dict[str, Any], *path: str, default: Any = None) -> Any:
    cur: Any = data
    for key in path:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(key)
    return default if cur is None else cur


def _result(check_id: str, passed: bool, severity: str, message: str, details: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": check_id,
        "passed": passed,
        "severity": severity,
        "message": message,
        "details": details,
    }


def _collect_high_confidence_without_source(
    obj: Any,
    path: str = "root",
    out: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    out = out if out is not None else []
    if isinstance(obj, dict):
        conf = str(obj.get("confidence", "")).strip().lower()
        has_source_field = "source_url" in obj
        source = str(obj.get("source_url", "") or "").strip()
        if conf == "high" and has_source_field and not source:
            out.append({"path": path, "confidence": conf, "source_url": source})
        for key, value in obj.items():
            _collect_high_confidence_without_source(value, f"{path}.{key}", out)
    elif isinstance(obj, list):
        for idx, value in enumerate(obj):
            _collect_high_confidence_without_source(value, f"{path}[{idx}]", out)
    return out


def evaluate_hallucination(dossier: dict[str, Any]) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []

    unsupported = _collect_high_confidence_without_source(dossier)
    checks.append(
        _result(
            check_id="hallucination.high_confidence_must_have_source",
            passed=(len(unsupported) == 0),
            severity="major",
            message="High-confidence claims should include a source_url when the field exists.",
            details={"violations": unsupported[:25], "violation_count": len(unsupported)},
        )
    )

    shows = _dig(dossier, "company", "buying_signals", "trade_shows", "shows_attended", default=[])
    show_role = _dig(dossier, "company", "buying_signals", "trade_shows", "role")
    show_conf = str(
        _dig(dossier, "company", "buying_signals", "trade_shows", "confidence", default="")
    ).strip().lower()
    has_shows = isinstance(shows, list) and len(shows) > 0
    checks.append(
        _result(
            check_id="hallucination.trade_show_support",
            passed=(not has_shows or show_conf in {"medium", "high"}),
            severity="moderate",
            message="Trade show attendance should not be low-confidence when explicit shows are listed.",
            details={"shows_attended": shows, "role": show_role, "confidence": show_conf},
        )
    )

    ecommerce = str(_dig(dossier, "company", "tech_stack", "ecommerce", "current_ecommerce", default="")).strip()
    ecommerce_notes = str(_dig(dossier, "company", "tech_stack", "ecommerce", "notes", default="")).strip().lower()
    contradicts_notes = ecommerce.lower() in {"none", "null", ""} and "custom" in ecommerce_notes
    checks.append(
        _result(
            check_id="hallucination.ecommerce_field_note_conflict",
            passed=(not contradicts_notes),
            severity="major",
            message="Structured field value should not contradict its supporting notes.",
            details={"current_ecommerce": ecommerce, "notes": ecommerce_notes},
        )
    )

    return checks

