"""Typed state that flows through the entire graph."""
from __future__ import annotations
from typing import TypedDict, Optional, Any


class ContactRecord(TypedDict, total=False):
    """One record per Manager+ contact (CT1-CT7)."""
    firstname: Optional[str]
    lastname: Optional[str]
    full_name: Optional[str]
    email: Optional[str]
    phone: Optional[str]
    linkedin_contact: Optional[str]
    jobtitle: Optional[str]
    seniority_level: Optional[str]
    decision_role: Optional[str]
    ct1_raw: dict
    ct2_raw: dict
    ct3_raw: dict
    ct4_raw: dict
    ct5_raw: dict
    ct6_raw: dict
    ct7_raw: dict


class PipelineState(TypedDict, total=False):
    # ── Input ───────────────────────────────────────
    input_company_name: str
    input_known_website: Optional[str]
    input_known_location: Optional[str]

    # ── Phase 1: Firmographic Identity (A1–A7) ─────
    a1_company_legal_name: dict
    a2_website_url: dict
    a3_linkedin_url: dict
    a4_company_type: dict
    a5_company_subtype: dict
    a6_product_categories: dict
    a7_top_clients: dict

    # ── Phase 2a: Firmographic Scale (B1–B7) ───────
    b1_annual_revenue: dict
    b2_employee_count: dict
    b3_year_founded: dict
    b4_location_count: dict
    b5_hq_location: dict
    b6_order_volume: dict
    b7_multi_brand: dict

    # ── Phase 2b: Industry Membership (C1–C5) ──────
    c1_asi_number: dict
    c2_ppai_number: dict
    c3_sage_number: dict
    c4_asi_top_40: dict
    c5_ppai_100: dict

    # ── Phase 3: Technology Stack (D1–D13) ──────────
    d1_erp: dict
    d2_ecommerce: dict
    d3_crm: dict
    d4_accounting: dict
    d5_integration: dict
    d6_tech_age: dict
    d7_spreadsheet: dict
    d8_website_score: dict
    d9_promostandards: dict
    d10_edi: dict
    d11_digital_presence: dict
    d12_automation: dict
    d13_tech_maturity: dict

    # ── Phase 4: Buying Signals (E1–E10) ────────────
    e1_hiring: dict
    e2_funding: dict
    e3_contract_expiry: dict
    e4_leadership: dict
    e5_growth: dict
    e6_trade_shows: dict
    e7_pain_points: dict
    e8_competitors: dict
    e9_seasonal: dict
    e10_social: dict

    # ── Phase 5: Contacts ───────────────────────────
    contacts: list[ContactRecord]

    # ── Phases 6–11: Inference (INF-01→INF-16) ─────
    inf01_type_validation: dict
    inf02_persona_classification: dict
    inf03_universe: dict
    inf04_icp_tier: dict
    inf05_mece_segment: dict
    inf06_signal_aggregation: dict
    inf07_pain_matrix: dict
    inf08_displacement: dict
    inf09_product_mapping: dict
    inf10_entry_product: dict
    inf11_persona_targeting: dict
    inf12_firmographic_score: dict
    inf13_persona_score: dict
    inf14_engagement_score: dict
    inf15_lead_qualification: dict
    inf16_routing: dict

    # ── Final output ────────────────────────────────
    company_dossier: dict
    errors: list[dict]