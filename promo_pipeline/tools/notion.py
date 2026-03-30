"""Notion API client for pushing enrichment results to Notion databases."""

from __future__ import annotations

import json
import logging
from typing import Any

import requests

from config import NOTION_API_KEY, NOTION_COMPANIES_DB_ID, NOTION_CONTACTS_DB_ID

log = logging.getLogger("notion")

NOTION_API_BASE = "https://api.notion.com/v1"
NOTION_VERSION = "2022-06-28"


def _headers() -> dict[str, str]:
    if not NOTION_API_KEY:
        raise RuntimeError(
            "NOTION_API_KEY is not set. "
            "Create an internal integration at https://www.notion.so/my-integrations "
            "and set the token in your .env file."
        )
    return {
        "Authorization": f"Bearer {NOTION_API_KEY}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }


# ── Property builders ────────────────────────────────────────────────

def _title(text: str) -> dict:
    return {"title": [{"text": {"content": str(text or "")[:2000]}}]}


def _rich_text(text: str) -> dict:
    return {"rich_text": [{"text": {"content": str(text or "")[:2000]}}]}


def _number(value) -> dict:
    if value is None or value == "":
        return {"number": None}
    try:
        return {"number": float(str(value).replace(",", "").strip())}
    except (ValueError, TypeError):
        return {"number": None}


def _select(value: str) -> dict:
    text = str(value or "").strip()
    if not text:
        return {"select": None}
    return {"select": {"name": text[:100]}}


def _url(value: str) -> dict:
    text = str(value or "").strip()
    if not text:
        return {"url": None}
    return {"url": text}


def _checkbox(value) -> dict:
    if isinstance(value, bool):
        return {"checkbox": value}
    text = str(value or "").strip().upper()
    return {"checkbox": text in {"TRUE", "YES", "1"}}


def _email(value: str) -> dict:
    text = str(value or "").strip()
    if not text:
        return {"email": None}
    return {"email": text}


def _phone(value: str) -> dict:
    text = str(value or "").strip()
    if not text:
        return {"phone_number": None}
    return {"phone_number": text}


# ── Schema definitions for auto-creating databases ───────────────────

COMPANIES_SCHEMA: dict[str, dict] = {
    "Company": {"title": {}},
    "Record ID": {"rich_text": {}},
    "Website": {"url": {}},
    "LinkedIn": {"url": {}},
    "Company Type": {"select": {"options": [{"name": "Supplier"}, {"name": "Distributor"}, {"name": "Decorator"}, {"name": "Other"}]}},
    "Company Subtype": {"rich_text": {}},
    "Annual Revenue": {"rich_text": {}},
    "Employees": {"number": {"format": "number"}},
    "Year Founded": {"number": {"format": "number"}},
    "City": {"rich_text": {}},
    "State": {"rich_text": {}},
    "Country": {"rich_text": {}},
    "Current ERP": {"rich_text": {}},
    "Current Ecommerce": {"rich_text": {}},
    "Current CRM": {"rich_text": {}},
    "Tech Maturity": {"number": {"format": "number"}},
    "Universe": {"select": {"options": [{"name": "SOM"}, {"name": "SAM"}, {"name": "TAM"}]}},
    "ICP Fit": {"select": {"options": [{"name": "Tier 1"}, {"name": "Tier 2"}, {"name": "Tier 3"}, {"name": "Out of Scope"}]}},
    "Primary Segment": {"select": {"options": [{"name": "SMB"}, {"name": "Mid-Market"}, {"name": "Enterprise"}]}},
    "Primary Pain": {"rich_text": {}},
    "Entry Product": {"rich_text": {}},
    "Displacement Strategy": {"rich_text": {}},
    "Lifecycle Stage": {"select": {"options": [{"name": "Sales Ready"}, {"name": "High Priority"}, {"name": "Marketing Qualified"}, {"name": "Suspect"}]}},
    "Urgency": {"select": {"options": [{"name": "High"}, {"name": "Medium"}, {"name": "Standard"}, {"name": "Low"}]}},
    "Route Assignment": {"rich_text": {}},
    "Next Action": {"rich_text": {}},
    "Contact Count": {"number": {"format": "number"}},
    "Trigger Strength": {"select": {"options": [{"name": "Strong"}, {"name": "Medium"}, {"name": "Weak"}]}},
}

CONTACTS_SCHEMA: dict[str, dict] = {
    "Name": {"title": {}},
    "Record ID": {"rich_text": {}},
    "Company": {"rich_text": {}},
    "Email": {"email": {}},
    "Phone": {"phone_number": {}},
    "LinkedIn": {"url": {}},
    "Job Title": {"rich_text": {}},
    "Seniority": {"select": {"options": [{"name": "C-Suite"}, {"name": "VP"}, {"name": "Director"}, {"name": "Manager"}, {"name": "Other"}]}},
    "Decision Role": {"rich_text": {}},
    "Persona Type": {"rich_text": {}},
    "Universe": {"select": {"options": [{"name": "SOM"}, {"name": "SAM"}, {"name": "TAM"}]}},
    "ICP Fit": {"rich_text": {}},
    "Entry Product": {"rich_text": {}},
    "Dominant Pain": {"rich_text": {}},
    "Message Angle": {"rich_text": {}},
    "Highlight Modules": {"rich_text": {}},
}

EVAL_REPORT_SCHEMA: dict[str, dict] = {
    "Company": {"title": {}},
    "Status": {"select": {"options": [{"name": "evaluated"}, {"name": "skipped"}, {"name": "error"}]}},
    "Checks Run": {"number": {"format": "number"}},
    "Passed": {"number": {"format": "number"}},
    "Failed": {"number": {"format": "number"}},
    "Pass Rate": {"number": {"format": "percent"}},
    "Failed Checks": {"rich_text": {}},
}


# ── Core API helpers ─────────────────────────────────────────────────

def create_database(parent_page_id: str, title: str,
                    schema: dict[str, dict]) -> str:
    """Create a Notion database under a page. Returns the new database ID."""
    payload = {
        "parent": {"type": "page_id", "page_id": parent_page_id},
        "title": [{"type": "text", "text": {"content": title}}],
        "properties": schema,
    }
    resp = requests.post(
        f"{NOTION_API_BASE}/databases",
        headers=_headers(),
        json=payload,
        timeout=30,
    )
    resp.raise_for_status()
    db_id = resp.json()["id"]
    log.info("Created Notion database '%s': %s", title, db_id)
    return db_id


def add_row(database_id: str, properties: dict[str, Any]) -> str:
    """Insert a single row into a Notion database. Returns the page ID."""
    payload = {
        "parent": {"database_id": database_id},
        "properties": properties,
    }
    resp = requests.post(
        f"{NOTION_API_BASE}/pages",
        headers=_headers(),
        json=payload,
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["id"]


# ── Row builders ─────────────────────────────────────────────────────

def company_row_to_notion(row: dict) -> dict[str, Any]:
    """Convert a companies CSV row dict to Notion properties."""
    return {
        "Company": _title(row.get("company", "")),
        "Record ID": _rich_text(row.get("record_id", "")),
        "Website": _url(row.get("website", "")),
        "LinkedIn": _url(row.get("linkedin_company_page", "")),
        "Company Type": _select(row.get("company_type", "")),
        "Company Subtype": _rich_text(row.get("company_subtype", "")),
        "Annual Revenue": _rich_text(row.get("annual_revenue", "")),
        "Employees": _number(row.get("employees", "")),
        "Year Founded": _number(row.get("year_founded", "")),
        "City": _rich_text(row.get("city", "")),
        "State": _rich_text(row.get("state", "")),
        "Country": _rich_text(row.get("country", "")),
        "Current ERP": _rich_text(row.get("current_erp", "")),
        "Current Ecommerce": _rich_text(row.get("current_ecommerce", "")),
        "Current CRM": _rich_text(row.get("current_crm", "")),
        "Tech Maturity": _number(row.get("tech_maturity_level", "")),
        "Universe": _select(row.get("universe", "")),
        "ICP Fit": _select(row.get("icp_fit", "")),
        "Primary Segment": _select(row.get("primary_segment", "")),
        "Primary Pain": _rich_text(row.get("primary_pain", "")),
        "Entry Product": _rich_text(row.get("entry_product", "")),
        "Displacement Strategy": _rich_text(row.get("displacement_strategy", "")),
        "Lifecycle Stage": _select(row.get("lifecycle_stage", "")),
        "Urgency": _select(row.get("urgency", "")),
        "Route Assignment": _rich_text(row.get("route_assignment", "")),
        "Next Action": _rich_text(row.get("next_action", "")),
        "Contact Count": _number(row.get("contact_count", "")),
        "Trigger Strength": _select(row.get("trigger_strength", "")),
    }


def contact_row_to_notion(row: dict) -> dict[str, Any]:
    """Convert a contacts CSV row dict to Notion properties."""
    firstname = str(row.get("firstname", "")).strip()
    lastname = str(row.get("lastname", "")).strip()
    full_name = f"{firstname} {lastname}".strip() or "Unknown"
    return {
        "Name": _title(full_name),
        "Record ID": _rich_text(row.get("record_id", "")),
        "Company": _rich_text(row.get("company", "")),
        "Email": _email(row.get("email", "")),
        "Phone": _phone(row.get("phone", "")),
        "LinkedIn": _url(row.get("linkedin_contact", "")),
        "Job Title": _rich_text(row.get("jobtitle", "")),
        "Seniority": _select(row.get("seniority_level", "")),
        "Decision Role": _rich_text(row.get("decision_role", "")),
        "Persona Type": _rich_text(row.get("persona_type", "")),
        "Universe": _select(row.get("universe", "")),
        "ICP Fit": _rich_text(row.get("icp_fit", "")),
        "Entry Product": _rich_text(row.get("entry_product", "")),
        "Dominant Pain": _rich_text(row.get("dominant_pain", "")),
        "Message Angle": _rich_text(row.get("message_angle", "")),
        "Highlight Modules": _rich_text(row.get("highlight_modules", "")),
    }


def eval_result_to_notion(result: dict) -> dict[str, Any]:
    """Convert a single eval result entry to Notion properties."""
    checks = result.get("checks", [])
    total = len(checks)
    passed = sum(1 for c in checks if c.get("passed"))
    failed = total - passed
    pass_rate = passed / total if total > 0 else 0

    failed_details = "; ".join(
        c.get("id", "unknown") for c in checks if not c.get("passed")
    )

    return {
        "Company": _title(result.get("company", "unknown")),
        "Status": _select(result.get("status", "")),
        "Checks Run": _number(total),
        "Passed": _number(passed),
        "Failed": _number(failed),
        "Pass Rate": _number(pass_rate),
        "Failed Checks": _rich_text(failed_details),
    }


# ── High-level push functions ────────────────────────────────────────

def push_companies(rows: list[dict], database_id: str | None = None) -> int:
    """Push company rows to Notion. Returns count of rows written."""
    db_id = database_id or NOTION_COMPANIES_DB_ID
    if not db_id:
        raise RuntimeError(
            "NOTION_COMPANIES_DB_ID not set. Either pass database_id or set the env var."
        )
    count = 0
    for row in rows:
        try:
            props = company_row_to_notion(row)
            add_row(db_id, props)
            count += 1
            log.info("Pushed company: %s", row.get("company", "?"))
        except Exception as e:
            log.error("Failed to push company '%s': %s", row.get("company", "?"), e)
    return count


def push_contacts(rows: list[dict], database_id: str | None = None) -> int:
    """Push contact rows to Notion. Returns count of rows written."""
    db_id = database_id or NOTION_CONTACTS_DB_ID
    if not db_id:
        raise RuntimeError(
            "NOTION_CONTACTS_DB_ID not set. Either pass database_id or set the env var."
        )
    count = 0
    for row in rows:
        try:
            props = contact_row_to_notion(row)
            add_row(db_id, props)
            count += 1
            name = f"{row.get('firstname', '')} {row.get('lastname', '')}".strip()
            log.info("Pushed contact: %s", name or "?")
        except Exception as e:
            log.error("Failed to push contact: %s", e)
    return count


def push_eval_report(report_path: str, database_id: str | None = None) -> int:
    """Push eval report results to Notion. Returns count of rows written."""
    db_id = database_id
    if not db_id:
        raise RuntimeError(
            "No database ID provided for eval report. "
            "Pass --notion-eval-db or set NOTION_EVAL_DB_ID."
        )
    with open(report_path, encoding="utf-8") as f:
        report = json.load(f)

    count = 0
    for result in report.get("results", []):
        try:
            props = eval_result_to_notion(result)
            add_row(db_id, props)
            count += 1
            log.info("Pushed eval result: %s", result.get("company", "?"))
        except Exception as e:
            log.error("Failed to push eval result: %s", e)

    # Add summary row
    summary = report.get("summary", {})
    try:
        summary_props = {
            "Company": _title("== SUMMARY =="),
            "Status": _select("evaluated"),
            "Checks Run": _number(summary.get("total_checks", 0)),
            "Passed": _number(summary.get("passed_checks", 0)),
            "Failed": _number(summary.get("failed_checks", 0)),
            "Pass Rate": _number(summary.get("pass_rate", 0)),
            "Failed Checks": _rich_text(
                json.dumps(summary.get("failed_by_severity", {}))
            ),
        }
        add_row(db_id, summary_props)
        count += 1
    except Exception as e:
        log.error("Failed to push eval summary: %s", e)

    return count
