"""Streamlit UI for CSV batch enrichment."""
from __future__ import annotations

import asyncio
import csv
import io
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any

import streamlit as st

from main import (
    COMPANIES_FIELDS,
    CONTACTS_FIELDS,
    _build_company_row,
    _build_contact_rows,
    _build_failed_company_row,
    run_single,
)
from utils import close_llm_clients


def _run_async(coro):
    """Run async code from Streamlit's sync runtime."""
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(lambda: asyncio.run(coro)).result()


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _normalize_key(text: str) -> str:
    return "".join(ch for ch in text.lower().strip() if ch.isalnum())


def _guess_column(columns: list[str], aliases: list[str]) -> str:
    if not columns:
        return ""
    normalized_aliases = {_normalize_key(x) for x in aliases}
    for col in columns:
        if _normalize_key(col) in normalized_aliases:
            return col
    for col in columns:
        col_key = _normalize_key(col)
        if any(alias in col_key for alias in normalized_aliases):
            return col
    return columns[0]


def _read_uploaded_csv(uploaded_file) -> tuple[list[str], list[dict[str, str]]]:
    text = uploaded_file.getvalue().decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)
    return (reader.fieldnames or []), rows


def _obj(parent: dict, key: str) -> dict:
    value = parent.get(key, {})
    return value if isinstance(value, dict) else {}


def _first_non_empty(*values):
    for value in values:
        if value is None:
            continue
        if isinstance(value, str):
            normalized = value.strip()
            if not normalized:
                continue
            if normalized.lower() in {"null", "none", "n/a", "na"}:
                continue
            return normalized
        return value
    return None


def _pick_primary_contact(contacts: list[dict]) -> dict:
    if not contacts:
        return {}
    weight = {
        "Final Decision Maker": 4,
        "Key Influencer": 3,
        "End User Champion": 2,
        "Blocker": 1,
    }
    return sorted(
        contacts,
        key=lambda c: weight.get(_clean_text(c.get("decision_role")), 0),
        reverse=True,
    )[0]


def _build_row_summary(
    company_name: str,
    company_type: Any,
    employees: Any,
    qualification: Any,
    score: Any,
    contact_count: int,
) -> str:
    type_text = _clean_text(company_type) or "Unknown type"
    employee_text = _clean_text(employees) or "unknown employees"
    qual_text = _clean_text(qualification) or "unqualified"
    score_text = _clean_text(score) or "n/a"
    return (
        f"{company_name}: {type_text}, {employee_text} employees, "
        f"{qual_text} (score {score_text}), {contact_count} contacts."
    )


def _flatten_dossier_for_csv(
    value: Any,
    prefix: str,
    out: dict[str, Any],
    *,
    max_list_items: int = 5,
) -> None:
    """Flatten nested dossier data into CSV-friendly key/value pairs."""
    if isinstance(value, dict):
        for key, child in value.items():
            next_prefix = f"{prefix}_{key}" if prefix else str(key)
            _flatten_dossier_for_csv(
                child, next_prefix, out, max_list_items=max_list_items
            )
        return

    if isinstance(value, list):
        out[f"{prefix}__count"] = len(value)
        if not value:
            out[prefix] = "[]"
            return
        for idx, child in enumerate(value[:max_list_items], start=1):
            next_prefix = f"{prefix}_{idx}"
            _flatten_dossier_for_csv(
                child, next_prefix, out, max_list_items=max_list_items
            )
        if len(value) > max_list_items:
            out[f"{prefix}__truncated"] = True
        return

    out[prefix] = value


def _build_enriched_row(
    source_row: dict[str, str],
    dossier: dict,
    include_raw_json: bool,
    include_flattened_dossier: bool,
    max_list_items: int,
) -> dict[str, Any]:
    company = dossier.get("company", {})
    identity = _obj(company, "identity")
    scale = _obj(company, "scale")
    signals = _obj(company, "buying_signals")
    inference = dossier.get("inference", {})
    contacts = dossier.get("contacts", []) or []

    legal_name = _first_non_empty(
        _obj(identity, "legal_name").get("company"),
        _obj(identity, "legal_name").get("official_legal_name"),
        _obj(identity, "legal_name").get("legal_name"),
    )
    website = _first_non_empty(
        _obj(identity, "website").get("website"),
        _obj(identity, "website").get("url"),
    )
    linkedin = _first_non_empty(_obj(identity, "linkedin").get("linkedin_company_page"))
    company_type = _first_non_empty(_obj(identity, "type").get("company_type"))
    subtype = _first_non_empty(_obj(identity, "subtype").get("company_subtype"))
    revenue = _first_non_empty(
        _obj(scale, "revenue").get("annualrevenue"),
        _obj(scale, "revenue").get("revenue_display"),
    )
    employees = _first_non_empty(_obj(scale, "employees").get("numberofemployees"))
    hq_city = _first_non_empty(_obj(scale, "hq").get("city"))
    hq_state = _first_non_empty(_obj(scale, "hq").get("state"))
    growth = _first_non_empty(_obj(signals, "growth").get("growth_trajectory"))

    lead_qualification = _obj(inference, "lead_qualification")
    routing = _obj(inference, "routing")
    qualification = _first_non_empty(lead_qualification.get("lead_qualification"))
    composite_score = _first_non_empty(lead_qualification.get("composite_score"))
    route_assignment = _first_non_empty(routing.get("route_assignment"))
    priority_rank = _first_non_empty(routing.get("priority_rank"))

    top_contact = _pick_primary_contact(contacts)
    top_contact_name = _first_non_empty(top_contact.get("full_name"))
    top_contact_title = _first_non_empty(top_contact.get("jobtitle"))
    top_contact_email = _first_non_empty(top_contact.get("email"))

    company_name_for_summary = _clean_text(source_row.get("company_name")) or _clean_text(
        source_row.get("COMPANY_NAME")
    ) or _clean_text(legal_name) or "Unknown Company"

    output = dict(source_row)
    output.update(
        {
            "enrichment_status": "success",
            "enrichment_error": "",
            "enriched_legal_name": legal_name,
            "enriched_website": website,
            "enriched_linkedin": linkedin,
            "enriched_company_type": company_type,
            "enriched_company_subtype": subtype,
            "enriched_revenue": revenue,
            "enriched_employees": employees,
            "enriched_hq_city": hq_city,
            "enriched_hq_state": hq_state,
            "enriched_growth_trajectory": growth,
            "enriched_lead_qualification": qualification,
            "enriched_composite_score": composite_score,
            "enriched_route_assignment": route_assignment,
            "enriched_priority_rank": priority_rank,
            "enriched_contacts_count": len(contacts),
            "enriched_top_contact_name": top_contact_name,
            "enriched_top_contact_title": top_contact_title,
            "enriched_top_contact_email": top_contact_email,
            "enrichment_timestamp_utc": datetime.now(timezone.utc).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),
            "enrichment_summary": _build_row_summary(
                company_name_for_summary,
                company_type,
                employees,
                qualification,
                composite_score,
                len(contacts),
            ),
        }
    )
    if include_flattened_dossier:
        flattened: dict[str, Any] = {}
        _flatten_dossier_for_csv(
            dossier, "dossier", flattened, max_list_items=max_list_items
        )
        output.update(flattened)
    if include_raw_json:
        output["company_dossier_json"] = json.dumps(dossier, ensure_ascii=True)
    return output


def _rows_to_csv(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return ""
    field_order: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row.keys():
            if key not in seen:
                seen.add(key)
                field_order.append(key)
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=field_order)
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def _rows_to_csv_with_fields(
    rows: list[dict[str, Any]], fieldnames: list[str]
) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({key: row.get(key, "") for key in fieldnames})
    return buf.getvalue()


def _as_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


st.set_page_config(page_title="Promo Pipeline Enrichment", layout="wide")
st.title("Promo Pipeline CSV Enrichment")
st.caption("Upload a CSV, enrich each company, download enriched CSV, and review a brief summary.")
_ls_on = os.getenv("LANGSMITH_TRACING", "").lower() in {"1", "true", "yes"}
_ls_project = os.getenv("LANGSMITH_PROJECT", "promo-pipeline")
if _ls_on:
    st.info(f"LangSmith tracing: enabled (project: {_ls_project})")
else:
    st.caption("LangSmith tracing: disabled (set LANGSMITH_API_KEY to enable).")

uploaded_file = st.file_uploader("Input CSV", type=["csv"])

if uploaded_file is not None:
    columns, rows = _read_uploaded_csv(uploaded_file)
    if not columns:
        st.error("No header row detected in the CSV.")
        st.stop()
    if not rows:
        st.error("CSV has headers but no data rows.")
        st.stop()

    guessed_company = _guess_column(
        columns, ["company_name", "company", "name", "organization", "account_name"]
    )
    guessed_website = _guess_column(columns, ["website", "domain", "url"])
    guessed_location = _guess_column(columns, ["location", "city", "state", "country"])

    config_col_1, config_col_2, config_col_3 = st.columns(3)
    with config_col_1:
        company_col = st.selectbox(
            "Company column",
            options=columns,
            index=columns.index(guessed_company) if guessed_company in columns else 0,
        )
    with config_col_2:
        website_options = ["(none)"] + columns
        website_col = st.selectbox(
            "Website column (optional)",
            options=website_options,
            index=website_options.index(guessed_website) if guessed_website in website_options else 0,
        )
    with config_col_3:
        location_options = ["(none)"] + columns
        location_col = st.selectbox(
            "Location column (optional)",
            options=location_options,
            index=location_options.index(guessed_location) if guessed_location in location_options else 0,
        )

    max_rows = st.number_input(
        "Rows to process",
        min_value=1,
        max_value=len(rows),
        value=min(len(rows), 25),
        step=1,
    )
    include_flattened_dossier = st.checkbox(
        "Expand dossier into many CSV columns",
        value=True,
    )
    max_list_items = st.number_input(
        "Max list items expanded per section",
        min_value=1,
        max_value=20,
        value=5,
        step=1,
        help="Controls how many contacts/list items are expanded into individual columns.",
    )
    include_raw_json = st.checkbox(
        "Include full dossier JSON column",
        value=True,
    )

    if st.button("Run enrichment", type="primary"):
        progress = st.progress(0.0)
        status = st.empty()

        start = time.time()
        output_rows: list[dict[str, Any]] = []
        companies_rows: list[dict[str, Any]] = []
        contacts_rows: list[dict[str, Any]] = []
        scores: list[float] = []
        success_count = 0
        fail_count = 0
        contacts_total = 0

        selected_rows = rows[: int(max_rows)]
        total = len(selected_rows)

        for idx, row in enumerate(selected_rows, start=1):
            company_name = _clean_text(row.get(company_col))
            website = "" if website_col == "(none)" else _clean_text(row.get(website_col))
            location = "" if location_col == "(none)" else _clean_text(row.get(location_col))

            if not company_name:
                fail_count += 1
                failed_row = dict(row)
                failed_row["enrichment_status"] = "failed"
                failed_row["enrichment_error"] = f"Missing company name in column '{company_col}'"
                failed_row["enrichment_summary"] = "Row skipped due to missing company name."
                output_rows.append(failed_row)
                companies_rows.append(
                    _build_failed_company_row(
                        row, idx, failed_row["enrichment_error"]
                    )
                )
            else:
                try:
                    dossier = _run_async(
                        run_single(
                            company_name,
                            website,
                            location,
                            source="streamlit",
                            extra_metadata={"streamlit_row_index": idx},
                        )
                    )
                    enriched_row = _build_enriched_row(
                        row,
                        dossier,
                        include_raw_json=include_raw_json,
                        include_flattened_dossier=include_flattened_dossier,
                        max_list_items=int(max_list_items),
                    )
                    output_rows.append(enriched_row)
                    companies_rows.append(_build_company_row(row, dossier, idx))
                    contact_records = _build_contact_rows(row, dossier, idx)
                    contacts_rows.extend(contact_records)
                    success_count += 1
                    contacts_total += len(contact_records)
                    score = _as_float(enriched_row.get("enriched_composite_score"))
                    if score is not None:
                        scores.append(score)
                except Exception as exc:
                    fail_count += 1
                    failed_row = dict(row)
                    failed_row["enrichment_status"] = "failed"
                    failed_row["enrichment_error"] = str(exc)
                    failed_row["enrichment_summary"] = (
                        f"{company_name}: enrichment failed. Check enrichment_error."
                    )
                    output_rows.append(failed_row)
                    companies_rows.append(_build_failed_company_row(row, idx, str(exc)))

            progress.progress(idx / total)
            status.text(f"Processed {idx}/{total} rows")

        try:
            _run_async(close_llm_clients())
        except Exception:
            pass

        elapsed = round(time.time() - start, 1)
        average_score = round(sum(scores) / len(scores), 2) if scores else None
        average_contacts = round(contacts_total / success_count, 2) if success_count else 0.0

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        companies_csv = _rows_to_csv_with_fields(companies_rows, COMPANIES_FIELDS)
        contacts_csv = _rows_to_csv_with_fields(contacts_rows, CONTACTS_FIELDS)
        download_companies_name = f"companies_{timestamp}.csv"
        download_contacts_name = f"contacts_{timestamp}.csv"

        st.session_state["enrichment_output_rows"] = output_rows
        st.session_state["enrichment_companies_rows"] = companies_rows
        st.session_state["enrichment_contacts_rows"] = contacts_rows
        st.session_state["enrichment_companies_csv"] = companies_csv
        st.session_state["enrichment_contacts_csv"] = contacts_csv
        st.session_state["enrichment_companies_file_name"] = download_companies_name
        st.session_state["enrichment_contacts_file_name"] = download_contacts_name
        st.session_state["enrichment_summary"] = {
            "total": total,
            "success": success_count,
            "failed": fail_count,
            "duration_seconds": elapsed,
            "avg_contacts": average_contacts,
            "avg_score": average_score,
        }

if "enrichment_summary" in st.session_state:
    summary = st.session_state["enrichment_summary"]
    st.subheader("Enrichment Summary")
    metric_1, metric_2, metric_3, metric_4 = st.columns(4)
    metric_1.metric("Rows processed", summary["total"])
    metric_2.metric("Successful", summary["success"])
    metric_3.metric("Failed", summary["failed"])
    metric_4.metric("Duration (s)", summary["duration_seconds"])

    extra_1, extra_2 = st.columns(2)
    extra_1.metric("Avg contacts / success row", summary["avg_contacts"])
    extra_2.metric(
        "Avg composite score",
        summary["avg_score"] if summary["avg_score"] is not None else "n/a",
    )

    dl_col_1, dl_col_2 = st.columns(2)
    with dl_col_1:
        st.download_button(
            "Download companies CSV",
            data=st.session_state["enrichment_companies_csv"],
            file_name=st.session_state["enrichment_companies_file_name"],
            mime="text/csv",
        )
    with dl_col_2:
        st.download_button(
            "Download contacts CSV",
            data=st.session_state["enrichment_contacts_csv"],
            file_name=st.session_state["enrichment_contacts_file_name"],
            mime="text/csv",
        )

    st.subheader("Companies Preview")
    st.dataframe(
        st.session_state.get("enrichment_companies_rows", [])[:25],
        use_container_width=True,
    )
    st.subheader("Contacts Preview")
    st.dataframe(
        st.session_state.get("enrichment_contacts_rows", [])[:25],
        use_container_width=True,
    )
