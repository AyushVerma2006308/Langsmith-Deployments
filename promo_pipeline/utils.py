"""Shared helpers: JSON validation, LLM call wrapper, logging."""
import asyncio
import json
import logging
import os
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from tenacity import retry, stop_after_attempt, wait_fixed
from tools.web_search import web_search

log = logging.getLogger("promo_pipeline")
WEB_SEARCH_DEBUG = os.getenv("WEB_SEARCH_DEBUG", "").strip().lower() in {
    "1",
    "true",
    "yes",
}

# Low-reasoning model for deterministic prompts
llm = ChatOpenAI(model="gpt-4o-mini", temperature=0, max_tokens=2048)


SYSTEM_MSG = SystemMessage(
    content=(
        "You are a deterministic research assistant. "
        "Follow the instructions exactly. Return ONLY valid JSON — "
        "no markdown fences, no commentary."
    )
)


@retry(stop=stop_after_attempt(2), wait=wait_fixed(2))
async def call_llm(
    prompt_text: str,
    *,
    web_queries: list[str] | None = None,
    web_results_per_query: int = 3,
) -> dict:
    """Send prompt to the LLM and parse the JSON response."""
    prompt = prompt_text
    context = await _build_web_context(web_queries or [], web_results_per_query)
    if context:
        prompt = (
            f"{prompt_text}\n\n"
            "---WEB SEARCH EVIDENCE---\n"
            f"{context}\n"
            "---END WEB SEARCH EVIDENCE---\n"
            "Use this evidence where relevant. If conflicting, prefer higher-confidence sources."
        )

    resp = await llm.ainvoke([SYSTEM_MSG, HumanMessage(content=prompt)])
    text = resp.content.strip()
    # Strip markdown fences if present
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(text)


async def _build_web_context(queries: list[str], num_results: int) -> str:
    cleaned = []
    seen = set()
    for query in queries:
        q = str(query or "").strip()
        if not q:
            continue
        if q.lower() in seen:
            continue
        seen.add(q.lower())
        cleaned.append(q)

    if not cleaned:
        return ""
    log.info("Web search attempted for %d queries.", len(cleaned))
    if WEB_SEARCH_DEBUG:
        log.info("Web search queries: %s", cleaned)

    async def _one(query: str):
        try:
            return query, await web_search(query, num_results=num_results)
        except Exception as exc:
            log.warning("Web search failed for query '%s': %s", query, exc)
            return query, []

    results = await asyncio.gather(*[_one(q) for q in cleaned], return_exceptions=False)
    lines: list[str] = []
    hit_count = 0
    for query, items in results:
        if not items:
            continue
        lines.append(f"Query: {query}")
        for idx, item in enumerate(items[:num_results], start=1):
            title = str(item.get("title", "")).strip()
            link = str(item.get("link", "")).strip()
            snippet = str(item.get("snippet", "")).strip()
            if title or link or snippet:
                lines.append(f"{idx}. {title} | {link}")
                if snippet:
                    lines.append(f"   Snippet: {snippet}")
                hit_count += 1

    if hit_count:
        log.info("Web search context added: %d result snippets from %d queries.", hit_count, len(cleaned))
    else:
        log.warning("Web search returned no snippets for %d queries.", len(cleaned))
    return "\n".join(lines)


def safe_get(state: dict, key: str, field: str, default=None):
    """Safely extract a nested field from a state dict entry."""
    obj = state.get(key)
    if isinstance(obj, dict):
        return obj.get(field, default)
    return default


async def close_llm_clients() -> None:
    """Close shared async HTTP clients to avoid event-loop shutdown warnings."""
    client = getattr(llm, "root_async_client", None)
    if client is not None and hasattr(client, "close"):
        await client.close()
