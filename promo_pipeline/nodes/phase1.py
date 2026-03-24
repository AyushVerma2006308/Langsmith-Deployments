"""Phase 1 nodes — A1 through A7, executed SEQUENTIALLY."""
# Line 2 — CHANGE:
from prompts.registry import render_prompt

# This now works because we added render_prompt above.
# Make sure ALL node files use this import instead of directly accessing REGISTRY.
from utils import call_llm, safe_get, log


async def run_a1(state: dict) -> dict:
    company = state["input_company_name"]
    prompt = render_prompt(
        "A1",
        COMPANY_NAME=company,
        KNOWN_WEBSITE=state.get("input_known_website", "N/A"),
        KNOWN_LOCATION=state.get("input_known_location", "N/A"),
    )
    result = await call_llm(
        prompt,
        web_queries=[
            f"{company} official legal name",
            f"{company} company profile",
        ],
    )
    log.info("A1 done: %s", result.get("company"))
    return {"a1_company_legal_name": result}


async def run_a2(state: dict) -> dict:
    company = state["input_company_name"]
    legal = safe_get(state, "a1_company_legal_name", "company", "N/A")
    prompt = render_prompt(
        "A2",
        COMPANY_NAME=company,
        COMPANY_LEGAL_NAME=legal,
    )
    result = await call_llm(
        prompt,
        web_queries=[
            f"{company} official website",
            f"{legal} official site",
        ],
    )
    log.info("A2 done: %s", result.get("website"))
    return {"a2_website_url": result}


async def run_a3(state: dict) -> dict:
    company = state["input_company_name"]
    website = safe_get(state, "a2_website_url", "website", "N/A")
    prompt = render_prompt(
        "A3",
        COMPANY_NAME=company,
        WEBSITE_URL=website,
    )
    return {
        "a3_linkedin_url": await call_llm(
            prompt,
            web_queries=[f"{company} LinkedIn company page", website],
        )
    }


async def run_a4(state: dict) -> dict:
    company = state["input_company_name"]
    website = safe_get(state, "a2_website_url", "website", "N/A")
    prompt = render_prompt(
        "A4",
        COMPANY_NAME=company,
        WEBSITE_URL=website,
    )
    return {
        "a4_company_type": await call_llm(
            prompt,
            web_queries=[f"{company} business model supplier distributor manufacturer", website],
        )
    }


async def run_a5(state: dict) -> dict:
    company = state["input_company_name"]
    website = safe_get(state, "a2_website_url", "website", "N/A")
    ctype = safe_get(state, "a4_company_type", "company_type", "N/A")
    prompt = render_prompt(
        "A5",
        COMPANY_NAME=company,
        WEBSITE_URL=website,
        COMPANY_TYPE=ctype,
    )
    return {
        "a5_company_subtype": await call_llm(
            prompt,
            web_queries=[f"{company} products services", f"{company} manufacturing distributor profile"],
        )
    }


async def run_a6(state: dict) -> dict:
    company = state["input_company_name"]
    website = safe_get(state, "a2_website_url", "website", "N/A")
    prompt = render_prompt(
        "A6",
        COMPANY_NAME=company,
        WEBSITE_URL=website,
    )
    return {
        "a6_product_categories": await call_llm(
            prompt,
            web_queries=[f"{company} product categories", website],
        )
    }


async def run_a7(state: dict) -> dict:
    company = state["input_company_name"]
    website = safe_get(state, "a2_website_url", "website", "N/A")
    prompt = render_prompt(
        "A7",
        COMPANY_NAME=company,
        WEBSITE_URL=website,
    )
    return {
        "a7_top_clients": await call_llm(
            prompt,
            web_queries=[f"{company} key customers clients", f"{company} case studies customers"],
        )
    }
