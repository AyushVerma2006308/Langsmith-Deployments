"""Phase 3 — D1-D12 (parallel web), then D13 (computed)."""
import asyncio
from prompts.registry import render_prompt
from utils import call_llm, safe_get


async def _run(pid: str, key: str, state: dict, **kw) -> tuple[str, dict]:
    company = kw.get("COMPANY_NAME", state.get("input_company_name", ""))
    website = kw.get("WEBSITE_URL", safe_get(state, "a2_website_url", "website", ""))
    search_map = {
        "D1": f"{company} ERP system",
        "D2": f"{company} ecommerce platform",
        "D3": f"{company} CRM system",
        "D4": f"{company} accounting software",
        "D6": f"{company} website redesign platform migration",
        "D7": f"{company} order tracking spreadsheet excel",
        "D8": f"{company} website performance pagespeed",
        "D9": f"{company} PromoStandards",
        "D10": f"{company} EDI integration",
        "D11": f"{company} digital ecommerce presence",
        "D12": f"{company} operations automation",
    }
    queries = [search_map.get(pid, company)]
    if website:
        queries.append(str(website))
    return key, await call_llm(render_prompt(pid, **kw), web_queries=queries)


def _to_int(value, default: int = 0) -> int:
    try:
        if value is None:
            return default
        return int(float(str(value).replace(",", "").strip()))
    except Exception:
        return default


def _is_truthy(value) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def _normalize_tech_stack(state: dict, updates: dict) -> dict:
    """Correct implausible enterprise-tech outputs with deterministic rules."""
    out = dict(updates)
    employees = _to_int(safe_get(state, "b2_employee_count", "numberofemployees", 0), 0)
    website = safe_get(state, "a2_website_url", "website", "")
    d11 = out.get("d11_digital_presence", {})
    d8 = out.get("d8_website_score", {})
    d10 = out.get("d10_edi", {})
    digital_level = ""
    if isinstance(d11, dict):
        digital_level = str(d11.get("digital_presence_level", "")).strip()
    website_score = 0
    if isinstance(d8, dict):
        website_score = _to_int(d8.get("website_tech_score"), 0)
    strong_digital = digital_level in {"FunctionalEcommerce", "AdvancedEcommerce"} or website_score >= 7
    has_edi = isinstance(d10, dict) and _is_truthy(d10.get("has_edi"))

    if employees >= 10_000 or strong_digital:
        d2 = out.get("d2_ecommerce")
        if isinstance(d2, dict):
            current = str(d2.get("current_ecommerce", "")).strip().lower()
            if current in {"none", "null", ""} and website:
                d2["current_ecommerce"] = "Custom/Proprietary Ecommerce"
                d2["fallback_used"] = True
                d2["confidence"] = "low"
                d2["notes"] = (
                    f"{str(d2.get('notes', '')).strip()} "
                    "Adjusted by validator: large enterprise with active website unlikely to have no ecommerce."
                ).strip()
                out["d2_ecommerce"] = d2

        d1 = out.get("d1_erp")
        if isinstance(d1, dict) and employees >= 10_000:
            erp = str(d1.get("current_erp", "")).strip().lower()
            if erp in {"netsuite", "none", "null", ""}:
                d1["current_erp"] = "Enterprise ERP (likely SAP/Oracle) - verify"
                d1["fallback_used"] = True
                d1["confidence"] = "low"
                d1["notes"] = (
                    f"{str(d1.get('notes', '')).strip()} "
                    "Adjusted by validator: scale suggests enterprise ERP."
                ).strip()
                out["d1_erp"] = d1

        d7 = out.get("d7_spreadsheet")
        if isinstance(d7, dict) and _is_truthy(d7.get("uses_spreadsheet_orders")) and (
            employees >= 10_000 or has_edi or strong_digital
        ):
            d7["uses_spreadsheet_orders"] = False
            d7["fallback_used"] = True
            d7["confidence"] = "low"
            d7["notes"] = (
                f"{str(d7.get('notes', '')).strip()} "
                "Adjusted by validator: large-enterprise spreadsheet-only order handling is unlikely."
            ).strip()
            out["d7_spreadsheet"] = d7

        d12 = out.get("d12_automation")
        if isinstance(d12, dict):
            level = _to_int(d12.get("process_automation_level"), 0)
            target_floor = 0
            if employees >= 10_000 or has_edi or strong_digital:
                target_floor = 3
            if employees >= 10_000 and has_edi and strong_digital:
                target_floor = 4
            if target_floor and 0 < level < target_floor:
                d12["process_automation_level"] = target_floor
                d12["fallback_used"] = True
                d12["confidence"] = "low"
                d12["notes"] = (
                    f"{str(d12.get('notes', '')).strip()} "
                    f"Adjusted by validator: raised automation floor to {target_floor}."
                ).strip()
                out["d12_automation"] = d12

    return out


async def run_phase3_web(state: dict) -> dict:
    """D1-D12 in parallel."""
    name = state["input_company_name"]
    url = safe_get(state, "a2_website_url", "website", "")
    tasks = [
        _run("D1", "d1_erp", state, COMPANY_NAME=name, WEBSITE_URL=url),
        _run("D2", "d2_ecommerce", state, COMPANY_NAME=name, WEBSITE_URL=url),
        _run("D3", "d3_crm", state, COMPANY_NAME=name, WEBSITE_URL=url),
        _run("D4", "d4_accounting", state, COMPANY_NAME=name, WEBSITE_URL=url),
        _run("D6", "d6_tech_age", state, COMPANY_NAME=name, WEBSITE_URL=url,
             CURRENT_ERP="(pending)"),
        _run("D7", "d7_spreadsheet", state, COMPANY_NAME=name, CURRENT_ERP="(pending)"),
        _run("D8", "d8_website_score", state, WEBSITE_URL=url),
        _run("D9", "d9_promostandards", state, COMPANY_NAME=name, WEBSITE_URL=url),
        _run("D10", "d10_edi", state, COMPANY_NAME=name, WEBSITE_URL=url),
        _run("D11", "d11_digital_presence", state, WEBSITE_URL=url,
             CURRENT_ECOMMERCE="(pending)"),
        _run("D12", "d12_automation", state, COMPANY_NAME=name, WEBSITE_URL=url,
             CURRENT_ERP="(pending)"),
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    updates = {k: v for r in results if not isinstance(r, Exception) for k, v in [r]}
    return _normalize_tech_stack(state, updates)


async def run_d5(state: dict) -> dict:
    """D5 depends on D1 and D2."""
    prompt = render_prompt(
        "D5",
        COMPANY_NAME=state["input_company_name"],
        WEBSITE_URL=safe_get(state, "a2_website_url", "website", ""),
        CURRENT_ERP=safe_get(state, "d1_erp", "current_erp", "None"),
        CURRENT_ECOMMERCE=safe_get(state, "d2_ecommerce", "current_ecommerce", "None"),
    )
    return {"d5_integration": await call_llm(prompt)}


async def run_d13(state: dict) -> dict:
    """D13 — purely computed composite from D1-D12."""
    prompt = render_prompt(
        "D13",
        CURRENT_ERP=safe_get(state, "d1_erp", "current_erp", "null"),
        CURRENT_ECOMMERCE=safe_get(state, "d2_ecommerce", "current_ecommerce", "null"),
        CURRENT_CRM=safe_get(state, "d3_crm", "current_crm", "null"),
        CURRENT_ACCOUNTING=safe_get(state, "d4_accounting", "current_accounting", "null"),
        HAS_INTEGRATED_ECOMMERCE=str(
            safe_get(state, "d5_integration", "has_integrated_ecommerce", "null")
        ),
        TECH_STACK_AGE=str(safe_get(state, "d6_tech_age", "tech_stack_age", "null")),
        USES_SPREADSHEET_ORDERS=str(
            safe_get(state, "d7_spreadsheet", "uses_spreadsheet_orders", "null")
        ),
        WEBSITE_TECH_SCORE=str(
            safe_get(state, "d8_website_score", "website_tech_score", "null")
        ),
        HAS_PROMOSTANDARDS=str(
            safe_get(state, "d9_promostandards", "has_promostandards", "null")
        ),
        HAS_EDI=str(safe_get(state, "d10_edi", "has_edi", "null")),
        DIGITAL_PRESENCE_LEVEL=safe_get(
            state, "d11_digital_presence", "digital_presence_level", "null"
        ),
        PROCESS_AUTOMATION_LEVEL=str(
            safe_get(state, "d12_automation", "process_automation_level", "null")
        ),
    )
    result = await call_llm(prompt)

    employees = _to_int(safe_get(state, "b2_employee_count", "numberofemployees", 0), 0)
    if isinstance(result, dict) and employees >= 10_000:
        current = _to_int(result.get("tech_maturity_score"), 0)
        if 0 < current < 3:
            result["tech_maturity_score"] = 3
            result["fallback_used"] = True
            result["confidence"] = "low"
            result["notes"] = (
                f"{str(result.get('notes', '')).strip()} "
                "Adjusted by validator: enterprise scale implies baseline modern-partial maturity."
            ).strip()

    return {"d13_tech_maturity": result}
