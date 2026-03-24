"""Phase 5 — CT1 through CT7 for each Manager+ contact.

Apollo People API Search response shape (per official docs):
  {
    "id": "67bdafd0...",
    "first_name": "Andrew",
    "last_name_obfuscated": "Hu***n",   # NOT the full last name
    "title": "Professor and Neuroscientist",
    "last_refreshed_at": "2025-11-04T23:20:32.690+00:00",
    "has_email": true,
    "has_city": true,
    "has_state": true,
    "has_country": true,
    "has_direct_phone": "Yes",
    "organization": { "name": "Scicomm Media", ... }
  }

IMPORTANT:
  - People API Search does NOT return emails or phone numbers.
  - Last names are obfuscated (e.g. "Hu***n").
  - To get full contact data, call `enrich_person(person_id)` which
    hits the People Enrichment endpoint.
"""
import asyncio 
import httpx
from tools.apollo import search_contacts, enrich_person
from prompts.registry import render_prompt
from utils import call_llm, safe_get, log


def _build_contact_name(apollo_person: dict, enriched: dict) -> str:
    """Build a usable contact name from Apollo data.

    People API Search gives `first_name` + `last_name_obfuscated`.
    People Enrichment gives full `first_name` + `last_name`.
    Prefer enriched data when available.
    """
    if enriched:
        first = enriched.get("first_name", "")
        last = enriched.get("last_name", "")
        if first and last:
            return f"{first} {last}"
    # Fallback to API Search data (obfuscated last name)
    first = apollo_person.get("first_name", "")
    last_obf = apollo_person.get("last_name_obfuscated", "")
    return f"{first} {last_obf}".strip()


async def _enrich_one_contact(state: dict, apollo_person: dict) -> dict:
    """Enrich one Apollo person via People Enrichment, then run CT1-CT7."""
    person_id = apollo_person.get("id", "")
    company = state["input_company_name"]
    website = safe_get(state, "a2_website_url", "website", "")
    employee_count = str(safe_get(state, "b2_employee_count",
                                  "numberofemployees", ""))

    # ── Step 1: Enrich to get full name, email, phone ────────────
    enriched = {}
    if person_id:
        try:
            enriched = await enrich_person(person_id, reveal_phone_number=True)
        except Exception as e:
            log.warning("People Enrichment failed for %s: %s", person_id, e)

    name = _build_contact_name(apollo_person, enriched)
    title = enriched.get("title") or apollo_person.get("title", "")
    org_name = (apollo_person.get("organization") or {}).get("name", company)

    log.info("Phase 5 enriching: %s (%s @ %s)", name, title, org_name)

    # ── Step 2: Run CT1-CT7 prompts sequentially ─────────────────
    ct1 = await call_llm(render_prompt(
        "CT1", COMPANY_NAME=company,
        LINKEDIN_URL=safe_get(state, "a3_linkedin_url",
                              "linkedin_company_page", ""),
        TARGET_ROLE=title,
    ))
    ct2 = await call_llm(render_prompt(
        "CT2", CONTACT_NAME=name, COMPANY_NAME=company, WEBSITE_URL=website,
    ))
    ct3 = await call_llm(render_prompt(
        "CT3", CONTACT_NAME=name, COMPANY_NAME=company, WEBSITE_URL=website,
    ))
    ct4 = await call_llm(render_prompt(
        "CT4", CONTACT_NAME=name, COMPANY_NAME=company,
    ))
    ct5 = await call_llm(render_prompt(
        "CT5", CONTACT_NAME=name, COMPANY_NAME=company,
        LINKEDIN_CONTACT=ct4.get("linkedin_contact", ""),
    ))
    ct6 = await call_llm(render_prompt(
        "CT6", JOB_TITLE=ct5.get("jobtitle", title),
    ))
    ct7 = await call_llm(render_prompt(
        "CT7", JOB_TITLE=ct5.get("jobtitle", title),
        SENIORITY_LEVEL=ct6.get("seniority_level", ""),
        COMPANY_SIZE=employee_count,
    ))

    return {
        # Prefer enriched data, fall back to API Search / CT results
        "apollo_person_id": person_id,
        "firstname": enriched.get("first_name") or ct1.get("firstname"),
        "lastname": enriched.get("last_name") or ct1.get("lastname"),
        "full_name": name,
        "email": enriched.get("email") or ct2.get("email"),
        "phone": enriched.get("phone_numbers", [{}])[0].get("sanitized_number")
                 if enriched.get("phone_numbers") else ct3.get("phone"),
        "linkedin_contact": enriched.get("linkedin_url")
                            or ct4.get("linkedin_contact"),
        "jobtitle": ct5.get("jobtitle", title),
        "seniority_level": ct6.get("seniority_level"),
        "decision_role": ct7.get("decision_role"),
        "organization_name": org_name,
        "has_email": apollo_person.get("has_email", False),
        "has_direct_phone": apollo_person.get("has_direct_phone", ""),
        "ct1_raw": ct1, "ct2_raw": ct2, "ct3_raw": ct3,
        "ct4_raw": ct4, "ct5_raw": ct5, "ct6_raw": ct6, "ct7_raw": ct7,
    }


async def _enrich_one_contact(contact: dict, state: dict, llm) -> dict:
    """Enrich a single Apollo contact through CT1–CT7."""
    
    company_name = state.get("input_company_name", "")
    website_url = state.get("a2_website_url", {}).get("website", "")
    
    # ── CT1: Verify Full Name ──
    ct1 = await _call_llm(llm, render_prompt("CT1",
        COMPANY_NAME=company_name,
        APOLLO_FIRST_NAME=contact.get("first_name", "") or "",
        APOLLO_LAST_NAME=contact.get("last_name", "") or "",
        WEBSITE_URL=website_url,
    ))
    
    # Resolve contact name from CT1 — fallback to Apollo data
    contact_name = ct1.get("contact_full_name") or \
        f"{contact.get('first_name', '')} {contact.get('last_name', '')}".strip()
    
    # ── CT2: Verify Email ──
    ct2 = await _call_llm(llm, render_prompt("CT2",
        CONTACT_NAME=contact_name,
        COMPANY_NAME=company_name,
        APOLLO_EMAIL=contact.get("email", "") or "",
        WEBSITE_URL=website_url,
    ))
    
    # ── CT3: Verify Phone ──
    ct3 = await _call_llm(llm, render_prompt("CT3",
        CONTACT_NAME=contact_name,
        COMPANY_NAME=company_name,
        APOLLO_PHONE=contact.get("phone", "") or "null",
        WEBSITE_URL=website_url,
    ))
    
    # ── CT4: Verify LinkedIn ──
    apollo_linkedin = contact.get("linkedin_url", "") or ""
    ct4 = await _call_llm(llm, render_prompt("CT4",
        CONTACT_NAME=contact_name,
        COMPANY_NAME=company_name,
        APOLLO_LINKEDIN_URL=apollo_linkedin,
    ))
    
    # ── CT5: Verify Job Title ──
    contact_linkedin = ct4.get("contact_linkedin") or apollo_linkedin
    ct5 = await _call_llm(llm, render_prompt("CT5",
        CONTACT_NAME=contact_name,
        COMPANY_NAME=company_name,
        APOLLO_TITLE=contact.get("title", "") or "",
        CONTACT_LINKEDIN=contact_linkedin,
    ))
    
    # ── CT6: Seniority Level (computed) ──
    job_title = ct5.get("contact_job_title") or contact.get("title", "")
    ct6 = await _call_llm(llm, render_prompt("CT6",
        JOB_TITLE=job_title,
    ))
    
    # ── CT7: Decision Role (computed) ──
    seniority = ct6.get("seniority_level", "")
    ct7 = await _call_llm(llm, render_prompt("CT7",
        JOB_TITLE=job_title,
        SENIORITY_LEVEL=seniority,
    ))
    
    return {
        "apollo_person_id": contact.get("id", ""),
        "firstname": contact.get("first_name", ""),
        "lastname": contact.get("last_name", ""),
        "full_name": contact_name,
        "email": contact.get("email"),
        "phone": contact.get("phone"),
        "linkedin_contact": apollo_linkedin,
        "jobtitle": job_title,
        "seniority_level": ct6.get("seniority_level"),
        "decision_role": ct7.get("decision_role"),
        "organization_name": contact.get("organization_name", company_name),
        "has_email": bool(contact.get("email")),
        "has_direct_phone": "Yes" if contact.get("phone") else "No",
        "ct1_raw": ct1,
        "ct2_raw": ct2,
        "ct3_raw": ct3,
        "ct4_raw": ct4,
        "ct5_raw": ct5,
        "ct6_raw": ct6,
        "ct7_raw": ct7,
    }


def _normalize_domain(raw_website: str) -> str:
    website = (raw_website or "").strip()
    if not website:
        return ""
    if "://" not in website:
        website = f"https://{website}"
    host = (httpx.URL(website).host or "").strip().lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def _phase5_contact_name(person: dict, enriched: dict) -> str:
    first = (enriched.get("first_name") or person.get("first_name") or "").strip()
    last = (
        enriched.get("last_name")
        or person.get("last_name")
        or person.get("last_name_obfuscated")
        or ""
    ).strip()
    full_name = f"{first} {last}".strip()
    return full_name or person.get("name", "Unknown Contact")


_INCLUDE_TITLE_HINTS = (
    "chief",
    "ceo",
    "coo",
    "cio",
    "cto",
    "cfo",
    "president",
    "vice president",
    "vp ",
    "operations",
    "supply chain",
    "procurement",
    "purchasing",
    "merchandising",
    "ecommerce",
    "technology",
    "it",
    "systems",
    "digital",
    "marketing",
    "finance",
)

_EXCLUDE_TITLE_HINTS = (
    "talent",
    "recruit",
    "human resources",
    "people partner",
    "hr",
)


def _is_relevant_title(title: str) -> bool:
    t = (title or "").strip().lower()
    if not t:
        return False
    if any(x in t for x in _EXCLUDE_TITLE_HINTS):
        return False
    return any(x in t for x in _INCLUDE_TITLE_HINTS)


async def _phase5_enrich_contact(state: dict, person: dict) -> dict:
    person_id = person.get("id", "")
    enriched = {}
    if person_id:
        try:
            enriched = await enrich_person(person_id, reveal_phone_number=True)
        except Exception as exc:
            log.warning("People Enrichment failed for %s: %s", person_id, exc)

    company = state["input_company_name"]
    website = safe_get(state, "a2_website_url", "website", "")
    name = _phase5_contact_name(person, enriched)
    title = (enriched.get("title") or person.get("title") or "").strip()
    first_name = (enriched.get("first_name") or person.get("first_name") or "").strip()
    last_name = (
        enriched.get("last_name")
        or person.get("last_name")
        or person.get("last_name_obfuscated")
        or ""
    ).strip()
    apollo_email = (enriched.get("email") or person.get("email") or "").strip()
    apollo_phone = ""
    if enriched.get("phone_numbers") and isinstance(enriched["phone_numbers"][0], dict):
        apollo_phone = (
            enriched["phone_numbers"][0].get("sanitized_number")
            or enriched["phone_numbers"][0].get("raw_number")
            or ""
        )
    apollo_linkedin = (
        enriched.get("linkedin_url")
        or person.get("linkedin_url")
        or ""
    ).strip()
    employee_count = str(
        safe_get(state, "b2_employee_count", "numberofemployees", "")
    )

    ct1 = await call_llm(
        render_prompt(
            "CT1",
            COMPANY_NAME=company,
            LINKEDIN_URL=safe_get(
                state, "a3_linkedin_url", "linkedin_company_page", ""
            ),
            TARGET_ROLE=title,
            APOLLO_FIRST_NAME=first_name,
            APOLLO_LAST_NAME=last_name,
            WEBSITE_URL=website,
        )
    )
    ct2 = await call_llm(
        render_prompt(
            "CT2",
            CONTACT_NAME=name,
            COMPANY_NAME=company,
            WEBSITE_URL=website,
            APOLLO_EMAIL=apollo_email,
        )
    )
    ct3 = await call_llm(
        render_prompt(
            "CT3",
            CONTACT_NAME=name,
            COMPANY_NAME=company,
            WEBSITE_URL=website,
            APOLLO_PHONE=apollo_phone,
        )
    )
    ct4 = await call_llm(
        render_prompt(
            "CT4",
            CONTACT_NAME=name,
            COMPANY_NAME=company,
            APOLLO_LINKEDIN_URL=apollo_linkedin,
        )
    )
    ct5 = await call_llm(
        render_prompt(
            "CT5",
            CONTACT_NAME=name,
            COMPANY_NAME=company,
            LINKEDIN_CONTACT=ct4.get("linkedin_contact", ""),
            APOLLO_TITLE=title,
            CONTACT_LINKEDIN=ct4.get("linkedin_contact", "") or apollo_linkedin,
        )
    )
    ct6 = await call_llm(
        render_prompt("CT6", JOB_TITLE=ct5.get("jobtitle", title))
    )
    ct7 = await call_llm(
        render_prompt(
            "CT7",
            JOB_TITLE=ct5.get("jobtitle", title),
            SENIORITY_LEVEL=ct6.get("seniority_level", ""),
            COMPANY_SIZE=employee_count,
        )
    )

    phone_numbers = enriched.get("phone_numbers") or []
    phone = ct3.get("phone")
    if phone_numbers and isinstance(phone_numbers[0], dict):
        phone = phone_numbers[0].get("sanitized_number") or phone
    apollo_has_direct_phone = str(person.get("has_direct_phone", "")).strip().lower() == "yes"
    if phone:
        phone_enrichment_status = "resolved"
    elif apollo_has_direct_phone:
        phone_enrichment_status = "requested_not_returned"
    else:
        phone_enrichment_status = "not_available"

    return {
        "apollo_person_id": person_id,
        "firstname": enriched.get("first_name") or ct1.get("firstname"),
        "lastname": enriched.get("last_name") or ct1.get("lastname"),
        "full_name": name,
        "email": enriched.get("email") or ct2.get("email"),
        "phone": phone,
        "linkedin_contact": enriched.get("linkedin_url") or ct4.get("linkedin_contact"),
        "jobtitle": ct5.get("jobtitle", title),
        "seniority_level": ct6.get("seniority_level"),
        "decision_role": ct7.get("decision_role"),
        "organization_name": (person.get("organization") or {}).get("name", company),
        "has_email": bool(enriched.get("email") or ct2.get("email")),
        "has_direct_phone": "Yes" if phone else "No",
        "apollo_has_direct_phone": apollo_has_direct_phone,
        "phone_enrichment_status": phone_enrichment_status,
        "ct1_raw": ct1,
        "ct2_raw": ct2,
        "ct3_raw": ct3,
        "ct4_raw": ct4,
        "ct5_raw": ct5,
        "ct6_raw": ct6,
        "ct7_raw": ct7,
    }


async def run_phase5(state: dict) -> dict:
    """Discover Apollo contacts and enrich each through CT1-CT7."""
    domain = _normalize_domain(safe_get(state, "a2_website_url", "website", ""))
    if not domain:
        return {"contacts": []}

    try:
        people = await search_contacts(
            domain,
            titles=[
                "chief executive officer",
                "chief operating officer",
                "chief supply chain officer",
                "chief procurement officer",
                "vice president operations",
                "vice president supply chain",
                "director operations",
                "director supply chain",
                "operations",
                "supply chain",
                "procurement",
                "purchasing",
                "ecommerce",
                "technology",
                "IT",
                "digital",
                "marketing",
                "finance",
            ],
            limit=15,
        )
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        if code == 403:
            details = ""
            try:
                payload = exc.response.json()
                details = payload.get("error_code") or payload.get("error") or ""
            except Exception:
                pass
            suffix = f" ({details})" if details else ""
            log.info("Phase5 skipped: Apollo people search not accessible%s.", suffix)
            return {"contacts": []}
        log.warning("Phase5 skipped: Apollo HTTP %s for domain %s", code, domain)
        return {"contacts": []}
    except Exception as exc:
        log.warning("Phase5 skipped: Apollo search failed for %s: %s", domain, exc)
        return {"contacts": []}

    if not people:
        log.info("Phase5: no Apollo contacts found for %s", domain)
        return {"contacts": []}

    filtered = [p for p in people if _is_relevant_title(p.get("title", ""))]
    if filtered:
        people = filtered
    people = people[:5]

    sem = asyncio.Semaphore(3)

    async def _limited(person: dict):
        async with sem:
            return await _phase5_enrich_contact(state, person)

    results = await asyncio.gather(
        *[_limited(person) for person in people],
        return_exceptions=True,
    )
    contacts = [r for r in results if not isinstance(r, Exception)]
    failures = len(results) - len(contacts)
    if failures:
        log.warning("Phase5: %d contacts failed enrichment", failures)
    return {"contacts": contacts}
