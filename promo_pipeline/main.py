"""Run the pipeline for a single company or a batch CSV."""
from dotenv import load_dotenv
load_dotenv()  # reads .env into os.environ
import asyncio, csv, json, sys, os, logging 
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse


def _clear_dead_local_proxy_settings() -> list[str]:
    """Remove known dead proxy env settings (127.0.0.1:9) that break API calls."""
    proxy_vars = (
        "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY",
        "http_proxy", "https_proxy", "all_proxy",
        "GIT_HTTP_PROXY", "GIT_HTTPS_PROXY",
        "git_http_proxy", "git_https_proxy",
    )
    removed = []
    for key in proxy_vars:
        value = os.getenv(key, "").strip()
        if "127.0.0.1:9" in value or "localhost:9" in value:
            os.environ.pop(key, None)
            removed.append(key)
    return removed


def _configure_langsmith() -> bool:
    """Enable LangSmith tracing when LANGSMITH_API_KEY is available."""
    api_key = os.getenv("LANGSMITH_API_KEY", "").strip()
    if not api_key:
        return False

    # Support both current and legacy tracing flags.
    os.environ.setdefault("LANGSMITH_TRACING", "true")
    os.environ.setdefault("LANGCHAIN_TRACING_V2", "true")
    os.environ.setdefault("LANGSMITH_PROJECT", "promo-pipeline")
    return True


_removed_proxy_vars = _clear_dead_local_proxy_settings()
_langsmith_enabled = _configure_langsmith()
from utils import close_llm_clients
from graph import pipeline

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("main")
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("openai").setLevel(logging.WARNING)
logging.getLogger("openai._base_client").setLevel(logging.WARNING)
if _removed_proxy_vars:
    log.info("Cleared dead proxy env vars: %s", ", ".join(_removed_proxy_vars))
if _langsmith_enabled:
    log.info(
        "LangSmith tracing enabled (project=%s)",
        os.getenv("LANGSMITH_PROJECT", "promo-pipeline"),
    )


def _safe_run_name(company_name: str) -> str:
    name = (company_name or "").strip() or "unknown-company"
    return f"promo-enrichment:{name[:80]}"


async def run_single(company_name: str,
                     website: str = "",
                     location: str = "",
                     source: str = "cli",
                     extra_metadata: dict | None = None) -> dict:
    """Run the full 65-prompt pipeline for one company."""
    initial_state = {
        "input_company_name": company_name,
        "input_known_website": website or None,
        "input_known_location": location or None,
        "errors": [],
    }
    metadata = {
        "source": source,
        "input_company_name": company_name,
    }
    if website:
        metadata["input_known_website"] = website
    if location:
        metadata["input_known_location"] = location
    if extra_metadata:
        metadata.update(extra_metadata)

    config = {
        "run_name": _safe_run_name(company_name),
        "tags": ["promo_pipeline", source],
        "metadata": metadata,
    }
    result = await pipeline.ainvoke(initial_state, config=config)
    return result["company_dossier"]


COMPANIES_FIELDS = [
    "record_id", "enrichment_timestamp", "company", "dba_name", "website",
    "website_status", "linkedin_company_page", "company_type",
    "company_subtype", "product_categories", "company_description",
    "annual_revenue", "revenue_confidence", "employees", "year_founded",
    "city", "state", "country", "location_count", "order_volume_monthly",
    "is_multi_brand", "parent_company", "current_erp", "current_ecommerce",
    "current_crm", "current_accounting", "has_integrated_ecommerce",
    "has_promostandards", "has_edi", "tech_maturity_level",
    "digital_presence_level", "total_open_roles", "hiring_departments",
    "growth_trajectory", "growth_evidence", "platforms_active", "record_valid",
    "exclusion_reason", "universe", "icp_fit", "icp_fit_reason",
    "data_confidence_level", "trigger_strength", "high_priority_triggers",
    "primary_segment", "segment_assignment_reason", "total_pains_detected",
    "dominant_pain_pattern", "primary_pain", "primary_pain_evidence",
    "displacement_target", "displacement_strategy", "lead_module",
    "wedge_pain", "entry_product", "entry_product_reason", "attach_phase1",
    "attach_next_bottleneck", "attach_expand_to", "route_assignment",
    "next_action", "lifecycle_stage", "urgency", "contact_count",
]

CONTACTS_FIELDS = [
    "record_id", "company", "company_domain", "universe", "icp_fit",
    "primary_segment", "entry_product", "dominant_pain", "firstname",
    "lastname", "email", "email_status", "phone", "phone_type",
    "linkedin_contact", "jobtitle", "seniority_level", "decision_role",
    "persona_type", "highlight_modules", "message_angle", "messaging_avoid",
]


def _obj(parent: dict, key: str) -> dict:
    value = parent.get(key, {})
    return value if isinstance(value, dict) else {}


def _first_non_empty(*values):
    for value in values:
        if value is None:
            continue
        if isinstance(value, str):
            text = value.strip()
            if not text or text.lower() in {"null", "none", "n/a", "na"}:
                continue
            return text
        return value
    return ""


def _to_int(value, default: int = 0) -> int:
    try:
        if value is None:
            return default
        if isinstance(value, bool):
            return int(value)
        return int(float(str(value).replace(",", "").strip()))
    except Exception:
        return default


def _bool_csv(value) -> str:
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if value is None:
        return ""
    text = str(value).strip().lower()
    if text in {"true", "yes", "1"}:
        return "TRUE"
    if text in {"false", "no", "0"}:
        return "FALSE"
    return ""


def _join(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return "; ".join(str(v).strip() for v in value if str(v).strip())
    return str(value).strip()


def _domain_from_website(website: str) -> str:
    raw = (website or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw if "://" in raw else f"https://{raw}")
    host = (parsed.netloc or parsed.path or "").strip().lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def _trigger_strength(score: int) -> str:
    if score >= 75:
        return "Strong"
    if score >= 45:
        return "Medium"
    if score > 0:
        return "Weak"
    return ""

def _lifecycle_stage(lead_qualification: str) -> str:
    mapping = {
        "SR": "Sales Ready",
        "HP": "High Priority",
        "MQL": "Marketing Qualified",
        "Unqualified": "Suspect",
    }
    return mapping.get(str(lead_qualification).strip(), "")


def _urgency(lead_qualification: str) -> str:
    mapping = {
        "SR": "High",
        "HP": "Medium",
        "MQL": "Standard",
        "Unqualified": "Low",
    }
    return mapping.get(str(lead_qualification).strip(), "")


def _extract_persona_map(dossier: dict, contact_name: str) -> dict:
    maps = _obj(dossier.get("inference", {}), "persona_targeting").get("persona_module_map")
    if not isinstance(maps, list) or not maps:
        return {}
    target = (contact_name or "").strip().lower()
    for row in maps:
        if isinstance(row, dict) and str(row.get("contact_name", "")).strip().lower() == target:
            return row
    first = maps[0]
    return first if isinstance(first, dict) else {}


def _build_company_row(source_row: dict, dossier: dict, idx: int) -> dict:
    company = dossier.get("company", {})
    identity = _obj(company, "identity")
    scale = _obj(company, "scale")
    tech = _obj(company, "tech_stack")
    signals = _obj(company, "buying_signals")
    inference = dossier.get("inference", {})
    contacts = dossier.get("contacts", []) or []

    hq = _obj(scale, "hq")
    hiring = _obj(signals, "hiring")
    social = _obj(signals, "social_media")
    pain = _obj(inference, "pain_matrix")
    displacement = _obj(inference, "displacement")
    entry = _obj(inference, "entry_product")
    routing = _obj(inference, "routing")
    lead = _obj(inference, "lead_qualification")
    icp = _obj(inference, "icp_tier")
    signal_agg = _obj(inference, "signal_aggregation")
    mece = _obj(inference, "mece_segment")
    modules = _obj(inference, "product_mapping")

    website = _first_non_empty(_obj(identity, "website").get("website"))
    roles = []
    if _to_int(hiring.get("ops_roles")) > 0:
        roles.append("operations")
    if _to_int(hiring.get("tech_roles")) > 0:
        roles.append("technology")
    if _to_int(hiring.get("sales_roles")) > 0:
        roles.append("sales")
    if _to_int(hiring.get("mgmt_roles")) > 0:
        roles.append("management")

    lead_label = _first_non_empty(lead.get("lead_qualification"))
    top_modules = modules.get("top_3_modules", [])
    lead_module = str(top_modules[0]) if isinstance(top_modules, list) and top_modules else ""

    return {
        "record_id": _first_non_empty(source_row.get("record_id"), source_row.get("RECORD_ID"), idx),
        "enrichment_timestamp": datetime.now(timezone.utc).isoformat(),
        "company": _first_non_empty(
            source_row.get("company_name"),
            source_row.get("COMPANY_NAME"),
            _obj(identity, "legal_name").get("company"),
            _obj(identity, "legal_name").get("official_legal_name"),
        ),
        "dba_name": _first_non_empty(_obj(identity, "legal_name").get("dba_name")),
        "website": website,
        "website_status": "active" if website else "",
        "linkedin_company_page": _first_non_empty(_obj(identity, "linkedin").get("linkedin_company_page")),
        "company_type": _first_non_empty(_obj(identity, "type").get("company_type")),
        "company_subtype": _first_non_empty(_obj(identity, "subtype").get("company_subtype")),
        "product_categories": _first_non_empty(_obj(identity, "product_categories").get("product_categories")),
        "company_description": _first_non_empty(_obj(identity, "product_categories").get("notes")),
        "annual_revenue": _first_non_empty(_obj(scale, "revenue").get("annualrevenue")),
        "revenue_confidence": _first_non_empty(_obj(scale, "revenue").get("confidence")),
        "employees": _first_non_empty(_obj(scale, "employees").get("numberofemployees")),
        "year_founded": _first_non_empty(_obj(scale, "year_founded").get("year_founded")),
        "city": _first_non_empty(hq.get("city")),
        "state": _first_non_empty(hq.get("state")),
        "country": _first_non_empty(hq.get("country")),
        "location_count": _first_non_empty(_obj(scale, "locations").get("location_count")),
        "order_volume_monthly": _first_non_empty(_obj(scale, "order_volume").get("order_volume_monthly")),
        "is_multi_brand": _bool_csv(_obj(scale, "multi_brand").get("is_multi_brand")),
        "parent_company": _first_non_empty(_obj(scale, "multi_brand").get("parent_company")),
        "current_erp": _first_non_empty(_obj(tech, "erp").get("current_erp")),
        "current_ecommerce": _first_non_empty(_obj(tech, "ecommerce").get("current_ecommerce")),
        "current_crm": _first_non_empty(_obj(tech, "crm").get("current_crm")),
        "current_accounting": _first_non_empty(_obj(tech, "accounting").get("current_accounting")),
        "has_integrated_ecommerce": _bool_csv(_obj(tech, "integration").get("has_integrated_ecommerce")),
        "has_promostandards": _bool_csv(_obj(tech, "promostandards").get("has_promostandards")),
        "has_edi": _bool_csv(_obj(tech, "edi").get("has_edi")),
        "tech_maturity_level": _first_non_empty(_obj(tech, "maturity_score").get("tech_maturity_score")),
        "digital_presence_level": _first_non_empty(_obj(tech, "digital_presence").get("digital_presence_level")),
        "total_open_roles": _first_non_empty(hiring.get("total_open_roles")),
        "hiring_departments": _join(roles),
        "growth_trajectory": _first_non_empty(_obj(signals, "growth").get("growth_trajectory")),
        "growth_evidence": _first_non_empty(_obj(signals, "growth").get("evidence")),
        "platforms_active": _join(social.get("platforms_found")),
        "record_valid": "TRUE",
        "exclusion_reason": "",
        "universe": _first_non_empty(_obj(inference, "universe").get("universe")),
        "icp_fit": _first_non_empty(icp.get("icp_tier")),
        "icp_fit_reason": _first_non_empty(icp.get("notes"), icp.get("universe_update")),
        "data_confidence_level": _first_non_empty(lead.get("confidence"), _obj(inference, "firmographic_score").get("confidence")),
        "trigger_strength": _trigger_strength(_to_int(signal_agg.get("buying_signal_score"), 0)),
        "high_priority_triggers": _first_non_empty(signal_agg.get("active_signals")),
        "primary_segment": _first_non_empty(mece.get("mece_segment")),
        "segment_assignment_reason": _first_non_empty(mece.get("notes")),
        "total_pains_detected": _first_non_empty(pain.get("total_pains_detected")),
        "dominant_pain_pattern": _first_non_empty(pain.get("primary_pain"), _join(pain.get("top_3_pains"))),
        "primary_pain": _first_non_empty(pain.get("primary_pain")),
        "primary_pain_evidence": _first_non_empty(pain.get("notes")),
        "displacement_target": _first_non_empty(_obj(tech, "erp").get("current_erp")),
        "displacement_strategy": _first_non_empty(displacement.get("displacement_strategy")),
        "lead_module": lead_module,
        "wedge_pain": _first_non_empty(pain.get("primary_pain")),
        "entry_product": _first_non_empty(entry.get("entry_product")),
        "entry_product_reason": _first_non_empty(entry.get("entry_product_reason")),
        "attach_phase1": "",
        "attach_next_bottleneck": _first_non_empty(displacement.get("entry_angle")),
        "attach_expand_to": _first_non_empty(entry.get("alternative_entry")),
        "route_assignment": _first_non_empty(routing.get("route_assignment")),
        "next_action": _first_non_empty(routing.get("next_action")),
        "lifecycle_stage": _lifecycle_stage(lead_label),
        "urgency": _urgency(lead_label),
        "contact_count": len(contacts),
    }


def _build_failed_company_row(source_row: dict, idx: int, error: str) -> dict:
    row = {field: "" for field in COMPANIES_FIELDS}
    row["record_id"] = _first_non_empty(source_row.get("record_id"), source_row.get("RECORD_ID"), idx)
    row["enrichment_timestamp"] = datetime.now(timezone.utc).isoformat()
    row["company"] = _first_non_empty(source_row.get("company_name"), source_row.get("COMPANY_NAME"))
    row["record_valid"] = "FALSE"
    row["exclusion_reason"] = str(error or "")[:2000]
    return row


def _build_contact_rows(source_row: dict, dossier: dict, idx: int) -> list[dict]:
    rows = []
    inference = dossier.get("inference", {})
    contacts = dossier.get("contacts", []) or []
    website = _first_non_empty(_obj(_obj(dossier.get("company", {}), "identity"), "website").get("website"))
    company_domain = _domain_from_website(website)
    record_id = _first_non_empty(source_row.get("record_id"), source_row.get("RECORD_ID"), idx)
    company_name = _first_non_empty(
        source_row.get("company_name"),
        source_row.get("COMPANY_NAME"),
        _obj(_obj(dossier.get("company", {}), "identity"), "legal_name").get("company"),
    )
    primary_pain = _first_non_empty(_obj(inference, "pain_matrix").get("primary_pain"))
    for contact in contacts:
        if not isinstance(contact, dict):
            continue
        full_name = _first_non_empty(contact.get("full_name"))
        persona_map = _extract_persona_map(dossier, full_name)
        email = _first_non_empty(contact.get("email"))
        phone = _first_non_empty(contact.get("phone"))
        ct3_raw = contact.get("ct3_raw", {}) if isinstance(contact.get("ct3_raw"), dict) else {}
        rows.append({
            "record_id": record_id,
            "company": company_name,
            "company_domain": company_domain,
            "universe": _first_non_empty(_obj(inference, "universe").get("universe")),
            "icp_fit": _first_non_empty(_obj(inference, "icp_tier").get("icp_tier")),
            "primary_segment": _first_non_empty(_obj(inference, "mece_segment").get("mece_segment")),
            "entry_product": _first_non_empty(_obj(inference, "entry_product").get("entry_product")),
            "dominant_pain": primary_pain,
            "firstname": _first_non_empty(contact.get("firstname")),
            "lastname": _first_non_empty(contact.get("lastname")),
            "email": email,
            "email_status": "verified" if email else "missing",
            "phone": phone,
            "phone_type": _first_non_empty(ct3_raw.get("phone_type")),
            "linkedin_contact": _first_non_empty(contact.get("linkedin_contact")),
            "jobtitle": _first_non_empty(contact.get("jobtitle")),
            "seniority_level": _first_non_empty(contact.get("seniority_level")),
            "decision_role": _first_non_empty(contact.get("decision_role")),
            "persona_type": _first_non_empty(_obj(inference, "persona_classification").get("persona_type")),
            "highlight_modules": _join(persona_map.get("highlight_modules")),
            "message_angle": _first_non_empty(persona_map.get("message_angle")),
            "messaging_avoid": _first_non_empty(persona_map.get("avoid")),
        })
    return rows


def _write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


async def _run_batch_legacy(csv_path: str, output_dir: str = "output",
                            max_concurrent: int = 3):
    """Legacy batch runner (kept for reference)."""
    Path(output_dir).mkdir(exist_ok=True)
    sem = asyncio.Semaphore(max_concurrent)
    
    async def _process(row: dict, idx: int):
        async with sem:
            name = row.get("company_name", row.get("COMPANY_NAME", ""))
            website = row.get("website", row.get("WEBSITE", ""))
            location = row.get("location", row.get("LOCATION", ""))
            log.info("[%d] Starting: %s", idx, name)
            try:
                dossier = await run_single(
                    name,
                    website,
                    location,
                    source="batch",
                    extra_metadata={"batch_row_index": idx},
                )
                out_file = Path(output_dir) / f"{idx:04d}_{name[:40]}.json"
                out_file.write_text(json.dumps(dossier, indent=2))
                log.info("[%d] Done: %s → %s", idx, name, out_file)
            except Exception as e:
                log.error("[%d] Failed: %s — %s", idx, name, e)

    with open(csv_path) as f:
        rows = list(csv.DictReader(f))

    await asyncio.gather(*[_process(row, i) for i, row in enumerate(rows)])
    log.info("Batch complete: %d companies processed.", len(rows))


async def run_batch(csv_path: str, output_dir: str = "output",
                    max_concurrent: int = 3, push_notion: bool = False):
    """Process a CSV file and export JSON, companies.csv and contacts.csv."""
    Path(output_dir).mkdir(exist_ok=True)
    sem = asyncio.Semaphore(max_concurrent)

    async def _process(row: dict, idx: int):
        async with sem:
            name = row.get("company_name", row.get("COMPANY_NAME", ""))
            website = row.get("website", row.get("WEBSITE", ""))
            location = row.get("location", row.get("LOCATION", ""))
            log.info("[%d] Starting: %s", idx, name)
            try:
                dossier = await run_single(
                    name,
                    website,
                    location,
                    source="batch",
                    extra_metadata={"batch_row_index": idx},
                )
                out_file = Path(output_dir) / f"{idx:04d}_{name[:40]}.json"
                out_file.write_text(json.dumps(dossier, indent=2), encoding="utf-8")
                log.info("[%d] Done: %s -> %s", idx, name, out_file)
                return {"idx": idx, "row": row, "dossier": dossier, "error": ""}
            except Exception as e:
                log.error("[%d] Failed: %s - %s", idx, name, e)
                return {"idx": idx, "row": row, "dossier": {}, "error": str(e)}

    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    results = await asyncio.gather(*[_process(row, i) for i, row in enumerate(rows)])
    results = sorted(results, key=lambda x: int(x.get("idx", 0)))

    companies_rows = []
    contacts_rows = []
    for item in results:
        idx = int(item.get("idx", 0))
        source_row = item.get("row", {})
        error = item.get("error", "")
        dossier = item.get("dossier", {})
        if error:
            companies_rows.append(_build_failed_company_row(source_row, idx, error))
            continue
        companies_rows.append(_build_company_row(source_row, dossier, idx))
        contacts_rows.extend(_build_contact_rows(source_row, dossier, idx))

    companies_csv = Path(output_dir) / "companies.csv"
    contacts_csv = Path(output_dir) / "contacts.csv"
    _write_csv(companies_csv, companies_rows, COMPANIES_FIELDS)
    _write_csv(contacts_csv, contacts_rows, CONTACTS_FIELDS)

    log.info("Batch complete: %d companies processed.", len(rows))
    log.info("Wrote companies CSV: %s", companies_csv)
    log.info("Wrote contacts CSV: %s", contacts_csv)

    if push_notion:
        try:
            from tools.notion import push_companies, push_contacts
            n_companies = push_companies(companies_rows)
            n_contacts = push_contacts(contacts_rows)
            log.info("Pushed to Notion: %d companies, %d contacts", n_companies, n_contacts)
        except Exception as e:
            log.error("Notion push failed: %s", e)


async def _run_cli() -> None:
    try:
        args = sys.argv[1:]
        notion_flag = "--notion" in args
        if notion_flag:
            args.remove("--notion")

        if len(args) >= 2 and args[0] == "--batch":
            await run_batch(args[1], push_notion=notion_flag)
        elif len(args) >= 1:
            dossier = await run_single(args[0], source="cli")
            print(json.dumps(dossier, indent=2))
        else:
            print("Usage:")
            print("  python main.py 'Company Name'")
            print("  python main.py --batch prospects.csv")
            print("  python main.py --batch prospects.csv --notion")
    finally:
        await close_llm_clients()


if __name__ == "__main__":
    asyncio.run(_run_cli())
