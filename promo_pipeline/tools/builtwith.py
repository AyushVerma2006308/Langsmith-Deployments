"""BuiltWith API wrapper — technology stack detection."""
import os, httpx
from tenacity import retry, stop_after_attempt, wait_exponential

BW_KEY = os.getenv("BUILTWITH_KEY", "")


@retry(stop=stop_after_attempt(2), wait=wait_exponential(min=1, max=8))
async def lookup_tech(domain: str) -> dict:
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.get(
            "https://api.builtwith.com/v21/api.json",
            params={"KEY": BW_KEY, "LOOKUP": domain},
        )
        r.raise_for_status()
        return r.json()