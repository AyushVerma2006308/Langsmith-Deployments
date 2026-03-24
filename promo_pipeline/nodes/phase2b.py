"""Phase 2b — C1 through C5.  All can run in parallel."""
import asyncio
from prompts.registry import render_prompt
from utils import call_llm, safe_get


async def _run(pid: str, state_key: str, state: dict, **kw) -> tuple[str, dict]:
    prompt = render_prompt(pid, **kw)
    company = kw.get("COMPANY_NAME", state.get("input_company_name", ""))
    search_map = {
        "C1": f"{company} ASI number",
        "C2": f"{company} PPAI number",
        "C3": f"{company} SAGE number",
        "C4": f"{company} ASI Top 40",
        "C5": f"{company} PPAI 100",
    }
    queries = [search_map.get(pid, company)]
    website = kw.get("WEBSITE_URL", "")
    if website:
        queries.append(str(website))
    return state_key, await call_llm(prompt, web_queries=queries)


async def run_phase2b(state: dict) -> dict:
    name = state["input_company_name"]
    website = safe_get(state, "a2_website_url", "website", "")
    tasks = [
        _run("C1", "c1_asi_number", state,
             COMPANY_NAME=name, WEBSITE_URL=website),
        _run("C2", "c2_ppai_number", state,
             COMPANY_NAME=name, WEBSITE_URL=website),
        _run("C3", "c3_sage_number", state,
             COMPANY_NAME=name),
        _run("C4", "c4_asi_top_40", state,
             COMPANY_NAME=name),
        _run("C5", "c5_ppai_100", state,
             COMPANY_NAME=name),
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    return {k: v for r in results if not isinstance(r, Exception) for k, v in [r]}
