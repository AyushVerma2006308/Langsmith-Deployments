"""Web search tool — wraps SerpAPI / Tavily / Google Custom Search."""
import os, httpx
from tenacity import retry, stop_after_attempt, wait_exponential

SERPAPI_KEY = os.getenv("SERPAPI_KEY", "")


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
async def web_search(query: str, num_results: int = 5) -> list[dict]:
    """Return top search results as [{title, link, snippet}]."""
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            "https://serpapi.com/search",
            params={
                "q": query,
                "api_key": SERPAPI_KEY,
                "num": num_results,
                "engine": "google",
            },
        )
        resp.raise_for_status()
        data = resp.json()
    return [
        {
            "title": r.get("title", ""),
            "link": r.get("link", ""),
            "snippet": r.get("snippet", ""),
        }
        for r in data.get("organic_results", [])
    ]


@retry(stop=stop_after_attempt(2), wait=wait_exponential(min=1, max=8))
async def fetch_page_text(url: str, max_chars: int = 12_000) -> str:
    """Fetch a page and return trimmed text (for source verification)."""
    async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
        resp = await client.get(url, headers={"User-Agent": "PromoBot/1.0"})
        resp.raise_for_status()
    return resp.text[:max_chars]