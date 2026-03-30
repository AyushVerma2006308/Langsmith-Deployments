"""Contact-quality evaluators for GTM relevance and coverage."""

from __future__ import annotations

from typing import Any


INCLUDE_HINTS = (
    "chief",
    "ceo",
    "coo",
    "cio",
    "cto",
    "cfo",
    "president",
    "vp",
    "operations",
    "supply chain",
    "procurement",
    "purchasing",
    "ecommerce",
    "technology",
    "it",
    "digital",
    "marketing",
    "finance",
)

EXCLUDE_HINTS = (
    "talent",
    "recruit",
    "human resources",
    "people partner",
    "hr",
)


def _result(check_id: str, passed: bool, severity: str, message: str, details: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": check_id,
        "passed": passed,
        "severity": severity,
        "message": message,
        "details": details,
    }


def _is_relevant(title: str) -> bool:
    t = str(title or "").strip().lower()
    if not t:
        return False
    if any(x in t for x in EXCLUDE_HINTS):
        return False
    return any(x in t for x in INCLUDE_HINTS)


def _is_hr_like(title: str) -> bool:
    t = str(title or "").strip().lower()
    return any(x in t for x in EXCLUDE_HINTS)


def evaluate_contact_quality(dossier: dict[str, Any]) -> list[dict[str, Any]]:
    contacts = dossier.get("contacts", [])
    if not isinstance(contacts, list):
        contacts = []

    total = len(contacts)
    relevant = 0
    hr_like = 0
    decision_makers = 0
    apollo_has_phone = 0
    resolved_phone = 0

    for c in contacts:
        if not isinstance(c, dict):
            continue
        title = c.get("jobtitle")
        if _is_relevant(str(title)):
            relevant += 1
        if _is_hr_like(str(title)):
            hr_like += 1  
        role = str(c.get("decision_role") or "").strip()
        if role in {"Final Decision Maker", "Key Influencer"}:
            decision_makers += 1
        apollo_direct = str(c.get("apollo_has_direct_phone") or "").strip().lower()
        if apollo_direct in {"true", "yes", "1"}:
            apollo_has_phone += 1
        phone = str(c.get("phone") or "").strip()
        if phone:
            resolved_phone += 1

    relevant_ratio = (relevant / total) if total else 0.0
    hr_ratio = (hr_like / total) if total else 0.0

    checks: list[dict[str, Any]] = []
    checks.append(
        _result(
            check_id="contact_quality.relevant_title_ratio",
            passed=(total == 0 or relevant_ratio >= 0.6),
            severity="major",
            message="At least 60% contacts should be relevant to operations/procurement/IT GTM.",
            details={"total": total, "relevant": relevant, "relevant_ratio": round(relevant_ratio, 3)},
        )
    )
    checks.append(
        _result(
            check_id="contact_quality.hr_overrepresentation",
            passed=(total == 0 or hr_ratio <= 0.4),
            severity="major",
            message="HR/Talent contacts should not dominate the shortlist.",
            details={"total": total, "hr_like": hr_like, "hr_ratio": round(hr_ratio, 3)},
        )
    )
    checks.append(
        _result(
            check_id="contact_quality.decision_maker_presence",
            passed=(total == 0 or decision_makers >= 1),
            severity="moderate",
            message="At least one decision maker/influencer should be present when contacts exist.",
            details={"total": total, "decision_makers": decision_makers},
        )
    )
    checks.append(
        _result(
            check_id="contact_quality.phone_resolution_ratio",
            passed=(apollo_has_phone == 0 or resolved_phone >= 1),
            severity="moderate",
            message="If Apollo indicates direct phones available, at least one phone should resolve.",
            details={
                "apollo_has_direct_phone_count": apollo_has_phone,
                "resolved_phone_count": resolved_phone,
            },
        )
    )
    return checks

