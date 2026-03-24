"""Apollo.io API wrapper — company enrichment + People API Search.

People API Search endpoint reference:
  POST https://api.apollo.io/api/v1/mixed_people/api_search

Key facts (from official docs):
  - Does NOT consume credits (optimised for API usage).
  - Does NOT return emails or phone numbers — use People Enrichment
    or Bulk People Enrichment for that.
  - Requires a **master** API key.
  - Auth via `x-api-key` header (or Bearer OAuth token).
  - All filter params are sent as **query parameters** on a POST.
  - Display limit: 50,000 records (100/page × 500 pages max). 
  - Rate limit: 600 calls / hour.
  - Response returns `last_name_obfuscated` (e.g. "Hu***n"), not full
    last names.
"""
import logging
import os, httpx
from tenacity import retry, stop_after_attempt, wait_exponential
    
APOLLO_KEY = os.getenv("APOLLO_API_KEY", "").strip()
BASE = "https://api.apollo.io/api/v1"  # note: /api/v1, not /v1
APOLLO_WEBHOOK_URL = os.getenv("APOLLO_WEBHOOK_URL", "").strip()
log = logging.getLogger("promo_pipeline")
_warned_missing_phone_webhook = False
_warned_test_webhook = False


def _is_test_webhook_url(url: str) -> bool:
    text = (url or "").strip().lower()
    return "/webhook-test/" in text


# ── Company Enrichment (unchanged) ──────────────────────────────
@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=15))
async def enrich_company(domain: str) -> dict:
    """Enrich a company by domain via Apollo Organizations Enrich."""
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.post(
            f"{BASE}/organizations/enrich",
            headers={"x-api-key": APOLLO_KEY,
                     "Content-Type": "application/json",
                     "Cache-Control": "no-cache"},
            json={"domain": domain},
        )
        r.raise_for_status()
        return r.json().get("organization", {})


# ── People API Search ───────────────────────────────────────────
@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=15))
async def search_people_api(
    *,
    domains: list[str] | None = None,
    organization_ids: list[str] | None = None,
    person_titles: list[str] | None = None,
    include_similar_titles: bool = True,
    person_seniorities: list[str] | None = None,
    person_locations: list[str] | None = None,
    organization_locations: list[str] | None = None,
    organization_num_employees_ranges: list[str] | None = None,
    contact_email_status: list[str] | None = None,
    q_keywords: str | None = None,
    page: int = 1,
    per_page: int = 25,
) -> dict:
    """Search Apollo People API Search (POST /mixed_people/api_search).

    All parameters are passed as **query parameters** on a POST request.
    Returns the full response dict with keys `total_entries` and `people`.

    Response `people` objects contain:
      - id, first_name, last_name_obfuscated, title
      - last_refreshed_at
      - has_email, has_city, has_state, has_country, has_direct_phone
      - organization { name, has_industry, has_phone, … }

    NOTE: This endpoint does NOT return email addresses or phone numbers.
          Use People Enrichment to get contact details for specific IDs.
    """
    params: dict[str, str | list[str] | int | bool] = {
        "page": page,
        "per_page": per_page,
    }

    # Array params use the [] suffix per the OpenAPI spec
    if domains:
        params["q_organization_domains_list[]"] = domains
    if organization_ids:
        params["organization_ids[]"] = organization_ids
    if person_titles:
        params["person_titles[]"] = person_titles
        params["include_similar_titles"] = include_similar_titles
    if person_seniorities:
        params["person_seniorities[]"] = person_seniorities
    if person_locations:
        params["person_locations[]"] = person_locations
    if organization_locations:
        params["organization_locations[]"] = organization_locations
    if organization_num_employees_ranges:
        params["organization_num_employees_ranges[]"] = (
            organization_num_employees_ranges
        )
    if contact_email_status:
        params["contact_email_status[]"] = contact_email_status
    if q_keywords:
        params["q_keywords"] = q_keywords

    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.post(
            f"{BASE}/mixed_people/api_search",
            params=params,
            headers={
                "x-api-key": APOLLO_KEY,
                "Content-Type": "application/json",
                "Cache-Control": "no-cache",
            },
        )
        r.raise_for_status()
        return r.json()  # { total_entries, people: [...] }


# ── Convenience wrapper (used by Phase 5) ───────────────────────
async def search_contacts(
    domain: str,
    seniority: list[str] | None = None,
    titles: list[str] | None = None,
    limit: int = 10,
) -> list[dict]:
    """High-level helper: find Manager+ contacts at a domain.

    Wraps `search_people_api` and returns just the `people` list.
    Remember: last names are obfuscated and no emails/phones are
    returned — use People Enrichment by `id` for full contact data.
    """
    seniority = seniority or [
        "manager", "director", "vp", "c_suite",
        "head", "owner", "founder", "partner",
    ]
    resp = await search_people_api(
        domains=[domain],
        person_seniorities=seniority,
        person_titles=titles,
        per_page=limit,
        page=1
    )
    return resp.get("people", [])


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=15))
async def enrich_person(
    person_id: str | None = None,
    name: str | None = None,
    domain: str | None = None,
    reveal_phone_number: bool = True,
    reveal_personal_emails: bool = True,
    run_waterfall_phone: bool = False,
    run_waterfall_email: bool = False,
    webhook_url: str | None = None,
) -> dict:
    if not person_id and not (name and domain):
        raise ValueError(
            "Provide either person_id, or both name and domain for Apollo people/match."
        )

    final_webhook = (webhook_url or APOLLO_WEBHOOK_URL or "").strip()
    global _warned_test_webhook
    if final_webhook and _is_test_webhook_url(final_webhook) and not _warned_test_webhook:
        log.warning(
            "APOLLO_WEBHOOK_URL points to an n8n test webhook. "
            "This only works while the workflow is in Execute mode; "
            "use a production /webhook/ URL for stable phone enrichment."
        )
        _warned_test_webhook = True

    # Webhook is ONLY required for waterfall enrichment, NOT for reveal
    if (run_waterfall_phone or run_waterfall_email) and not final_webhook:
        raise ValueError(
            "Apollo waterfall enrichment requires webhook_url "
            "(or APOLLO_WEBHOOK_URL env var)."
        )

    params: dict[str, str | bool] = {
        "reveal_phone_number": reveal_phone_number,
        "reveal_personal_emails": reveal_personal_emails,
        "run_waterfall_phone": run_waterfall_phone,
        "run_waterfall_email": run_waterfall_email,
    }
    if person_id:
        params["id"] = person_id
    if name:
        params["name"] = name
    if domain:
        params["domain"] = domain
    if final_webhook:
        params["webhook_url"] = final_webhook

    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.post(
            f"{BASE}/people/match",
            params=params,
            headers={
                "x-api-key": APOLLO_KEY,
                "accept": "application/json",
                "Content-Type": "application/json",
                "Cache-Control": "no-cache",
            },
            json={},
        )
        r.raise_for_status()
        payload = r.json()
        person = payload.get("person")
        return person if isinstance(person, dict) else {}
