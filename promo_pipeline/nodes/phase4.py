"""Phase 4 — E1-E10.  All run in parallel."""
import asyncio
from prompts.registry import render_prompt
from utils import call_llm, safe_get

_SIGNAL_MAP = [
    ("E1", "e1_hiring",   ["COMPANY_NAME", "WEBSITE_URL"]),
    ("E2", "e2_funding",  ["COMPANY_NAME"]),
    ("E3", "e3_contract_expiry", ["COMPANY_NAME", "CURRENT_ERP"]),
    ("E4", "e4_leadership", ["COMPANY_NAME"]),
    ("E5", "e5_growth",   ["COMPANY_NAME", "ANNUAL_REVENUE", "EMPLOYEE_COUNT"]),
    ("E6", "e6_trade_shows", ["COMPANY_NAME"]),
    ("E7", "e7_pain_points", ["COMPANY_NAME", "CURRENT_ERP", "USES_SPREADSHEET_ORDERS"]),
    ("E8", "e8_competitors", ["COMPANY_NAME"]),
    ("E9", "e9_seasonal", ["COMPANY_NAME", "TOP_CLIENTS", "PRODUCT_CATEGORIES"]),
    ("E10", "e10_social", ["COMPANY_NAME", "WEBSITE_URL"]),
]


def _resolve_kwargs(state: dict, fields: list[str]) -> dict:
    mapping = {
        "COMPANY_NAME": state["input_company_name"],
        "WEBSITE_URL": safe_get(state, "a2_website_url", "website", ""),
        "CURRENT_ERP": safe_get(state, "d1_erp", "current_erp", ""),
        "USES_SPREADSHEET_ORDERS": str(safe_get(
            state, "d7_spreadsheet", "uses_spreadsheet_orders", ""
        )),
        "ANNUAL_REVENUE": str(safe_get(state, "b1_annual_revenue",
                                       "annualrevenue", "")),
        "EMPLOYEE_COUNT": str(safe_get(state, "b2_employee_count",
                                       "numberofemployees", "")),
        "TOP_CLIENTS": safe_get(state, "a7_top_clients", "top_clients", ""),
        "PRODUCT_CATEGORIES": safe_get(state, "a6_product_categories",
                                       "product_categories", ""),
    }
    return {f: mapping.get(f, "") for f in fields}


def _is_truthy(value) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def _is_null_like(value) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip().lower() in {"", "null", "none", "n/a", "na"}
    return False


def _clean_buying_signals(state: dict, updates: dict) -> dict:
    """Deterministic corrections to prevent high-confidence hallucinations."""
    cleaned = dict(updates)

    # Prevent fabricated promotional-industry trade show participation.
    e6 = cleaned.get("e6_trade_shows", {})
    if isinstance(e6, dict):
        attendance = str(e6.get("trade_show_attendance", "")).lower()
        mentions_promo_show = ("ppai" in attendance) or ("asi show" in attendance)
        not_in_membership = (
            _is_null_like(safe_get(state, "c1_asi_number", "asi_number", None))
            and _is_null_like(safe_get(state, "c2_ppai_number", "ppai_number", None))
            and _is_null_like(safe_get(state, "c3_sage_number", "sage_number", None))
            and not _is_truthy(safe_get(state, "c4_asi_top_40", "is_asi_top_40", False))
            and not _is_truthy(safe_get(state, "c5_ppai_100", "is_ppai_100", False))
        )
        if mentions_promo_show and not_in_membership:
            e6["trade_show_attendance"] = None
            e6["shows_attended"] = []
            e6["role"] = None
            e6["fallback_used"] = True
            e6["confidence"] = "low"
            e6["notes"] = (
                f"{str(e6.get('notes', '')).strip()} "
                "Adjusted by validator: no membership/list evidence for PPAI/ASI attendance."
            ).strip()
            cleaned["e6_trade_shows"] = e6

    return cleaned


async def run_phase4(state: dict) -> dict:
    async def _one(pid, key, fields):
        kw = _resolve_kwargs(state, fields)
        company = kw.get("COMPANY_NAME", state.get("input_company_name", ""))
        website = kw.get("WEBSITE_URL", safe_get(state, "a2_website_url", "website", ""))
        search_map = {
            "E1": f"{company} hiring jobs",
            "E2": f"{company} funding acquisition investment",
            "E3": f"{company} ERP contract renewal RFP",
            "E4": f"{company} new CEO leadership change",
            "E5": f"{company} growth trajectory revenue trend",
            "E6": f"{company} trade show attendance",
            "E7": f"{company} pain points complaints process issues",
            "E8": f"{company} evaluating new platform competitors",
            "E9": f"{company} seasonal demand pattern",
            "E10": f"{company} social media activity LinkedIn followers",
        }
        queries = [search_map.get(pid, company)]
        if website:
            queries.append(str(website))
        return key, await call_llm(render_prompt(pid, **kw), web_queries=queries)

    tasks = [_one(pid, key, fields) for pid, key, fields in _SIGNAL_MAP]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    updates = {k: v for r in results if not isinstance(r, Exception) for k, v in [r]}
    return _clean_buying_signals(state, updates)
