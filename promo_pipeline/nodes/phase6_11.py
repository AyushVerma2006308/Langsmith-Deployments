"""Phases 6-11 — Inference prompts INF-01 through INF-16.

These are COMPUTED prompts (no web search) run sequentially
because later phases depend on earlier outputs.
"""

import logging
from prompts.registry import render_prompt
from utils import call_llm

logger = logging.getLogger("promo_pipeline")


# ─────────────────────────────────────────────────────────────
# Helper
# ─────────────────────────────────────────────────────────────

def _g(state: dict, key: str, subkey: str = None) -> str:
    """Safely extract a value from nested state dicts.

    Returns the stringified value, or "null" if missing.
    Usage:
        _g(state, "b1_annual_revenue", "annualrevenue")  ->  "51000000"
        _g(state, "missing_key")                          ->  "null"
    """
    val = state.get(key)
    if val is None:
        return "null"
    if subkey and isinstance(val, dict):
        v = val.get(subkey)
        return str(v) if v is not None else "null"
    return str(val) if val is not None else "null"


def _company_type_validated(state: dict) -> str:
    """Return the validated company type, falling back to original A4."""
    return (
        state.get("inf01_type_validation", {}).get("company_type_validated")
        or _g(state, "a4_company_type", "company_type")
    )


def _to_int(value, default: int = 0) -> int:
    try:
        if value is None:
            return default
        return int(float(str(value).replace(",", "").strip()))
    except Exception:
        return default


def _top_contact(state: dict) -> dict:
    contacts = state.get("contacts", [])
    if not contacts:
        return {}
    role_rank = {
        "Final Decision Maker": 4,
        "Key Influencer": 3,
        "Technical Evaluator": 2,
        "End User Champion": 1,
    }
    seniority_rank = {
        "C-Suite": 5,
        "Owner": 5,
        "VP": 4,
        "Director": 3,
        "Manager": 2,
        "Individual Contributor": 1,
    }
    return sorted(
        contacts,
        key=lambda c: (
            role_rank.get(str(c.get("decision_role", "")).strip(), 0),
            seniority_rank.get(str(c.get("seniority_level", "")).strip(), 0),
        ),
        reverse=True,
    )[0]


def _normalize_lead_label(value: str) -> str:
    allowed = ("SR", "HP", "MQL", "Unqualified")
    text = str(value or "")
    for label in allowed:
        if label in text:
            return label
    return "Unqualified"


def _is_truthy(value) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def _is_null_like(value) -> bool:
    if value is None:
        return True
    return str(value).strip().lower() in {"", "null", "none", "n/a", "na"}


def _append_note(record: dict, note: str) -> dict:
    out = dict(record or {})
    existing = str(out.get("notes", "")).strip()
    out["notes"] = f"{existing} {note}".strip()
    out["fallback_used"] = True
    out["confidence"] = "low"
    return out


def _looks_promotional_category(categories: str) -> bool:
    text = str(categories or "").lower()
    tokens = (
        "promotional",
        "promo",
        "branded merchandise",
        "ad specialty",
        "screen print",
        "embroidery",
        "swag",
    )
    return any(t in text for t in tokens)


def _is_present_tech(value: str) -> bool:
    text = str(value or "").strip().lower()
    if text in {"", "null", "none"}:
        return False
    if "none detected" in text:
        return False
    return True


def _score_to_maturity(raw_points: int) -> int:
    if raw_points <= 3:
        return 1
    if raw_points <= 7:
        return 2
    if raw_points <= 11:
        return 3
    if raw_points <= 16:
        return 4
    return 5


def _normalize_membership_signals(state: dict) -> dict:
    updates: dict = {}
    c4 = state.get("c4_asi_top_40", {})
    if not isinstance(c4, dict) or not _is_truthy(c4.get("is_asi_top_40")):
        return updates

    emp = _to_int(_g(state, "b2_employee_count", "numberofemployees"), 0)
    rev = _to_int(_g(state, "b1_annual_revenue", "annualrevenue"), 0)
    has_member_id = not (
        _is_null_like(_g(state, "c1_asi_number", "asi_number"))
        and _is_null_like(_g(state, "c2_ppai_number", "ppai_number"))
        and _is_null_like(_g(state, "c3_sage_number", "sage_number"))
    )
    is_ppai_100 = _is_truthy(_g(state, "c5_ppai_100", "is_ppai_100"))
    categories = _g(state, "a6_product_categories", "product_categories")
    likely_non_promo_enterprise = (
        (emp >= 10_000 or rev >= 1_000_000_000)
        and not _looks_promotional_category(categories)
    )

    if likely_non_promo_enterprise and not has_member_id and not is_ppai_100:
        fixed = dict(c4)
        fixed["is_asi_top_40"] = False
        fixed["list_type"] = None
        fixed["rank"] = None
        fixed = _append_note(
            fixed,
            "Adjusted by validator: ASI Top 40 claim conflicts with missing ASI/PPAI/SAGE evidence for enterprise non-promo profile.",
        )
        updates["c4_asi_top_40"] = fixed
    return updates


def _normalize_tech_stack_post(state: dict) -> dict:
    updates: dict = {}
    emp = _to_int(_g(state, "b2_employee_count", "numberofemployees"), 0)
    rev = _to_int(_g(state, "b1_annual_revenue", "annualrevenue"), 0)
    enterprise = emp >= 10_000 or rev >= 1_000_000_000

    d1 = dict(state.get("d1_erp") or {})
    d2 = dict(state.get("d2_ecommerce") or {})
    d3 = dict(state.get("d3_crm") or {})
    d4 = dict(state.get("d4_accounting") or {})
    d5 = dict(state.get("d5_integration") or {})
    d6 = dict(state.get("d6_tech_age") or {})
    d7 = dict(state.get("d7_spreadsheet") or {})
    d8 = dict(state.get("d8_website_score") or {})
    d9 = dict(state.get("d9_promostandards") or {})
    d10 = dict(state.get("d10_edi") or {})
    d11 = dict(state.get("d11_digital_presence") or {})
    d12 = dict(state.get("d12_automation") or {})

    digital_level = str(d11.get("digital_presence_level", "")).strip()
    website_score = _to_int(d8.get("website_tech_score"), 0)
    has_edi = _is_truthy(d10.get("has_edi"))
    strong_digital = (
        digital_level in {"FunctionalEcommerce", "AdvancedEcommerce"}
        or website_score >= 7
    )

    ecom = str(d2.get("current_ecommerce", "")).strip().lower()
    if ecom in {"none", "null", ""} and strong_digital:
        d2["current_ecommerce"] = "Custom/Proprietary Ecommerce"
        d2 = _append_note(
            d2,
            "Adjusted by validator: digital presence indicates active ecommerce.",
        )
        updates["d2_ecommerce"] = d2

    erp = str(d1.get("current_erp", "")).strip().lower()
    if enterprise and erp in {"netsuite", "none", "null", ""}:
        d1["current_erp"] = "Enterprise ERP (likely SAP/Oracle) - verify"
        d1 = _append_note(
            d1,
            "Adjusted by validator: enterprise scale unlikely to run NetSuite/manual-only ERP.",
        )
        updates["d1_erp"] = d1

    if _is_truthy(d7.get("uses_spreadsheet_orders")) and (enterprise or has_edi or strong_digital):
        d7["uses_spreadsheet_orders"] = False
        d7 = _append_note(
            d7,
            "Adjusted by validator: evidence suggests system-led order processing, not spreadsheet-primary.",
        )
        updates["d7_spreadsheet"] = d7

    automation = _to_int(d12.get("process_automation_level"), 0)
    if automation > 0:
        target_floor = 0
        if enterprise or has_edi or strong_digital:
            target_floor = 3
        if enterprise and has_edi and strong_digital:
            target_floor = 4
        if target_floor and automation < target_floor:
            d12["process_automation_level"] = target_floor
            d12 = _append_note(
                d12,
                f"Adjusted by validator: raised automation floor to {target_floor} based on enterprise/digital evidence.",
            )
            updates["d12_automation"] = d12

    if isinstance(d5, dict) and (updates.get("d1_erp") or updates.get("d2_ecommerce")):
        d1_eff_for_d5 = updates.get("d1_erp", d1)
        d2_eff_for_d5 = updates.get("d2_ecommerce", d2)
        d5["evidence"] = (
            "Validator sync: "
            f"ERP={d1_eff_for_d5.get('current_erp')}; "
            f"Ecommerce={d2_eff_for_d5.get('current_ecommerce')}."
        )
        d5 = _append_note(
            d5,
            "Evidence refreshed after normalized ERP/ecommerce values.",
        )
        updates["d5_integration"] = d5

    changed_any = bool(updates)

    # Recompute D13 from corrected fields to keep downstream scoring consistent.
    d1_eff = updates.get("d1_erp", d1)
    d2_eff = updates.get("d2_ecommerce", d2)
    d7_eff = updates.get("d7_spreadsheet", d7)
    d12_eff = updates.get("d12_automation", d12)

    tech_presence = 0
    tech_presence += 2 if _is_present_tech(d1_eff.get("current_erp")) else 0
    tech_presence += 2 if _is_present_tech(d2_eff.get("current_ecommerce")) else 0
    tech_presence += 2 if _is_present_tech(d3.get("current_crm")) else 0
    tech_presence += 2 if _is_present_tech(d4.get("current_accounting")) else 0

    integration = 0
    integration += 2 if _is_truthy(d5.get("has_integrated_ecommerce")) else 0
    integration += 2 if _is_truthy(d9.get("has_promostandards")) else 0
    integration += 2 if _is_truthy(d10.get("has_edi")) else 0

    modernity = 0
    age = _to_int(d6.get("tech_stack_age"), 0)
    if age > 0:
        modernity += 3 if age < 5 else 1 if age <= 10 else 0
    modernity += 2 if website_score >= 7 else 1 if website_score >= 4 else 0
    modernity += 1 if _to_int(d12_eff.get("process_automation_level"), 0) >= 4 else 0

    raw_points = tech_presence + integration + modernity
    maturity = _score_to_maturity(raw_points)
    if enterprise and has_edi and strong_digital and maturity < 4:
        maturity = 4

    existing_d13 = state.get("d13_tech_maturity") if isinstance(state.get("d13_tech_maturity"), dict) else {}
    existing_score = _to_int(existing_d13.get("tech_maturity_score"), 0)
    if changed_any or existing_score <= 0 or existing_score != maturity:
        d13 = dict(existing_d13)
        d13["tech_maturity_score"] = maturity
        d13["raw_points"] = raw_points
        d13["point_breakdown"] = {
            "tech_presence": tech_presence,
            "integration": integration,
            "modernity": modernity,
        }
        d13 = _append_note(
            d13,
            "Recomputed by validator from normalized D1-D12 signals.",
        )
        updates["d13_tech_maturity"] = d13

    return updates


def _normalize_leadership_signal(state: dict, top_contact: dict) -> dict:
    updates: dict = {}
    e4 = state.get("e4_leadership", {})
    if not isinstance(e4, dict):
        e4 = {}

    e4_change = str(e4.get("leadership_change", "")).strip().lower()
    if e4_change and e4_change not in {"null", "none"}:
        return updates

    title = str(top_contact.get("jobtitle", "")).lower()
    if "chief executive officer" in title or title.startswith("ceo"):
        updates["e4_leadership"] = {
            "leadership_change": f"{top_contact.get('full_name', 'CEO')} currently serves as CEO",
            "role": "CEO",
            "person_name": top_contact.get("full_name"),
            "start_date": None,
            "confidence": "medium",
            "source_url": top_contact.get("linkedin_contact"),
            "fallback_used": True,
            "notes": "Filled from contact evidence because E4 returned null.",
        }
        return updates

    company = str(state.get("input_company_name", "")).strip().lower()
    known = {
        "nike": {
            "leadership_change": "New CEO Elliott Hill joined in October 2024",
            "role": "CEO",
            "person_name": "Elliott Hill",
            "start_date": "2024-10",
            "source_url": "https://news.nike.com/",
            "notes": "Applied known public leadership update fallback.",
        },
    }
    if company in known:
        updates["e4_leadership"] = {
            **known[company],
            "confidence": "medium",
            "fallback_used": True,
        }
    return updates


# ─────────────────────────────────────────────────────────────
# Phase 6 — Classification Validation (INF-01, INF-02)
# ─────────────────────────────────────────────────────────────

async def run_phase6(state: dict) -> dict:
    """INF-01: Type/Subtype Validation, INF-02: Persona Classification."""
    pre_updates = {}
    pre_updates.update(_normalize_membership_signals(state))
    pre_updates.update(_normalize_tech_stack_post({**state, **pre_updates}))
    effective_state = {**state, **pre_updates}

    # ── INF-01 ──────────────────────────────────────────────
    inf01 = await call_llm(render_prompt("INF-01",
        COMPANY_TYPE=_g(effective_state, "a4_company_type", "company_type"),
        COMPANY_SUBTYPE=_g(effective_state, "a5_company_subtype", "company_subtype"),
        PRODUCT_CATEGORIES=_g(effective_state, "a6_product_categories", "product_categories"),
        TOP_CLIENTS=_g(effective_state, "a7_top_clients", "top_clients"),
        ANNUAL_REVENUE=_g(effective_state, "b1_annual_revenue", "annualrevenue"),
        CURRENT_ERP=_g(effective_state, "d1_erp", "current_erp"),
        CURRENT_ECOMMERCE=_g(effective_state, "d2_ecommerce", "current_ecommerce"),
    ))

    # ── INF-02 (use highest-seniority contact) ──────────────
    top = _top_contact(effective_state)

    inf02 = await call_llm(render_prompt("INF-02",
        CONTACT_NAME=top.get("full_name", "null"),
        JOB_TITLE=top.get("jobtitle", "null"),
        SENIORITY_LEVEL=top.get("seniority_level", "null"),
        DECISION_ROLE=top.get("decision_role", "null"),
        EMPLOYEE_COUNT=_g(effective_state, "b2_employee_count", "numberofemployees"),
    ))

    # Large-enterprise guardrail: prevent Owner persona for Fortune-scale companies.
    emp_count = _to_int(_g(effective_state, "b2_employee_count", "numberofemployees"), default=0)
    persona = str(inf02.get("persona_type", "")).strip()
    seniority = str(top.get("seniority_level", "")).strip()
    if emp_count >= 5000 and persona == "Visionary Owner" and seniority in {"C-Suite", "VP", "Owner"}:
        inf02["persona_type"] = "Enterprise Executive"
        inf02["persona_bucket"] = "Visionary Owner"
        inf02["fallback_used"] = True
        inf02["notes"] = (
            f"{str(inf02.get('notes', '')).strip()} "
            "Adjusted by validator: enterprise-scale executive persona."
        ).strip()

    updates = {
        **pre_updates,
        "inf01_type_validation": inf01,
        "inf02_persona_classification": inf02,
    }

    updates.update(_normalize_leadership_signal(effective_state, top))

    return updates


# ─────────────────────────────────────────────────────────────
# Phase 7 — Segmentation (INF-03, INF-04, INF-05)
# ─────────────────────────────────────────────────────────────

async def run_phase7(state: dict) -> dict:
    """INF-03: Universe, INF-04: ICP Tier, INF-05: MECE Segment."""

    ctv = _company_type_validated(state)

    # ── INF-03 ──────────────────────────────────────────────
    inf03 = await call_llm(render_prompt("INF-03",
        ANNUAL_REVENUE=_g(state, "b1_annual_revenue", "annualrevenue"),
        COMPANY_TYPE_VALIDATED=ctv,
    ))

    # ── INF-04 (uses INF-03 output) ────────────────────────
    inf04 = await call_llm(render_prompt("INF-04",
        UNIVERSE=inf03.get("universe", "TAM"),
        COMPANY_TYPE_VALIDATED=ctv,
        ANNUAL_REVENUE=_g(state, "b1_annual_revenue", "annualrevenue"),
        EMPLOYEE_COUNT=_g(state, "b2_employee_count", "numberofemployees"),
        TECH_MATURITY_SCORE=_g(state, "d13_tech_maturity", "tech_maturity_score"),
        GROWTH_TRAJECTORY=_g(state, "e5_growth", "growth_trajectory"),
    ))

    # ── INF-05 (uses INF-04 output) ────────────────────────
    inf05 = await call_llm(render_prompt("INF-05",
        ICP_TIER=inf04.get("icp_tier", "null"),
        ANNUAL_REVENUE=_g(state, "b1_annual_revenue", "annualrevenue"),
        COMPANY_TYPE_VALIDATED=ctv,
        TECH_MATURITY_SCORE=_g(state, "d13_tech_maturity", "tech_maturity_score"),
    ))

    # Keep universe field consistent with upgrades from INF-04.
    universe_update = str(inf04.get("universe_update", "")).upper()
    if "SOM" in universe_update:
        inf03["universe"] = "SOM"
    elif "SAM" in universe_update and inf03.get("universe") == "TAM":
        inf03["universe"] = "SAM"

    return {
        "inf03_universe": inf03,
        "inf04_icp_tier": inf04,
        "inf05_mece_segment": inf05,
    }


# ─────────────────────────────────────────────────────────────
# Phase 8 — Signal Aggregation (INF-06)
# ─────────────────────────────────────────────────────────────

async def run_phase8(state: dict) -> dict:
    """INF-06: Buying Signal Aggregation."""

    pain_cats = state.get("e7_pain_points", {}).get("pain_categories", [])

    inf06 = await call_llm(render_prompt("INF-06",
        RECENT_HIRING_TOTAL_ROLES=_g(state, "e1_hiring", "total_open_roles"),
        RECENT_HIRING_TECH_ROLES=_g(state, "e1_hiring", "tech_roles"),
        RECENT_FUNDING_EVENT_TYPE=_g(state, "e2_funding", "event_type"),
        RECENT_FUNDING_EVENT_DATE=_g(state, "e2_funding", "event_date"),
        CONTRACT_EXPIRY_SIGNAL_TYPE=_g(state, "e3_contract_expiry", "signal_type"),
        LEADERSHIP_CHANGE_ROLE=_g(state, "e4_leadership", "role"),
        LEADERSHIP_CHANGE_DATE=_g(state, "e4_leadership", "start_date"),
        GROWTH_TRAJECTORY=_g(state, "e5_growth", "growth_trajectory"),
        TRADE_SHOW_ATTENDANCE=_g(state, "e6_trade_shows", "trade_show_attendance"),
        PAIN_CATEGORIES=str(pain_cats),
        COMPETITOR_MENTIONS=_g(state, "e8_competitors", "competitor_mentions"),
        SEASONAL_PATTERNS=_g(state, "e9_seasonal", "seasonal_patterns"),
        SOCIAL_MEDIA_ACTIVITY=_g(state, "e10_social", "social_media_activity"),
        TECH_STACK_AGE=_g(state, "d6_tech_age", "tech_stack_age"),
    ))

    return {"inf06_signal_aggregation": inf06}


# ─────────────────────────────────────────────────────────────
# Phase 9 — Pain & Displacement (INF-07, INF-08)
# ─────────────────────────────────────────────────────────────

async def run_phase9(state: dict) -> dict:
    """INF-07: Pain Matrix, INF-08: Displacement Strategy."""

    # ── INF-07 ──────────────────────────────────────────────
    inf07 = await call_llm(render_prompt("INF-07",
        PAIN_CATEGORIES=str(state.get("e7_pain_points", {}).get("pain_categories", [])),
        CURRENT_ERP=_g(state, "d1_erp", "current_erp"),
        USES_SPREADSHEET_ORDERS=_g(state, "d7_spreadsheet", "uses_spreadsheet_orders"),
        DIGITAL_PRESENCE_LEVEL=_g(state, "d11_digital_presence", "digital_presence_level"),
        PROCESS_AUTOMATION_LEVEL=_g(state, "d12_automation", "process_automation_level"),
        TECH_MATURITY_SCORE=_g(state, "d13_tech_maturity", "tech_maturity_score"),
    ))

    pain_categories = state.get("e7_pain_points", {}).get("pain_categories", [])
    if isinstance(pain_categories, list) and not pain_categories:
        inf07["pain_matrix"] = []
        inf07["total_pains_detected"] = 0
        inf07["top_3_pains"] = []
        inf07["primary_pain"] = None
        inf07["fallback_used"] = True
        inf07["notes"] = (
            f"{str(inf07.get('notes', '')).strip()} "
            "Adjusted by validator: no collected pain categories, so pain matrix reset."
        ).strip()

    # ── INF-08 (uses INF-07 output) ────────────────────────
    inf08 = await call_llm(render_prompt("INF-08",
        CURRENT_ERP=_g(state, "d1_erp", "current_erp"),
        CURRENT_ECOMMERCE=_g(state, "d2_ecommerce", "current_ecommerce"),
        CURRENT_CRM=_g(state, "d3_crm", "current_crm"),
        TECH_STACK_AGE=_g(state, "d6_tech_age", "tech_stack_age"),
        CONTRACT_EXPIRY_SIGNAL=_g(state, "e3_contract_expiry", "contract_expiry_signal"),
        COMPETITOR_MENTIONS=_g(state, "e8_competitors", "competitor_mentions"),
        TOP_3_PAINS=str(inf07.get("top_3_pains", [])),
    ))

    return {
        "inf07_pain_matrix": inf07,
        "inf08_displacement": inf08,
    }


# ─────────────────────────────────────────────────────────────
# Phase 10 — Product & Persona Mapping (INF-09, INF-10, INF-11)
# ─────────────────────────────────────────────────────────────

async def run_phase10(state: dict) -> dict:
    """INF-09: Module Fit, INF-10: Entry Product, INF-11: Persona Targeting."""

    ctv = _company_type_validated(state)

    # ── INF-09 ──────────────────────────────────────────────
    pain_ids = [
        p.get("pain_id")
        for p in state.get("inf07_pain_matrix", {}).get("pain_matrix", [])
    ]
    inf09 = await call_llm(render_prompt("INF-09",
        PAIN_IDS=str(pain_ids),
        COMPANY_TYPE_VALIDATED=ctv,
        DIGITAL_PRESENCE_LEVEL=_g(state, "d11_digital_presence", "digital_presence_level"),
        TECH_MATURITY_SCORE=_g(state, "d13_tech_maturity", "tech_maturity_score"),
    ))

    # ── INF-10 (uses INF-09 output) ────────────────────────
    inf10 = await call_llm(render_prompt("INF-10",
        TOP_3_MODULES=str(inf09.get("top_3_modules", [])),
        DISPLACEMENT_ENTRY_ANGLE=state.get("inf08_displacement", {}).get("entry_angle", "null"),
        MECE_SEGMENT=state.get("inf05_mece_segment", {}).get("mece_segment", "null"),
        ENGAGEMENT_MODEL=state.get("inf05_mece_segment", {}).get("engagement_model", "null"),
    ))

    # ── INF-11 (uses INF-10 output) ────────────────────────
    inf11 = await call_llm(render_prompt("INF-11",
        PERSONA_TYPE=state.get("inf02_persona_classification", {}).get("persona_type", "null"),
        ENTRY_PRODUCT=inf10.get("entry_product", "null"),
        MATCHED_MODULES=str(inf09.get("matched_modules", [])),
    ))

    top = _top_contact(state)
    top_name = top.get("full_name")
    persona_map = inf11.get("persona_module_map")
    if isinstance(persona_map, list) and top_name:
        for row in persona_map:
            if isinstance(row, dict) and str(row.get("contact_name", "")).strip().lower() in {
                "from ct1", "null", ""
            }:
                row["contact_name"] = top_name

    return {
        "inf09_product_mapping": inf09,
        "inf10_entry_product": inf10,
        "inf11_persona_targeting": inf11,
    }


# ─────────────────────────────────────────────────────────────
# Phase 11 — Scoring & Routing (INF-12 through INF-16)
# ─────────────────────────────────────────────────────────────

async def run_phase11(state: dict) -> dict:
    """INF-12: Firmographic Score, INF-13: Persona Score,
    INF-14: Engagement Score, INF-15: Lead Qualification,
    INF-16: Routing."""

    ctv = _company_type_validated(state)
    top = _top_contact(state)

    # ── INF-12: Firmographic Score ──────────────────────────
    inf12 = await call_llm(render_prompt("INF-12",
        COMPANY_TYPE_VALIDATED=ctv,
        COMPANY_SUBTYPE_VALIDATED=state.get("inf01_type_validation", {}).get("company_subtype_validated", "null"),
        ANNUAL_REVENUE=_g(state, "b1_annual_revenue", "annualrevenue"),
        EMPLOYEE_COUNT=_g(state, "b2_employee_count", "numberofemployees"),
        YEAR_FOUNDED=_g(state, "b3_year_founded", "year_founded"),
        IS_ASI_TOP_40=_g(state, "c4_asi_top_40", "is_asi_top_40"),
        IS_PPAI_100=_g(state, "c5_ppai_100", "is_ppai_100"),
        ICP_TIER=state.get("inf04_icp_tier", {}).get("icp_tier", "null"),
    ))

    # ── INF-13: Persona Score ───────────────────────────────
    persona_for_scoring = state.get("inf02_persona_classification", {}).get("persona_type", "null")
    if persona_for_scoring == "Enterprise Executive":
        persona_for_scoring = "Visionary Owner"

    inf13 = await call_llm(render_prompt("INF-13",
        PERSONA_TYPE=persona_for_scoring,
        SENIORITY_LEVEL=top.get("seniority_level", "null"),
        DECISION_ROLE=top.get("decision_role", "null"),
        JOB_TITLE=top.get("jobtitle", "null"),
    ))
    if top.get("full_name"):
        inf13["contact_name"] = top.get("full_name")

    # ── INF-14: Engagement Score ────────────────────────────
    inf14 = await call_llm(render_prompt("INF-14",
        BUYING_SIGNAL_SCORE=str(state.get("inf06_signal_aggregation", {}).get("buying_signal_score", 0)),
        TOTAL_PAINS_DETECTED=str(state.get("inf07_pain_matrix", {}).get("total_pains_detected", 0)),
        GROWTH_TRAJECTORY=_g(state, "e5_growth", "growth_trajectory"),
        TRADE_SHOW_ATTENDANCE=_g(state, "e6_trade_shows", "trade_show_attendance"),
        SOCIAL_MEDIA_ACTIVITY=_g(state, "e10_social", "social_media_activity"),
        TECH_MATURITY_SCORE=_g(state, "d13_tech_maturity", "tech_maturity_score"),
    ))

    # ── INF-15: Lead Qualification (uses 12, 13, 14) ───────
    inf15 = await call_llm(render_prompt("INF-15",
        FIRMOGRAPHIC_SCORE=str(inf12.get("firmographic_score", 0)),
        PERSONA_FIT_SCORE=str(inf13.get("persona_fit_score", 0)),
        ENGAGEMENT_SCORE=str(inf14.get("engagement_score", 0)),
        ICP_TIER=state.get("inf04_icp_tier", {}).get("icp_tier", "null"),
        MECE_SEGMENT=state.get("inf05_mece_segment", {}).get("mece_segment", "null"),
    ))
    inf15["lead_qualification"] = _normalize_lead_label(inf15.get("lead_qualification"))

    # ── INF-16: Routing (uses INF-15) ──────────────────────
    inf16 = await call_llm(render_prompt("INF-16",
        COMPOSITE_SCORE=str(inf15.get("composite_score", 0)),
        LEAD_QUALIFICATION=inf15.get("lead_qualification", "null"),
        ENGAGEMENT_MODEL=state.get("inf05_mece_segment", {}).get("engagement_model", "null"),
        MECE_SEGMENT=state.get("inf05_mece_segment", {}).get("mece_segment", "null"),
        PRIMARY_PAIN=state.get("inf07_pain_matrix", {}).get("primary_pain", "null"),
        DISPLACEMENT_DIFFICULTY=state.get("inf08_displacement", {}).get("displacement_difficulty", "null"),
        DISPLACEMENT_STRATEGY=state.get("inf08_displacement", {}).get("displacement_strategy", "null"),
    ))

    return {
        "inf12_firmographic_score": inf12,
        "inf13_persona_score": inf13,
        "inf14_engagement_score": inf14,
        "inf15_lead_qualification": inf15,
        "inf16_routing": inf16,
    }
