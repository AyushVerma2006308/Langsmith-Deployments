"""Rule-based evaluators for deterministic data-quality checks."""

from __future__ import annotations

from typing import Any


ALLOWED_LEAD_LABELS = {"SR", "HP", "MQL", "Unqualified"}


def _dig(data: dict[str, Any], *path: str, default: Any = None) -> Any:
    cur: Any = data
    for key in path:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(key)
    return default if cur is None else cur


def _to_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        text = str(value).replace(",", "").replace("$", "").strip()
        if not text:
            return None
        return int(float(text))
    except Exception:
        return None


def _parse_revenue_display(display: str) -> int | None:
    text = str(display or "").strip().upper().replace("$", "").replace(",", "")
    if not text:
        return None
    if text.endswith("B"):
        return _to_int(float(text[:-1]) * 1_000_000_000)
    if text.endswith("M"):
        return _to_int(float(text[:-1]) * 1_000_000)
    if text.endswith("K"):
        return _to_int(float(text[:-1]) * 1_000)
    return _to_int(text)


def _result(
    check_id: str,
    passed: bool,
    severity: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "id": check_id,
        "passed": passed,
        "severity": severity,
        "message": message,
        "details": details or {},
    }


def evaluate_rules(dossier: dict[str, Any]) -> list[dict[str, Any]]:
    """Return deterministic, schema-aware checks for a single dossier."""
    checks: list[dict[str, Any]] = []

    annual = _to_int(_dig(dossier, "company", "scale", "revenue", "annualrevenue"))
    display_raw = _dig(dossier, "company", "scale", "revenue", "revenue_display", default="")
    display = _parse_revenue_display(str(display_raw))
    ratio = None
    if annual and display:
        ratio = max(annual, display) / max(1, min(annual, display))
    checks.append(
        _result(
            check_id="rules.revenue_scale_consistency",
            passed=(ratio is None or ratio < 10),
            severity="critical",
            message="Revenue numeric and display magnitudes should align (avoid B/M mismatch).",
            details={"annualrevenue": annual, "revenue_display": display_raw, "ratio": ratio},
        )
    )

    lead_label = str(
        _dig(dossier, "inference", "lead_qualification", "lead_qualification", default="")
    ).strip()
    single_label = "|" not in lead_label and "," not in lead_label and ";" not in lead_label
    checks.append(
        _result(
            check_id="rules.single_lead_label",
            passed=(lead_label in ALLOWED_LEAD_LABELS and single_label),
            severity="major",
            message="Lead qualification must be exactly one allowed label.",
            details={"lead_qualification": lead_label, "allowed": sorted(ALLOWED_LEAD_LABELS)},
        )
    )

    contacts = _dig(dossier, "contacts", default=[])
    contradictions = []
    if isinstance(contacts, list):
        for idx, contact in enumerate(contacts):
            if not isinstance(contact, dict):
                continue
            has_direct = str(contact.get("has_direct_phone", "")).strip().lower() == "yes"
            phone = str(contact.get("phone") or "").strip()
            if has_direct and not phone:
                contradictions.append({"index": idx, "name": contact.get("full_name")})
    checks.append(
        _result(
            check_id="rules.phone_flag_consistency",
            passed=(len(contradictions) == 0),
            severity="major",
            message="If has_direct_phone is Yes, phone should not be empty.",
            details={"contradictions": contradictions},
        )
    )

    collected_categories = _dig(
        dossier, "company", "buying_signals", "pain_points", "pain_categories", default=[]
    )
    total_pains = _to_int(_dig(dossier, "inference", "pain_matrix", "total_pains_detected"))
    empty_categories = not collected_categories or (
        isinstance(collected_categories, list) and len(collected_categories) == 0
    )
    checks.append(
        _result(
            check_id="rules.pain_collection_consistency",
            passed=(not (total_pains and total_pains > 0 and empty_categories)),
            severity="major",
            message="Detected pain count should align with collected pain categories.",
            details={"pain_categories": collected_categories, "total_pains_detected": total_pains},
        )
    )

    universe = str(_dig(dossier, "inference", "universe", "universe", default="")).strip()
    universe_update = str(
        _dig(dossier, "inference", "icp_tier", "universe_update", default="")
    ).strip()
    checks.append(
        _result(
            check_id="rules.universe_alignment",
            passed=(not universe_update or universe in universe_update),
            severity="moderate",
            message="Final universe and universe_update should not conflict.",
            details={"universe": universe, "universe_update": universe_update},
        )
    )

    return checks

