"""Plausibility evaluators for scale-aware sanity checks."""

from __future__ import annotations

from typing import Any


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


def _is_none_like(value: Any) -> bool:
    text = str(value or "").strip().lower()
    return text in {"", "none", "null", "none detected", "n/a", "na"}


def _result(check_id: str, passed: bool, severity: str, message: str, details: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": check_id,
        "passed": passed,
        "severity": severity,
        "message": message,
        "details": details,
    }


def evaluate_plausibility(dossier: dict[str, Any]) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []

    revenue = _to_int(_dig(dossier, "company", "scale", "revenue", "annualrevenue"))
    employees = _to_int(_dig(dossier, "company", "scale", "employees", "numberofemployees"))
    enterprise = bool((revenue and revenue >= 1_000_000_000) or (employees and employees >= 10_000))

    tech_maturity = _to_int(_dig(dossier, "company", "tech_stack", "maturity_score", "tech_maturity_score"))
    checks.append(
        _result(
            check_id="plausibility.enterprise_tech_maturity_floor",
            passed=(not enterprise or (tech_maturity is not None and tech_maturity >= 3)),
            severity="major",
            message="Enterprise companies should not have very low tech maturity.",
            details={"enterprise": enterprise, "tech_maturity_score": tech_maturity},
        )
    )

    automation = _to_int(_dig(dossier, "company", "tech_stack", "automation", "process_automation_level"))
    checks.append(
        _result(
            check_id="plausibility.enterprise_automation_floor",
            passed=(not enterprise or (automation is not None and automation >= 3)),
            severity="moderate",
            message="Enterprise companies should usually have non-trivial process automation.",
            details={"enterprise": enterprise, "process_automation_level": automation},
        )
    )

    ecommerce = _dig(dossier, "company", "tech_stack", "ecommerce", "current_ecommerce")
    checks.append(
        _result(
            check_id="plausibility.enterprise_ecommerce_presence",
            passed=(not enterprise or not _is_none_like(ecommerce)),
            severity="critical",
            message="Enterprise digital brands should not have ecommerce marked as None.",
            details={"enterprise": enterprise, "current_ecommerce": ecommerce},
        )
    )

    order_volume = _to_int(_dig(dossier, "company", "scale", "order_volume", "order_volume_monthly"))
    checks.append(
        _result(
            check_id="plausibility.enterprise_order_volume_floor",
            passed=(not enterprise or order_volume is None or order_volume >= 10_000),
            severity="moderate",
            message="Monthly order volume should be plausible for enterprise scale.",
            details={"enterprise": enterprise, "order_volume_monthly": order_volume},
        )
    )

    location_count = _to_int(_dig(dossier, "company", "scale", "locations", "location_count"))
    checks.append(
        _result(
            check_id="plausibility.enterprise_location_floor",
            passed=(not enterprise or location_count is None or location_count >= 10),
            severity="moderate",
            message="Enterprise location count should not be implausibly low.",
            details={"enterprise": enterprise, "location_count": location_count},
        )
    )

    return checks

