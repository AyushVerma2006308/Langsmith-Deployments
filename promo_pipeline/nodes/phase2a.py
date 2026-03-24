"""Phase 2a — B1 through B7.  All can run in parallel."""
import asyncio
import re
from prompts.registry import render_prompt
from utils import call_llm, safe_get


async def _b1(state: dict) -> tuple[str, dict]:
    company = state["input_company_name"]
    prompt = render_prompt(
        "B1",
        COMPANY_NAME=company,
        LEGAL_NAME=safe_get(state, "a1_company_legal_name", "company", ""),
        EMPLOYEE_COUNT="N/A",
    )
    return "b1_annual_revenue", await call_llm(
        prompt,
        web_queries=[f"{company} annual revenue", f"{company} investor relations revenue"],
    )


async def _b2(state: dict) -> tuple[str, dict]:
    company = state["input_company_name"]
    prompt = render_prompt(
        "B2",
        COMPANY_NAME=company,
        LINKEDIN_URL=safe_get(state, "a3_linkedin_url", "linkedin_company_page", ""),
    )
    return "b2_employee_count", await call_llm(
        prompt,
        web_queries=[f"{company} employee count", f"{company} LinkedIn employees"],
    )


async def _b3(state: dict) -> tuple[str, dict]:
    company = state["input_company_name"]
    website = safe_get(state, "a2_website_url", "website", "")
    prompt = render_prompt(
        "B3",
        COMPANY_NAME=company,
        WEBSITE_URL=website,
    )
    return "b3_year_founded", await call_llm(
        prompt,
        web_queries=[f"{company} founded year", f"{company} history"],
    )


async def _b4(state: dict) -> tuple[str, dict]:
    company = state["input_company_name"]
    website = safe_get(state, "a2_website_url", "website", "")
    prompt = render_prompt(
        "B4",
        COMPANY_NAME=company,
        WEBSITE_URL=website,
    )
    return "b4_location_count", await call_llm(
        prompt,
        web_queries=[f"{company} offices locations", f"{company} global locations"],
    )


async def _b5(state: dict) -> tuple[str, dict]:
    company = state["input_company_name"]
    website = safe_get(state, "a2_website_url", "website", "")
    prompt = render_prompt(
        "B5",
        COMPANY_NAME=company,
        WEBSITE_URL=website,
    )
    return "b5_hq_location", await call_llm(
        prompt,
        web_queries=[f"{company} headquarters address", f"{company} HQ city state"],
    )


async def _b6(state: dict, annual_revenue: int | None) -> tuple[str, dict]:
    company = state["input_company_name"]
    prompt = render_prompt(
        "B6",
        COMPANY_NAME=company,
        ANNUAL_REVENUE=str(annual_revenue) if annual_revenue is not None else "null",
        COMPANY_TYPE=safe_get(state, "a4_company_type", "company_type", ""),
    )
    return "b6_order_volume", await call_llm(
        prompt,
        web_queries=[f"{company} monthly orders volume", f"{company} ecommerce order volume"],
    )


async def _b7(state: dict) -> tuple[str, dict]:
    company = state["input_company_name"]
    website = safe_get(state, "a2_website_url", "website", "")
    prompt = render_prompt(
        "B7",
        COMPANY_NAME=company,
        WEBSITE_URL=website,
    )
    return "b7_multi_brand", await call_llm(
        prompt,
        web_queries=[f"{company} brands portfolio", f"{company} subsidiaries brands"],
    )


def _to_int(value) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return int(value)
    text = str(value).strip()
    if not text or text.lower() in {"null", "none", "n/a", "na"}:
        return None
    cleaned = text.replace(",", "").replace("$", "")
    match = re.search(r"(-?\d+(?:\.\d+)?)", cleaned)
    if not match:
        return None
    number = float(match.group(1))
    suffix_match = re.search(r"([kmbt])", text.lower())
    if suffix_match:
        factor = {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000, "t": 1_000_000_000_000}
        number *= factor[suffix_match.group(1)]
    return int(number)


def _usd_compact(amount: int | None) -> str | None:
    if amount is None:
        return None
    abs_amount = abs(amount)
    if abs_amount >= 1_000_000_000:
        return f"${amount / 1_000_000_000:.1f}B"
    if abs_amount >= 1_000_000:
        return f"${amount / 1_000_000:.1f}M"
    if abs_amount >= 1_000:
        return f"${amount / 1_000:.1f}K"
    return f"${amount}"


def _normalize_revenue(revenue: dict, employees: int | None) -> dict:
    if not isinstance(revenue, dict):
        return revenue
    out = dict(revenue)
    annual = _to_int(out.get("annualrevenue"))
    display_int = _to_int(out.get("revenue_display"))
    if annual is None and display_int is not None:
        annual = display_int
    if annual is None:
        return out

    if (
        employees
        and employees >= 5000
        and annual < 1_000_000_000
        and (annual / max(employees, 1)) < 20_000
    ):
        annual *= 1000
        note = str(out.get("notes", "")).strip()
        out["notes"] = f"{note} Revenue adjusted by validator (likely M/B mismatch).".strip()
        out["fallback_used"] = True
        out["confidence"] = "low"

    out["annualrevenue"] = annual
    out["revenue_display"] = _usd_compact(annual)
    return out


def _normalize_location_count(locations: dict, employees: int | None) -> dict:
    if not isinstance(locations, dict):
        return locations
    out = dict(locations)
    count = _to_int(out.get("location_count"))
    if count is None or employees is None:
        return out

    min_expected = 1
    if employees >= 50_000:
        min_expected = 50
    elif employees >= 20_000:
        min_expected = 20
    elif employees >= 5_000:
        min_expected = 10
    elif employees >= 1_000:
        min_expected = 5

    if count < min_expected:
        out["location_count"] = min_expected
        note = str(out.get("notes", "")).strip()
        out["notes"] = (
            f"{note} Raised by validator: scale suggests at least {min_expected} locations."
        ).strip()
        out["fallback_used"] = True
        out["confidence"] = "low"
    return out


def _normalize_order_volume(order_volume: dict, revenue: int | None, company_type: str) -> dict:
    if not isinstance(order_volume, dict):
        return order_volume
    out = dict(order_volume)
    current = _to_int(out.get("order_volume_monthly"))
    if revenue is None:
        return out

    avg_order_value = {
        "distributor": 800,
        "supplier": 2000,
        "decorator": 500,
        "hybrid": 1200,
    }.get(str(company_type or "").strip().lower(), 1000)
    inferred = int(max(1, (revenue / 12) / avg_order_value))

    if current is None or current < max(50, inferred // 20) or current > inferred * 20:
        out["order_volume_monthly"] = inferred
        out["estimation_method"] = "revenue_inference"
        note = str(out.get("notes", "")).strip()
        out["notes"] = f"{note} Order volume adjusted by revenue-based validator.".strip()
        out["fallback_used"] = True
        out["confidence"] = "low"
    return out


async def run_phase2a(state: dict) -> dict:
    """Execute B1-B5/B7 concurrently, then B6 with validated revenue."""
    tasks = [_b1(state), _b2(state), _b3(state), _b4(state), _b5(state), _b7(state)]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    updates = {}
    for r in results:
        if isinstance(r, Exception):
            continue  # logged by tenacity
        key, val = r
        updates[key] = val

    employees = _to_int(safe_get(updates, "b2_employee_count", "numberofemployees"))
    if "b1_annual_revenue" in updates:
        updates["b1_annual_revenue"] = _normalize_revenue(updates["b1_annual_revenue"], employees)

    if "b4_location_count" in updates:
        updates["b4_location_count"] = _normalize_location_count(updates["b4_location_count"], employees)

    annual_revenue = _to_int(safe_get(updates, "b1_annual_revenue", "annualrevenue"))
    b6_key, b6_val = await _b6(state, annual_revenue)
    updates[b6_key] = _normalize_order_volume(
        b6_val,
        annual_revenue,
        safe_get(state, "a4_company_type", "company_type", ""),
    )
    return updates
