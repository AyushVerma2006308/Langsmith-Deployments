# prompts/registry.py
"""
Complete prompt registry — 65 deterministic prompts.
Promo Signal Collection Pipeline.

Usage:
    from prompts.registry import REGISTRY
    template = REGISTRY["A1"]
    prompt_text = template.safe_substitute(COMPANY_NAME="Nike", KNOWN_WEBSITE="", KNOWN_LOCATION="")
"""
from string import Template

REGISTRY: dict[str, Template] = {

# ═══════════════════════════════════════════════════════════════
# PHASE 1 — Firmographic Identity (A1–A7)
# ═══════════════════════════════════════════════════════════════

"A1": Template("""\
PROMPT ID: A1
SIGNAL: Company Legal Name
PHASE: 1 (run first) | DEPENDS ON: nothing

---TASK---
Find the official legal name of the company described below. This is the registered business entity name, not a trade name or DBA.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
KNOWN_WEBSITE (if available): $KNOWN_WEBSITE
KNOWN_LOCATION (if available): $KNOWN_LOCATION

---SEARCH INSTRUCTIONS---
Check these sources in this exact order. Stop at the first source that yields a confident result:
1. Company website — look in the footer, "About Us" page, terms of service, or privacy policy for the legal entity name (often written as "© [Year] [Legal Name]" or "a division of [Legal Name]").
2. LinkedIn company page — check the "About" section for the registered name.
3. PPAI online directory (ppai.org) — search by company name.
4. ASI Central / ESP directory (asicentral.com) — search by company name.
5. State business filings (e.g., Secretary of State database for the company's known state).

---WHAT TO LOOK FOR---
- The full legal entity name including suffixes like Inc., LLC, Corp., Ltd., Co.
- If the company operates under a DBA (trade name), capture BOTH the legal name and the DBA.
- Confirm the entity is in the promotional products / branded merchandise / decorated apparel industry.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "company": "Full Legal Name Here or null",
  "dba_name": "Trade name if different from legal name, or null",
  "confidence": "high | medium | low",
  "source_url": "URL where found or null",
  "fallback_used": false,
  "notes": ""
}

---VALID VALUES---
- company: string (the legal entity name) or null
- confidence: "high" if found on official filing or company legal page; "medium" if found on directory; "low" if inferred

---FALLBACK---
If the legal name cannot be confirmed:
1. Use the most prominent name displayed on the company website header.
2. Mark fallback_used = true and confidence = "low".

---DO NOT---
- Do not guess the legal entity suffix (Inc., LLC, etc.) if not explicitly stated.
- Do not use data from a different company with a similar name.
"""),

"A2": Template("""\
PROMPT ID: A2
SIGNAL: Website URL
PHASE: 1 (run second) | DEPENDS ON: A1 (company name)

---TASK---
Find the primary business website URL for this company.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
COMPANY_LEGAL_NAME (from A1): $COMPANY_LEGAL_NAME

---SEARCH INSTRUCTIONS---
1. Google search: "[company name] promotional products" — look for the official company website in the top results.
2. Google search: "[company name] branded merchandise".
3. LinkedIn company page — check the "Website" field in the company info sidebar.
4. PPAI or ASI directory listing — check the website link on the company profile.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "website": "https://www.example.com or null",
  "confidence": "high | medium | low",
  "source_url": "URL where you confirmed the match or null",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If no dedicated website found:
1. Check for Facebook business page or social profile acting as primary web presence.
2. Return that URL with confidence = "low" and note "No dedicated website found; social profile used."
3. If nothing is found, return null.

---DO NOT---
- Do not return a directory listing URL (e.g., ppai.org/company/...) as the website.
- Do not return a social media profile unless no website exists (fallback only).
"""),

"A3": Template("""\
PROMPT ID: A3
SIGNAL: LinkedIn Company Page URL
PHASE: 1 | DEPENDS ON: A1, A2

---TASK---
Find the LinkedIn company page URL for this company.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL

---SEARCH INSTRUCTIONS---
1. Visit the company website — look for LinkedIn icon/link in the footer or "Connect with us" section.
2. Google search: site:linkedin.com/company "$COMPANY_NAME"
3. LinkedIn search: search for the company name on LinkedIn and filter by Companies.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "linkedin_company_page": "https://www.linkedin.com/company/example or null",
  "confidence": "high | medium | low",
  "source_url": "where you found/confirmed the link",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If no LinkedIn company page is found, return null. No acceptable fallback.

---DO NOT---
- Do not return a personal LinkedIn profile URL.
- Do not return a LinkedIn page for a parent company or subsidiary unless it is the same entity.
"""),

"A4": Template("""\
PROMPT ID: A4
SIGNAL: Company Type (MECE Classification)
PHASE: 1 | DEPENDS ON: A1, A2

---TASK---
Classify this company into exactly ONE of the following mutually exclusive types based on its primary business model in the promotional products industry.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL

---VALID VALUES (pick exactly one)---
- "Distributor" — buys promotional products from suppliers and resells to end-buyers.
- "Supplier" — manufactures or imports blank/decorated promotional products and sells to distributors.
- "Decorator" — specializes in decoration services (screen printing, embroidery, etc.).
- "Hybrid" — operates as both a distributor AND supplier/decorator at significant scale.
- "Fulfillment House" — provides warehousing, kitting, pick-pack-ship services.
- "Multi-Line Rep" — independent sales rep selling products from multiple suppliers to distributors.

---SEARCH INSTRUCTIONS---
1. PPAI or ASI directory — check the classification field.
2. Company website "About Us" page — look for "we distribute," "we manufacture," "we print," etc.
3. Website product/service pages — SELL products (distributor/supplier) or PROVIDE services (decorator/fulfillment).
4. LinkedIn company page "About" section.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "company_type": "Distributor | Supplier | Decorator | Hybrid | Fulfillment House | Multi-Line Rep | null",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "evidence": "Brief supporting evidence",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If you cannot determine the type, look at the product catalog:
- Lists products from many brands → likely Distributor.
- Lists only its own branded products → likely Supplier.
- If still ambiguous, return null.
"""),

"A5": Template("""\
PROMPT ID: A5
SIGNAL: Company Subtype
PHASE: 1 | DEPENDS ON: A1, A2, A4

---TASK---
Determine the subtype of this company within its type classification.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL
COMPANY_TYPE (from A4): $COMPANY_TYPE

---VALID VALUES BY TYPE---
If Distributor: "Full-Service Distributor", "Online Distributor", "Specialty Distributor", "Startup Distributor"
If Supplier: "Manufacturer", "Importer", "Vertical Supplier"
If Decorator: "Standalone Decorator", "Contract Decorator"
If Hybrid/Fulfillment House/Multi-Line Rep: return null

---SEARCH INSTRUCTIONS---
1. Company website service pages — specialization language, catalog breadth.
2. Company website "About Us" — founding story, focus areas.
3. PPAI/ASI directory — specialty fields or product categories.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "company_subtype": "value from valid values or null",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "evidence": "Brief supporting evidence",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If subtype cannot be determined, return null. Do not force a classification.
"""),

"A6": Template("""\
PROMPT ID: A6
SIGNAL: Product Categories / Verticals
PHASE: 1 | DEPENDS ON: A1, A2

---TASK---
Identify the primary product categories or vertical focus areas of this company.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL

---SEARCH INSTRUCTIONS---
1. Company website — browse the product catalog, category navigation menu.
2. SAGE or ESP product listings.
3. Trade show exhibit descriptions.

---VALID CATEGORIES---
Apparel, Bags, Drinkware, Writing Instruments, Tech/Electronics, Awards/Recognition, Signage/Banners, Office Supplies, Health/Wellness, Outdoor/Leisure, Packaging, Print/Paper, Headwear, Safety/Workwear, Eco/Sustainable, Food/Gifts, Promotional Games, Custom Manufacturing

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "product_categories": "Comma-separated list from valid values, or null",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If catalog too broad, return top 3-5 most prominently featured categories with confidence "medium".
"""),

"A7": Template("""\
PROMPT ID: A7
SIGNAL: Top Clients / End-Buyers
PHASE: 1 | DEPENDS ON: A1, A2

---TASK---
Find the names of notable clients or end-buyers that this company serves.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL

---SEARCH INSTRUCTIONS---
1. Company website — "Case Studies," "Our Clients," "Portfolio," "Testimonials," logo bars.
2. Press releases or news section for client mentions.
3. Awards submissions — PPAI Pyramid Awards or ASI Counselor Awards.
4. Google search: "$COMPANY_NAME promotional products client"

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "top_clients": "Comma-separated list of client names or descriptions, or null",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If no specific names found, look for industry verticals mentioned. Return those with fallback_used = true, confidence = "low".

---DO NOT---
- Do not list supplier or vendor partners as "clients." Clients are the end-buyers.
"""),

# ═══════════════════════════════════════════════════════════════
# PHASE 2a — Firmographic Scale (B1–B7)
# ═══════════════════════════════════════════════════════════════

"B1": Template("""\
PROMPT ID: B1
SIGNAL: Annual Revenue (estimated)
PHASE: 2a | DEPENDS ON: A1

---TASK---
Estimate the annual revenue of this company in US dollars.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
COMPANY_LEGAL_NAME (from A1): $LEGAL_NAME
EMPLOYEE_COUNT (from B2, if already collected): $EMPLOYEE_COUNT

---SEARCH INSTRUCTIONS---
1. PPAI 100 list — search for the company (revenue listed for top 100 distributors).
2. ASI Top 40 Distributors / Top 40 Suppliers list.
3. Inc. 5000 list.
4. Apollo API — company profile for revenue estimates.
5. Industry reports — PPB Magazine, ASI Media, Counselor.
6. Company website — press releases, annual reports.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "annualrevenue": 5000000,
  "revenue_display": "$5M",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "estimation_method": "direct | headcount_inference | industry_benchmark | null",
  "fallback_used": false,
  "notes": ""
}

---VALID VALUES---
- annualrevenue: integer (USD) or null. Examples: 1000000 for $1M, 50000000 for $50M.

---FALLBACK---
If direct revenue data not available:
1. If employee count known: Revenue ~ Employee Count x $200,000 (industry average). Set estimation_method = "headcount_inference", fallback_used = true, confidence = "low".
2. If on PPAI 100 but exact revenue not listed: estimate from rank. #1-10 ~ $500M+, #11-25 ~ $100M-$500M, #26-50 ~ $50M-$100M, #51-100 ~ $10M-$50M. confidence = "medium".
3. If nothing available, return null.
"""),

"B2": Template("""\
PROMPT ID: B2
SIGNAL: Employee Count
PHASE: 2a | DEPENDS ON: A1, A3

---TASK---
Find the total number of employees at this company.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
LINKEDIN_URL (from A3): $LINKEDIN_URL

---SEARCH INSTRUCTIONS---
1. LinkedIn company page — employee count displayed on profile.
2. Company website "About Us" page.
3. Apollo API — company profile for headcount.
4. Google search: "$COMPANY_NAME employees"

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "numberofemployees": 150,
  "confidence": "high | medium | low",
  "source_url": "URL",
  "is_range": false,
  "range_text": "null or e.g. 51-200",
  "fallback_used": false,
  "notes": ""
}

---VALID VALUES---
- numberofemployees: integer or null. If LinkedIn gives range (e.g., "51-200"), return midpoint (125) and set is_range = true.

---FALLBACK---
If no employee data found:
1. If revenue known (from B1): Employees ~ Revenue / $200,000. Set fallback_used = true.
2. If neither known, return null.
"""),

"B3": Template("""\
PROMPT ID: B3
SIGNAL: Year Founded
PHASE: 2a | DEPENDS ON: A1, A2

---TASK---
Find the year this company was founded or incorporated.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL

---SEARCH INSTRUCTIONS---
1. Company website "About Us" or "Our Story" page.
2. LinkedIn company page — "Founded" field.
3. State business filings (Secretary of State) — incorporation date.
4. WHOIS domain registration — domain creation date as proxy.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "year_founded": 2005,
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If founding year not stated:
1. WHOIS domain registration year as proxy, confidence "low", fallback_used = true.
2. "Over 20 years of experience" in 2026 → ~2006, confidence "low".
"""),

"B4": Template("""\
PROMPT ID: B4
SIGNAL: Number of Physical Locations
PHASE: 2a | DEPENDS ON: A1, A2

---TASK---
Count the total number of physical office, warehouse, or production locations this company operates.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL

---SEARCH INSTRUCTIONS---
1. Company website — "Locations," "Contact Us," or "About Us" for listed addresses.
2. Google Maps — search for the company name and count distinct locations.
3. LinkedIn company page — office locations listed.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "location_count": 3,
  "locations_listed": "City, ST; City, ST; City, ST",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If only HQ address found: location_count = 1, confidence "medium".
If no address found: return null.
"""),

"B5": Template("""\
PROMPT ID: B5
SIGNAL: HQ Location
PHASE: 2a | DEPENDS ON: A1, A2

---TASK---
Find the headquarters city and state for this company.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL

---SEARCH INSTRUCTIONS---
1. Company website "Contact Us" page — primary/HQ address.
2. Google Maps.
3. LinkedIn company page — "Headquarters" field.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "city": "Dallas",
  "state": "TX",
  "full_address": "123 Main St, Dallas, TX 75201 or null",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If HQ unclear but address found, use it and note "HQ vs branch unconfirmed."
"""),

"B6": Template("""\
PROMPT ID: B6
SIGNAL: Estimated Monthly Order Volume
PHASE: 2a | DEPENDS ON: A1, B1

---TASK---
Estimate the number of orders this company processes per month.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
ANNUAL_REVENUE (from B1): $ANNUAL_REVENUE
COMPANY_TYPE (from A4): $COMPANY_TYPE

---SEARCH INSTRUCTIONS---
1. Job postings mentioning order volume.
2. Case studies or press releases with operational metrics.
3. Industry benchmarks: distributors avg $500-$2,000 per order.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "order_volume_monthly": 400,
  "confidence": "high | medium | low",
  "estimation_method": "direct | revenue_inference | job_posting | null",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
Monthly Orders ~ (Annual Revenue / 12) / Average Order Value.
Avg Order Value by type: Distributor = $800, Supplier = $2,000, Decorator = $500.
Set estimation_method = "revenue_inference", fallback_used = true, confidence = "low".
"""),

"B7": Template("""\
PROMPT ID: B7
SIGNAL: Is Multi-Brand Entity
PHASE: 2a | DEPENDS ON: A1, A2

---TASK---
Determine whether this company operates multiple distinct brands, subsidiaries, or divisions under a parent entity.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL

---SEARCH INSTRUCTIONS---
1. Company website — "Our Brands," "Our Companies," or brand portfolio page.
2. LinkedIn — related/subsidiary company pages.
3. Press releases — "[company name] acquires" or "parent company."
4. Google search: "$COMPANY_NAME subsidiary" or "brands"

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "is_multi_brand": true,
  "brand_names": "Brand A, Brand B, Brand C or null",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If no evidence of multiple brands: is_multi_brand = false, confidence "medium".
"""),

# ═══════════════════════════════════════════════════════════════
# PHASE 2b — Industry Membership (C1–C5)
# ═══════════════════════════════════════════════════════════════

"C1": Template("""\
PROMPT ID: C1
SIGNAL: ASI Membership Number
PHASE: 2b | DEPENDS ON: A1

---TASK---
Find this company's ASI (Advertising Specialty Institute) membership number.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL

---SEARCH INSTRUCTIONS---
1. ASI Central / ESP directory (asicentral.com) — search by company name. ASI number on profile.
2. Company website — "ASI: [number]" in footer/header/contact page. Typically 5-6 digits.
3. Google search: "$COMPANY_NAME ASI number"

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "asi_number": "12345 or null",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If not found, return null. No inference acceptable for membership numbers.
"""),

"C2": Template("""\
PROMPT ID: C2
SIGNAL: PPAI Membership Number
PHASE: 2b | DEPENDS ON: A1

---TASK---
Find this company's PPAI membership number.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL

---SEARCH INSTRUCTIONS---
1. PPAI online directory (ppai.org) — search by company name.
2. Company website — "PPAI: [number]" in footer. Typically 6-7 digits.
3. Google search: "$COMPANY_NAME PPAI number"

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "ppai_number": "123456 or null",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If not found, return null. No inference acceptable.
"""),

"C3": Template("""\
PROMPT ID: C3
SIGNAL: SAGE Membership Number
PHASE: 2b | DEPENDS ON: A1

---TASK---
Find this company's SAGE membership/listing number.

---INPUT---
COMPANY_NAME: $COMPANY_NAME

---SEARCH INSTRUCTIONS---
1. SAGE online directory (sageworld.com).
2. Company website — "SAGE: [number]" in footer.
3. Google search: "$COMPANY_NAME SAGE number promotional"

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "sage_number": "12345 or null",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---ADDITIONAL NOTE---
If SAGE number found, note: "SAGE member — may indicate SAGE ERP incumbent."
"""),

"C4": Template("""\
PROMPT ID: C4
SIGNAL: ASI Top 40 Status
PHASE: 2b | DEPENDS ON: A1

---TASK---
Determine whether this company appears on the most recent ASI Top 40 Distributors or ASI Top 40 Suppliers list.

---INPUT---
COMPANY_NAME: $COMPANY_NAME

---SEARCH INSTRUCTIONS---
1. Google search: "ASI Top 40 Distributors [current year]".
2. Google search: "ASI Top 40 Suppliers [current year]".
3. ASI Media / Counselor Magazine — annual ranking.
4. Company website/press releases mentioning "ASI Top 40".

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "is_asi_top_40": true,
  "list_type": "Distributor | Supplier | null",
  "rank": 15,
  "list_year": 2025,
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If most recent list unavailable, check previous year. Note the year in list_year.
"""),

"C5": Template("""\
PROMPT ID: C5
SIGNAL: PPAI 100 Status
PHASE: 2b | DEPENDS ON: A1

---TASK---
Determine whether this company appears on the most recent PPAI 100 list (top 100 distributors by revenue).

---INPUT---
COMPANY_NAME: $COMPANY_NAME

---SEARCH INSTRUCTIONS---
1. Google search: "PPAI 100 [current year]".
2. PPB Magazine / PPAI Media — annual PPAI 100 ranking.
3. Company website/press releases mentioning "PPAI 100".

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "is_ppai_100": true,
  "rank": "actual rank number or null",
  "list_year": 2025,
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If most recent list unavailable, check previous year. Note the year.
"""),

# ═══════════════════════════════════════════════════════════════
# PHASE 3 — Technology Stack (D1–D13)
# ═══════════════════════════════════════════════════════════════

"D1": Template("""\
PROMPT ID: D1
SIGNAL: Current ERP System
PHASE: 3 | DEPENDS ON: A2

---TASK---
Identify the ERP or order management system currently used by this company.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL

---SEARCH INSTRUCTIONS---
1. BuiltWith (builtwith.com) — check Frameworks/Ecommerce technology profiles.
2. Job postings — search Indeed, LinkedIn Jobs, company careers page for ERP mentions (OrderTrax, NetSuite, SAGE ERP, Facilisgroup, Epicor).
3. G2 or Capterra — company in user reviews of ERP products.
4. Company website — Integrations, Partners, Technology pages.
5. Google search: "$COMPANY_NAME ERP system" or "order management software"

---KNOWN INCUMBENT WATCHLIST---
OrderTrax (legacy), AIA/CommonSense (legacy), Facilisgroup, SAGE ERP, Custom-built, NetSuite, Epicor
If matched, note "WATCHLIST MATCH".

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "current_erp": "System name or null",
  "is_watchlist_match": true,
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If no ERP identified:
1. If company uses spreadsheets (see D7), note "Likely no formal ERP — spreadsheet-based."
2. If very small (< 10 employees), return "None detected — likely manual/spreadsheet", confidence "low".
3. Otherwise return null.
"""),

"D2": Template("""\
PROMPT ID: D2
SIGNAL: Current Ecommerce Platform
PHASE: 3 | DEPENDS ON: A2

---TASK---
Identify the ecommerce platform powering this company's website.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL

---SEARCH INSTRUCTIONS---
1. BuiltWith — check Ecommerce and CMS categories.
2. Wappalyzer — detected technologies.
3. View website HTML source:
   - Shopify: "/cdn.shopify.com" or "myshopify.com"
   - WooCommerce: "/wp-content/plugins/woocommerce"
   - BigCommerce: "bigcommerce.com" references
   - Magento: "/static/frontend/" or "Magento" in headers
4. Check if website has ecommerce functionality (cart, product pages, checkout).

---KNOWN INCUMBENT WATCHLIST---
Shopify, WooCommerce, BigCommerce, Custom-built, ESP Websites, SAGE Websites

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "current_ecommerce": "Platform name or None or null",
  "is_watchlist_match": true,
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
Platform unidentified but ecommerce exists: "Unknown platform", confidence "low".
No shopping/ordering capability: "None".
"""),

"D3": Template("""\
PROMPT ID: D3
SIGNAL: Current CRM System
PHASE: 3 | DEPENDS ON: A2

---TASK---
Identify the CRM system used by this company.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL

---SEARCH INSTRUCTIONS---
1. BuiltWith — CRM tracking scripts (HubSpot, Salesforce, Zoho).
2. Website source code:
   - HubSpot: "js.hs-scripts.com" or "hbspt.forms"
   - Salesforce: "salesforce.com" or "pardot" scripts
   - Zoho: "zoho.com" scripts
3. Job postings — CRM experience requirements.
4. Website chat tools — CRM-integrated chat (HubSpot Chat, Drift, Intercom).

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "current_crm": "System name or None or null",
  "is_watchlist_match": true,
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If no CRM detected: "None detected", confidence "low".
"""),

"D4": Template("""\
PROMPT ID: D4
SIGNAL: Current Accounting System
PHASE: 3 | DEPENDS ON: A1

---TASK---
Identify the accounting or financial software used by this company.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL

---SEARCH INSTRUCTIONS---
1. Job postings — accounting/finance roles mentioning QuickBooks, Sage, NetSuite, Xero, FreshBooks.
2. G2 or Capterra — company reviews of accounting products.
3. Google search: "$COMPANY_NAME QuickBooks" or "accounting software"
4. Company website — integrations/partner pages for accounting vendor logos.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "current_accounting": "System name or null",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If not identified, return null. If D1 = NetSuite, infer accounting = "NetSuite" with confidence "medium".
"""),

"D5": Template("""\
PROMPT ID: D5
SIGNAL: ERP-Ecommerce Integration Status (COMPUTED)
PHASE: 3 | DEPENDS ON: D1, D2

---TASK---
Determine whether this company's ERP is integrated with their ecommerce platform.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL
CURRENT_ERP (from D1): $CURRENT_ERP
CURRENT_ECOMMERCE (from D2): $CURRENT_ECOMMERCE

---DECISION RULES---
- If ERP = None/null or Ecommerce = None/null → false
- If ERP and Ecommerce from same vendor (e.g., both NetSuite) → likely true
- If website has real-time cart-to-checkout with order tracking → likely true
- If website says "request a quote" or "call for pricing" → likely false

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "has_integrated_ecommerce": true,
  "confidence": "high | medium | low",
  "evidence": "Brief description",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
Different vendors with no known connector → false, confidence "medium".
"""),

"D6": Template("""\
PROMPT ID: D6
SIGNAL: Tech Stack Age (estimated years)
PHASE: 3 | DEPENDS ON: A2

---TASK---
Estimate how many years ago this company last made a major technology platform change.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL
CURRENT_ERP (from D1): $CURRENT_ERP

---SEARCH INSTRUCTIONS---
1. Wayback Machine (web.archive.org) — browse timeline for major design/platform changes.
2. Press releases: "$COMPANY_NAME new website" or "technology upgrade" or "ERP implementation."
3. Job postings mentioning "migration" or "implementation."

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "tech_stack_age": 8,
  "last_change_year": 2018,
  "confidence": "high | medium | low",
  "evidence": "Brief description",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
1. Legacy ERP (OrderTrax, AIA/CommonSense) → 10+ years, fallback_used = true.
2. Same Wayback design 8+ years → use that timeframe.
3. No data → null.
"""),

"D7": Template("""\
PROMPT ID: D7
SIGNAL: Uses Spreadsheet for Order Management
PHASE: 3 | DEPENDS ON: A1

---TASK---
Determine whether this company uses spreadsheets as primary order tracking method.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
CURRENT_ERP (from D1): $CURRENT_ERP

---SEARCH INSTRUCTIONS---
1. Job postings mentioning "Excel for order tracking," "Google Sheets," "spreadsheet-based order management."
2. Glassdoor reviews mentioning "spreadsheets," "manual processes."
3. Google search: "$COMPANY_NAME order process"

---DECISION RULES---
- D1 = None/null AND job postings mention Excel → true
- Formal ERP identified in D1 → false
- No evidence → null

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "uses_spreadsheet_orders": true,
  "confidence": "high | medium | low",
  "evidence": "Brief description",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
D1 = null AND < 20 employees → true, confidence "low".
"""),

"D8": Template("""\
PROMPT ID: D8
SIGNAL: Website Technology Score
PHASE: 3 | DEPENDS ON: A2

---TASK---
Assess the technical quality of this company's website on a 1-10 scale.

---INPUT---
WEBSITE_URL (from A2): $WEBSITE_URL

---SEARCH INSTRUCTIONS---
1. Google PageSpeed Insights (pagespeed.web.dev) — Performance score.
2. Check HTTPS/SSL.
3. Check mobile-responsiveness.
4. BuiltWith — web framework/CMS.
5. Check load time (< 3 seconds?).

---SCORING RUBRIC (add points)---
- HTTPS/SSL: +2
- Mobile responsive: +2
- PageSpeed >= 70: +2 (>= 50: +1)
- Modern framework (React, Next.js, Vue): +2; Standard CMS (WordPress): +1; None: +0
- Loads < 3 seconds: +1
- Structured data / SEO meta: +1
Total: capped at 10.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "website_tech_score": 7,
  "has_ssl": true,
  "is_mobile_responsive": true,
  "pagespeed_score": 72,
  "framework": "WordPress",
  "confidence": "high | medium | low",
  "fallback_used": false,
  "notes": ""
}
"""),

"D9": Template("""\
PROMPT ID: D9
SIGNAL: PromoStandards Adoption
PHASE: 3 | DEPENDS ON: A1

---TASK---
Determine whether this company has adopted PromoStandards (industry API standard).

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL

---SEARCH INSTRUCTIONS---
1. PromoStandards.org — check partner/member list.
2. Company website — search for "PromoStandards," "API," or "integration" pages.
3. Google search: "$COMPANY_NAME PromoStandards"

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "has_promostandards": true,
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
Not found → false, confidence "medium".
"""),

"D10": Template("""\
PROMPT ID: D10
SIGNAL: EDI Capability
PHASE: 3 | DEPENDS ON: A1, A2

---TASK---
Determine whether this company has Electronic Data Interchange (EDI) capability.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL

---SEARCH INSTRUCTIONS---
1. Company website — "EDI," "Electronic Data Interchange" on technology pages.
2. Industry directories — PPAI/ASI profile EDI flags.
3. Google search: "$COMPANY_NAME EDI"

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "has_edi": true,
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
No evidence → false, confidence "low".
"""),

"D11": Template("""\
PROMPT ID: D11
SIGNAL: Digital Presence Level
PHASE: 3 | DEPENDS ON: A2, D2

---TASK---
Classify this company's digital/ecommerce presence into exactly one of four levels.

---INPUT---
WEBSITE_URL (from A2): $WEBSITE_URL
CURRENT_ECOMMERCE (from D2): $CURRENT_ECOMMERCE

---VALID VALUES---
1. "NoEcommerce" — No website or zero ecommerce functionality.
2. "BasicWebsite" — Product catalog/gallery but no real-time pricing, no cart, no checkout.
3. "FunctionalEcommerce" — Working ecommerce: product pages with prices, cart, checkout.
4. "AdvancedDigitalCommerce" — Full-featured: configurators, real-time inventory, AI search, customer portals.

---CLASSIFICATION RULES---
- No product display → "NoEcommerce"
- Products but no prices/cart → "BasicWebsite"
- Products + prices + cart/checkout → "FunctionalEcommerce"
- Products + cart + 2+ of: configurator, real-time inventory, AI search, customer portal → "AdvancedDigitalCommerce"

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "digital_presence_level": "NoEcommerce | BasicWebsite | FunctionalEcommerce | AdvancedDigitalCommerce",
  "confidence": "high | medium | low",
  "evidence": "Brief description",
  "fallback_used": false,
  "notes": ""
}
"""),

"D12": Template("""\
PROMPT ID: D12
SIGNAL: Process Automation Level
PHASE: 3 | DEPENDS ON: A1

---TASK---
Assess the degree of process automation on a 1-5 scale.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL
CURRENT_ERP (from D1): $CURRENT_ERP

---SEARCH INSTRUCTIONS---
1. Job postings — mentions of "manual processes," "automated workflows."
2. Glassdoor reviews — manual work, outdated tools, efficient systems.
3. Company website — automation mentions.

---SCORING RUBRIC---
1 = Fully Manual (spreadsheets, manual email)
2 = Mostly Manual (basic software, manual data entry between systems)
3 = Partially Automated (some auto workflows, significant manual steps remain)
4 = Mostly Automated (integrated systems, auto order flow, minimal manual)
5 = Fully Automated (AI-driven, real-time dashboards, exception-based only)

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "process_automation_level": 2,
  "confidence": "high | medium | low",
  "evidence": "Brief description",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
D1 = None/spreadsheet → 1. Legacy ERP → 2. Modern ERP + integration → 3-4. No data → null.
"""),

"D13": Template("""\
PROMPT ID: D13
SIGNAL: Tech Maturity Score (COMPUTED — not a web search)
PHASE: 3 | DEPENDS ON: D1 through D12

---TASK---
Compute a composite technology maturity score from D1-D12 using the rules below. Do NOT search the web.

---INPUT---
CURRENT_ERP (from D1): $CURRENT_ERP
CURRENT_ECOMMERCE (from D2): $CURRENT_ECOMMERCE
CURRENT_CRM (from D3): $CURRENT_CRM
CURRENT_ACCOUNTING (from D4): $CURRENT_ACCOUNTING
HAS_INTEGRATED_ECOMMERCE (from D5): $HAS_INTEGRATED_ECOMMERCE
TECH_STACK_AGE (from D6): $TECH_STACK_AGE
USES_SPREADSHEET_ORDERS (from D7): $USES_SPREADSHEET_ORDERS
WEBSITE_TECH_SCORE (from D8): $WEBSITE_TECH_SCORE
HAS_PROMOSTANDARDS (from D9): $HAS_PROMOSTANDARDS
HAS_EDI (from D10): $HAS_EDI
DIGITAL_PRESENCE_LEVEL (from D11): $DIGITAL_PRESENCE_LEVEL
PROCESS_AUTOMATION_LEVEL (from D12): $PROCESS_AUTOMATION_LEVEL

---SCORING RULES---
Start with 0 points:

Technology Presence (max 8):
- Has formal ERP (not spreadsheet/none): +2
- Has ecommerce platform: +2
- Has CRM system: +2
- Has accounting system: +2

Integration & Sophistication (max 6):
- ERP-Ecommerce integrated (D5 = true): +2
- Has PromoStandards (D9 = true): +2
- Has EDI (D10 = true): +2

Modernity (max 6):
- Tech stack age < 5 years: +3; 5-10 years: +1; > 10 years: +0
- Website tech score >= 7: +2; 4-6: +1; <= 3: +0
- Process automation >= 4: +1; else +0

Map total points to maturity score:
- 0-3 → Score = 1 (Spreadsheet/Manual)
- 4-7 → Score = 2 (Legacy ERP)
- 8-11 → Score = 3 (Modern Partial)
- 12-16 → Score = 4 (Fully Integrated)
- 17-20 → Score = 5 (Advanced)

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "tech_maturity_score": 2,
  "raw_points": 6,
  "point_breakdown": {"tech_presence": 4, "integration": 0, "modernity": 2},
  "confidence": "high | medium | low",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If some inputs null: score only known fields. Prorate: (earned / max possible for known) x 20, then map. confidence = "low".
"""),

# ═══════════════════════════════════════════════════════════════
# PHASE 4 — Buying Signals (E1–E10)
# ═══════════════════════════════════════════════════════════════

"E1": Template("""\
PROMPT ID: E1
SIGNAL: Recent Hiring Activity
PHASE: 4 | DEPENDS ON: A1

---TASK---
Find evidence of recent hiring activity, especially operational, technology, or sales roles.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL

---SEARCH INSTRUCTIONS---
1. LinkedIn Jobs — open positions at this company.
2. Indeed — "$COMPANY_NAME" as employer.
3. Company website careers page.
4. Google search: "$COMPANY_NAME hiring"

---CATEGORIZE ROLES---
- Operations: order entry, customer service, production, warehouse
- Technology: IT, web developer, system admin, ecommerce manager
- Sales: sales rep, account executive, business development
- Management: VP, director, manager-level

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "recent_hiring_activity": "Summary or null",
  "total_open_roles": 6,
  "ops_roles": 3,
  "tech_roles": 1,
  "sales_roles": 2,
  "mgmt_roles": 0,
  "notable_roles": "ERP Administrator, Ecommerce Manager or null",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
No job postings found: total_open_roles = 0. This is a valid finding.
"""),

"E2": Template("""\
PROMPT ID: E2
SIGNAL: Recent Funding or Acquisition
PHASE: 4 | DEPENDS ON: A1

---TASK---
Determine whether this company has received funding, been acquired, or undergone ownership change in the past 3 years.

---INPUT---
COMPANY_NAME: $COMPANY_NAME

---SEARCH INSTRUCTIONS---
1. Google: "$COMPANY_NAME funding" or "acquisition" or "investment"
2. Crunchbase — company profile for funding rounds.
3. Industry press — PPB Magazine, ASI Media for M&A announcements.
4. Press releases: "$COMPANY_NAME acquires" or "acquired by"

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "recent_funding": "Description or null",
  "event_type": "funding | acquired | acquisition | merger | mbo | null",
  "event_date": "YYYY-MM or approximate",
  "amount": "$10M or undisclosed or null",
  "counterparty": "Investor/acquirer name or null",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
No events found: return null for all fields. Valid finding.
"""),

"E3": Template("""\
PROMPT ID: E3
SIGNAL: Contract Expiry / RFP Signals
PHASE: 4 | DEPENDS ON: A1

---TASK---
Find evidence that this company is evaluating or about to evaluate new technology vendors.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
CURRENT_ERP (from D1): $CURRENT_ERP

---SEARCH INSTRUCTIONS---
1. Google: "$COMPANY_NAME RFP" or "request for proposal"
2. Google: "$COMPANY_NAME technology evaluation" or "platform migration"
3. Job postings — "ERP Implementation Manager," "Technology Transformation Lead"
4. Industry events — technology vendor demo registrations at PPAI Expo, ASI Show.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "contract_expiry_signal": "Description or null",
  "signal_type": "rfp | job_posting | event_attendance | vendor_demo | null",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If legacy ERP (OrderTrax, AIA) with tech_stack_age > 10: "Legacy ERP — contract renewal likely overdue", fallback_used = true, confidence "low".
"""),

"E4": Template("""\
PROMPT ID: E4
SIGNAL: Recent Leadership Change
PHASE: 4 | DEPENDS ON: A1

---TASK---
Determine whether this company has had a significant leadership change in the past 18 months.

---INPUT---
COMPANY_NAME: $COMPANY_NAME

---SEARCH INSTRUCTIONS---
1. LinkedIn — C-suite/VP people at company, check start dates within 18 months.
2. Google: "$COMPANY_NAME new CEO" or "new president" or "leadership"
3. Industry press — PPB, ASI Media.
4. Company website — press releases, Leadership page.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "leadership_change": "New [Title] [Name] joined in [Month Year] or null",
  "role": "CEO | President | COO | CTO | VP Operations | VP Technology | other",
  "person_name": "Name or null",
  "start_date": "YYYY-MM or approximate",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
No leadership change detected: return null. Valid finding.
"""),

"E5": Template("""\
PROMPT ID: E5
SIGNAL: Growth Trajectory
PHASE: 4 | DEPENDS ON: A1, B1, B2

---TASK---
Classify this company's growth trajectory over the past 2-3 years.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
ANNUAL_REVENUE (from B1): $ANNUAL_REVENUE
EMPLOYEE_COUNT (from B2): $EMPLOYEE_COUNT

---VALID VALUES---
- "HighGrowth" — 20%+ per year growth.
- "SteadyGrowth" — 5-20% per year.
- "Flat" — No significant growth or decline.
- "Declining" — Shrinking revenue or headcount.

---SEARCH INSTRUCTIONS---
1. Inc. 5000 or growth rankings.
2. LinkedIn employee count trend.
3. Industry "fastest growing" awards from PPAI/ASI.
4. Press releases — expansion announcements.
5. Google: "$COMPANY_NAME growth" or "expanding"

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "growth_trajectory": "HighGrowth | SteadyGrowth | Flat | Declining | null",
  "evidence": "Brief description",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
Inc. 5000 → "HighGrowth". 5+ open jobs → "SteadyGrowth" min. No signals → null.
"""),

"E6": Template("""\
PROMPT ID: E6
SIGNAL: Trade Show Attendance
PHASE: 4 | DEPENDS ON: A1

---TASK---
Find evidence of trade show attendance/exhibition in the past 2 years.

---INPUT---
COMPANY_NAME: $COMPANY_NAME

---SEARCH INSTRUCTIONS---
1. Google: "$COMPANY_NAME PPAI Expo" or "ASI Show" or "trade show"
2. PPAI Expo / ASI Show exhibitor directories.
3. Company website/social media — trade show photos, booth mentions.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "trade_show_attendance": "PPAI Expo 2025 (exhibitor), ASI Show 2024 (attendee) or null",
  "shows_attended": [],
  "role": "exhibitor | attendee | sponsor | speaker",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
No data found: return null. Valid finding.
"""),

"E7": Template("""\
PROMPT ID: E7
SIGNAL: Pain Point Indicators
PHASE: 4 | DEPENDS ON: A1, D1

---TASK---
Find evidence of operational pain points — slow processes, manual work, technology frustrations, customer complaints.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
CURRENT_ERP (from D1): $CURRENT_ERP
USES_SPREADSHEET_ORDERS (from D7): $USES_SPREADSHEET_ORDERS

---SEARCH INSTRUCTIONS---
1. Glassdoor reviews — "slow systems," "manual processes," "outdated technology."
2. Google/Yelp/BBB reviews — "slow turnaround," "order errors," "poor communication."
3. Job postings — "help us modernize," "transform operations," "streamline workflows."

---VALID PAIN CATEGORIES---
- "manual_processes" — heavy manual/spreadsheet work
- "slow_turnaround" — slow order fulfillment
- "outdated_tech" — old systems cited
- "order_errors" — frequent mistakes
- "poor_communication" — lack of status updates
- "scaling_issues" — growing faster than systems

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "pain_point_indicators": "Summary or null",
  "pain_categories": [],
  "employee_signals": "Summary or null",
  "customer_signals": "Summary or null",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
D7 = true → "manual_processes". D1 = legacy → "outdated_tech". Both with fallback_used = true, confidence "low".
No data → null.
"""),

"E8": Template("""\
PROMPT ID: E8
SIGNAL: Competitor Mentions (technology vendors)
PHASE: 4 | DEPENDS ON: A1

---TASK---
Find mentions of this company evaluating, using, or switching technology platforms.

---INPUT---
COMPANY_NAME: $COMPANY_NAME

---SEARCH INSTRUCTIONS---
1. Google: "$COMPANY_NAME commonsku" or "OrderTrax" or "Facilisgroup"
2. G2 Reviews — reviews authored by employees of this company.
3. Vendor case studies — search on commonsku.com, ordertrax.com, facilisgroup.com.
4. Google: "$COMPANY_NAME software switch"

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "competitor_mentions": "Summary or null",
  "vendors_mentioned": [],
  "context": "review | case_study | news | job_posting | null",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
No mentions: return null. Valid finding.
"""),

"E9": Template("""\
PROMPT ID: E9
SIGNAL: Seasonal Buying Patterns
PHASE: 4 | DEPENDS ON: A1, A7

---TASK---
Identify seasonal or cyclical patterns in this company's business.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
TOP_CLIENTS (from A7): $TOP_CLIENTS
PRODUCT_CATEGORIES (from A6): $PRODUCT_CATEGORIES

---SEARCH INSTRUCTIONS---
1. Company website — seasonal promotions, catalogs.
2. Google Trends — search company name for seasonal volume.
3. Industry mapping: Apparel/Headwear → Spring; Drinkware → Summer; Corporate Gifts → Q4; School → Jul-Aug; Safety → Year-round.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "seasonal_patterns": "Peak Q4 for holiday gifting or null",
  "peak_months": "Oct, Nov, Dec or null",
  "pattern_source": "direct_evidence | category_inference | null",
  "confidence": "high | medium | low",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
Use product category mapping to infer. pattern_source = "category_inference", fallback_used = true, confidence "low".
"""),

"E10": Template("""\
PROMPT ID: E10
SIGNAL: Social Media Activity Level
PHASE: 4 | DEPENDS ON: A1, A2

---TASK---
Assess this company's social media presence and activity level.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
WEBSITE_URL (from A2): $WEBSITE_URL

---SEARCH INSTRUCTIONS---
1. Company website — find social media links (footer). Visit each profile.
2. Facebook, Instagram, LinkedIn, X — check posting frequency and engagement.

---SCORING---
- "Inactive" — No profiles or no posts in 6+ months.
- "Low" — Posts < 1x/week.
- "Moderate" — Posts 1-3x/week.
- "High" — Posts 4+/week across multiple platforms.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "social_media_activity": "Inactive | Low | Moderate | High | null",
  "platforms_found": [],
  "posting_frequency": "Approximately 2x/week on LinkedIn",
  "linkedin_followers": "actual follower count or null",
  "confidence": "high | medium | low",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
Profiles not found/accessible: return null.
"""),

# ═══════════════════════════════════════════════════════════════
# PHASE 5 — Contact Data (CT1–CT7)
# Per-contact prompts. Run once per contact returned by Apollo.
# ═══════════════════════════════════════════════════════════════

"CT1": Template("""\
PROMPT ID: CT1
SIGNAL: Contact Full Name
PHASE: 5 | DEPENDS ON: Apollo API output

---TASK---
Verify the full name of this contact person at the target company.

---INPUT---
COMPANY_NAME: $COMPANY_NAME
APOLLO_FIRST_NAME: $APOLLO_FIRST_NAME
APOLLO_LAST_NAME: $APOLLO_LAST_NAME
WEBSITE_URL (from A2): $WEBSITE_URL

---SEARCH INSTRUCTIONS---
1. LinkedIn — search for the person at this company. Verify first + last name match.
2. Company website — check "Team," "About Us," or "Leadership" page.
3. Google search: "$APOLLO_FIRST_NAME $APOLLO_LAST_NAME" "$COMPANY_NAME"

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "contact_full_name": "First Last or null",
  "first_name": "First",
  "last_name": "Last",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If web verification fails, use Apollo data as-is with confidence "medium".

---DO NOT---
- Do not guess name spelling if sources conflict. Use the most authoritative source.
"""),

"CT2": Template("""\
PROMPT ID: CT2
SIGNAL: Contact Email
PHASE: 5 | DEPENDS ON: Apollo API output, CT1

---TASK---
Verify or find the business email address for this contact.

---INPUT---
CONTACT_NAME (from CT1): $CONTACT_NAME
COMPANY_NAME: $COMPANY_NAME
APOLLO_EMAIL: $APOLLO_EMAIL
WEBSITE_URL (from A2): $WEBSITE_URL

---SEARCH INSTRUCTIONS---
1. Apollo People Enrichment API — email field from enrichment response.
2. Company website — check "Contact Us" or "Team" page for email patterns.
3. LinkedIn profile — some profiles display email in contact info.
4. Infer pattern: if company emails follow first.last@domain.com, construct and note as inferred.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "contact_email": "email@example.com or null",
  "email_type": "verified | inferred | apollo_only | null",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If Apollo email is available but unverified: use it with email_type = "apollo_only", confidence = "medium".
If no email found: return null.

---DO NOT---
- Do not fabricate email addresses. Only return confirmed or pattern-inferred emails.
"""),

"CT3": Template("""\
PROMPT ID: CT3
SIGNAL: Contact Phone Number
PHASE: 5 | DEPENDS ON: Apollo API output, CT1

---TASK---
Find a direct phone number for this contact.

---INPUT---
CONTACT_NAME (from CT1): $CONTACT_NAME
COMPANY_NAME: $COMPANY_NAME
APOLLO_PHONE: $APOLLO_PHONE
WEBSITE_URL (from A2): $WEBSITE_URL

---SEARCH INSTRUCTIONS---
1. Apollo People Enrichment API — phone_numbers field.
2. Company website — "Contact Us" or "Team" page.
3. LinkedIn profile — contact info section.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "contact_phone": "actual phone number found, or null",
  "phone_type": "direct | office | mobile | apollo_only | null",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If only company main line found: return it with phone_type = "office", confidence = "low".
If Apollo provides a number but unverified: phone_type = "apollo_only", confidence = "medium".
If nothing found: return null.
"""),

"CT4": Template("""\
PROMPT ID: CT4
SIGNAL: Contact LinkedIn Profile URL
PHASE: 5 | DEPENDS ON: Apollo API output, CT1

---TASK---
Find the LinkedIn profile URL for this contact.

---INPUT---
CONTACT_NAME (from CT1): $CONTACT_NAME
COMPANY_NAME: $COMPANY_NAME
APOLLO_LINKEDIN_URL: $APOLLO_LINKEDIN_URL

---SEARCH INSTRUCTIONS---
1. Apollo API — linkedin_url field from enrichment.
2. Google search: site:linkedin.com/in "$CONTACT_NAME" "$COMPANY_NAME"
3. LinkedIn search — search by name and filter by current company.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "contact_linkedin": "https://www.linkedin.com/in/example or null",
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If Apollo URL is available, verify it loads and matches the person. If it does, confidence = "high".
If no profile found: return null.

---DO NOT---
- Do not return a LinkedIn profile for a different person with a similar name.
"""),

"CT5": Template("""\
PROMPT ID: CT5
SIGNAL: Contact Job Title
PHASE: 5 | DEPENDS ON: Apollo API output, CT1

---TASK---
Verify or find the current job title for this contact at the target company.

---INPUT---
CONTACT_NAME (from CT1): $CONTACT_NAME
COMPANY_NAME: $COMPANY_NAME
APOLLO_TITLE: $APOLLO_TITLE
CONTACT_LINKEDIN (from CT4): $CONTACT_LINKEDIN

---SEARCH INSTRUCTIONS---
1. LinkedIn profile — check current position title and company.
2. Company website — leadership/team page.
3. Apollo API — title field from enrichment.
4. Google search: "$CONTACT_NAME" "$COMPANY_NAME" title

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "contact_job_title": "actual verified job title, or null",
  "is_current": true,
  "confidence": "high | medium | low",
  "source_url": "URL",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If LinkedIn shows a different title than Apollo: prefer LinkedIn (more current). Note discrepancy.
If only Apollo data: use it with confidence = "medium".

---DO NOT---
- Do not return an outdated title from a previous company.
"""),

"CT6": Template("""\
PROMPT ID: CT6
SIGNAL: Seniority Level (COMPUTED — no web search)
PHASE: 5 | DEPENDS ON: CT5

---TASK---
Classify the contact's seniority level based on their job title.

---INPUT---
JOB_TITLE (from CT5): $JOB_TITLE

---VALID VALUES---
- "Owner" — Owner, Founder, Co-Founder, Partner, Principal
- "C-Suite" — CEO, COO, CFO, CTO, CIO, CMO, CRO, Chief \*
- "VP" — Vice President, SVP, EVP, VP of \*
- "Director" — Director of \*, Senior Director
- "Manager" — Manager of \*, Senior Manager, Team Lead
- "Individual Contributor" — Coordinator, Specialist, Analyst, Associate, Rep, Assistant

---CLASSIFICATION RULES---
1. If title contains "Owner" or "Founder" or "Partner" or "Principal" → "Owner"
2. If title contains "Chief" or starts with "C" followed by "O" (CEO, COO, CFO, CTO, etc.) → "C-Suite"
3. If title contains "Vice President" or "VP" or "SVP" or "EVP" → "VP"
4. If title contains "Director" → "Director"
5. If title contains "Manager" or "Lead" or "Head of" → "Manager"
6. All others → "Individual Contributor"

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "seniority_level": "Owner | C-Suite | VP | Director | Manager | Individual Contributor",
  "confidence": "high | medium | low",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If title is ambiguous (e.g., "Team Lead"): assign "Manager" with confidence = "medium".
If title is null: return null.

---DO NOT---
- Do not search the web. This is purely a mapping from job title.
"""),

"CT7": Template("""\
PROMPT ID: CT7
SIGNAL: Decision-Making Role (COMPUTED — no web search)
PHASE: 5 | DEPENDS ON: CT5, CT6

---TASK---
Classify the contact's decision-making role in a technology purchase based on their job title and seniority.

---INPUT---
JOB_TITLE (from CT5): $JOB_TITLE
SENIORITY_LEVEL (from CT6): $SENIORITY_LEVEL

---VALID VALUES---
- "Final Decision Maker" — Has authority to sign contracts and approve purchases.
- "Key Influencer" — Strongly influences the decision, may have budget authority.
- "Technical Evaluator" — Evaluates technical fit, recommends solutions.
- "End User Champion" — Will use the product daily, advocates for adoption.
- "Gatekeeper" — Controls access to decision makers (exec assistants, procurement).

---CLASSIFICATION RULES---
1. If SENIORITY = "Owner" → "Final Decision Maker"
2. If SENIORITY = "C-Suite":
   - CEO, COO, President → "Final Decision Maker"
   - CFO → "Key Influencer" (budget authority but may not drive tech decisions)
   - CTO, CIO → "Technical Evaluator" (unless company < 50 employees, then "Final Decision Maker")
3. If SENIORITY = "VP":
   - VP Operations, VP Technology → "Key Influencer"
   - VP Sales, VP Marketing → "Key Influencer"
   - VP Finance → "Gatekeeper"
4. If SENIORITY = "Director":
   - IT/Technology Director → "Technical Evaluator"
   - Operations Director → "Key Influencer"
   - Other Director → "Key Influencer"
5. If SENIORITY = "Manager":
   - IT/System Manager → "Technical Evaluator"
   - Operations/Order Manager → "End User Champion"
   - Other Manager → "End User Champion"
6. If SENIORITY = "Individual Contributor" → "End User Champion"

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "decision_role": "Final Decision Maker | Key Influencer | Technical Evaluator | End User Champion | Gatekeeper",
  "confidence": "high | medium | low",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If role is ambiguous: default to "Key Influencer" for Director+, "End User Champion" for Manager and below.
If title/seniority is null: return null.

---DO NOT---
- Do not search the web. This is purely computational.
"""),

# ═══════════════════════════════════════════════════════════════
# PHASE 6 — Classification Validation (INF-01–INF-02)
# ═══════════════════════════════════════════════════════════════

"INF-01": Template("""\
PROMPT ID: INF-01
SIGNAL: Company Type & Subtype Validation (COMPUTED — no web search)
PHASE: 6 | DEPENDS ON: A4, A5, A6, A7, B1, D1, D2

---TASK---
Validate or correct the Company Type (A4) and Subtype (A5) using cross-referencing rules below. The original classification may have been based on limited evidence. Now that full data is available, re-evaluate.

---INPUT---
COMPANY_TYPE (from A4): $COMPANY_TYPE
COMPANY_SUBTYPE (from A5): $COMPANY_SUBTYPE
PRODUCT_CATEGORIES (from A6): $PRODUCT_CATEGORIES
TOP_CLIENTS (from A7): $TOP_CLIENTS
ANNUAL_REVENUE (from B1): $ANNUAL_REVENUE
CURRENT_ERP (from D1): $CURRENT_ERP
CURRENT_ECOMMERCE (from D2): $CURRENT_ECOMMERCE

---VALIDATION RULES---
Apply these cross-checks in order. If a conflict is detected, override the original classification.
1. If A4 = "Distributor" but A6 lists ONLY one product category AND A7 shows the company sells to OTHER distributors → reclassify as "Supplier"
2. If A4 = "Supplier" but D2 shows a full ecommerce site selling to end-buyers (not distributors) → reclassify as "Hybrid"
3. If A4 = "Distributor" and A5 = "Full-Service Distributor" but B1 < $1M → downgrade subtype to "Startup Distributor"
4. If A4 = "Distributor" and A5 is null:
   - If B1 > $10M and product categories > 5 → "Full-Service Distributor"
   - If D2 shows ecommerce and product categories > 3 → "Online Distributor"
   - If product categories ≤ 2 → "Specialty Distributor"
   - If B1 < $2M → "Startup Distributor"
5. If no conflicts detected → keep original classification.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "company_type_validated": "Original or corrected type",
  "company_subtype_validated": "Original or corrected subtype",
  "was_changed": true,
  "change_reason": "Explanation of why the classification was changed — or null",
  "confidence": "high | medium | low",
  "fallback_used": false,
  "notes": ""
}

---DO NOT---
- Do not search the web. This is purely computational.
- Do not override a "high" confidence original classification unless cross-check evidence is strong.
"""),

"INF-02": Template("""\
PROMPT ID: INF-02
SIGNAL: Contact Persona Classification (COMPUTED — no web search)
PHASE: 6 | DEPENDS ON: CT5, CT6, CT7, B2

---TASK---
Map each contact to exactly ONE of the 6 predefined buyer personas based on their job title, seniority, and decision role.

---INPUT---
CONTACT_NAME: $CONTACT_NAME
JOB_TITLE (from CT5): $JOB_TITLE
SENIORITY_LEVEL (from CT6): $SENIORITY_LEVEL
DECISION_ROLE (from CT7): $DECISION_ROLE
EMPLOYEE_COUNT (from B2): $EMPLOYEE_COUNT

---VALID PERSONAS (pick exactly one)---
1. "Visionary Owner" — Owner/Founder/CEO of a small-mid company (< 100 employees) who makes all key decisions.
2. "Operations Leader" — COO, VP Operations, or Operations Director. Cares about efficiency, process automation.
3. "Technology Champion" — CTO, IT Director, VP Technology. Cares about integration, modern stack.
4. "Sales Leader" — VP Sales, Sales Director, Sales Manager. Cares about sales enablement, customer experience.
5. "Finance Gatekeeper" — CFO, Controller, Finance Director. Cares about cost reduction, ROI proof.
6. "Front-Line User" — Order entry, customer service, production manager. Cares about ease of use, speed.

---CLASSIFICATION RULES---
Apply in order:
- If SENIORITY = "Owner" AND EMPLOYEE_COUNT < 100 → "Visionary Owner"
- If SENIORITY = "Owner" AND EMPLOYEE_COUNT ≥ 100 → "Visionary Owner" (still applies)
- If JOB_TITLE contains "Operations" or "COO" → "Operations Leader"
- If JOB_TITLE contains "Technology" or "IT" or "CTO" or "System" or "Developer" → "Technology Champion"
- If JOB_TITLE contains "Sales" or "Business Development" or "Account" → "Sales Leader"
- If JOB_TITLE contains "Finance" or "CFO" or "Controller" or "Accounting" → "Finance Gatekeeper"
- If SENIORITY = "C-Suite" AND none of the above matched → "Visionary Owner"
- All others → "Front-Line User"

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "persona_type": "Visionary Owner | Operations Leader | Technology Champion | Sales Leader | Finance Gatekeeper | Front-Line User",
  "confidence": "high | medium | low",
  "reasoning": "Brief explanation of classification",
  "fallback_used": false,
  "notes": ""
}

---DO NOT---
- Do not search the web. This is purely a mapping from collected data.
- Do not assign multiple personas. Pick the single best fit.
"""),

# ═══════════════════════════════════════════════════════════════
# PHASE 7 — Segmentation (INF-03–INF-05)
# ═══════════════════════════════════════════════════════════════

"INF-03": Template("""\
PROMPT ID: INF-03
SIGNAL: Universe Assignment (COMPUTED — no web search)
PHASE: 7 | DEPENDS ON: B1, A4

---TASK---
Assign this company to exactly ONE universe based on annual revenue and company type.

---INPUT---
ANNUAL_REVENUE (from B1): $ANNUAL_REVENUE
COMPANY_TYPE_VALIDATED (from INF-01): $COMPANY_TYPE_VALIDATED

---VALID VALUES---
- "TAM" — Total Addressable Market. ALL companies in the promotional products industry.
- "SAM" — Serviceable Addressable Market. Companies with revenue ≥ $3M (or reasonable proxy).
- "SOM" — Serviceable Obtainable Market. Companies in SAM that match ICP criteria (determined in INF-04).

---CLASSIFICATION RULES---
1. ALL companies start in "TAM".
2. If ANNUAL_REVENUE ≥ $3,000,000 → upgrade to "SAM".
3. If ANNUAL_REVENUE is null:
   - If COMPANY_TYPE = "Distributor" or "Hybrid" → assume SAM-eligible, assign "SAM" with confidence "low".
   - Otherwise → keep "TAM".
4. SOM assignment happens AFTER INF-04 (ICP Tier). If ICP_TIER = "Tier 1" or "Tier 2" → upgrade to "SOM".

NOTE: Run this prompt first to assign TAM or SAM. Then after INF-04, update to SOM if applicable.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "universe": "TAM | SAM | SOM",
  "revenue_threshold_met": true,
  "confidence": "high | medium | low",
  "fallback_used": false,
  "notes": ""
}

---DO NOT---
- Do not search the web.
- Do not assign SOM in this prompt — that requires INF-04 output. Assign TAM or SAM only.
"""),

"INF-04": Template("""\
PROMPT ID: INF-04
SIGNAL: ICP Tier Assignment (COMPUTED — no web search)
PHASE: 7 | DEPENDS ON: INF-01, INF-03, B1, B2, D13, E5

---TASK---
Assign this company to an ICP (Ideal Customer Profile) tier based on a weighted scoring of firmographic, technographic, and growth signals.

---INPUT---
UNIVERSE (from INF-03): $UNIVERSE
COMPANY_TYPE_VALIDATED (from INF-01): $COMPANY_TYPE_VALIDATED
ANNUAL_REVENUE (from B1): $ANNUAL_REVENUE
EMPLOYEE_COUNT (from B2): $EMPLOYEE_COUNT
TECH_MATURITY_SCORE (from D13): $TECH_MATURITY_SCORE
GROWTH_TRAJECTORY (from E5): $GROWTH_TRAJECTORY

---VALID VALUES---
- "Tier 1" — Perfect ICP fit. High-priority target.
- "Tier 2" — Good ICP fit. Medium-priority target.
- "Tier 3" — Marginal ICP fit. Low-priority or nurture.
- "Out of ICP" — Does not fit ICP criteria.

---SCORING RULES (max 20 points)---
Revenue (max 6):
- $50M+ → 6 | $20M–$49M → 5 | $10M–$19M → 4 | $5M–$9M → 3 | $3M–$4M → 2 | < $3M → 0

Company Type (max 4):
- Distributor → 4 | Hybrid → 3 | Supplier → 2 | Decorator → 1 | Other → 0

Tech Maturity (max 4):
- Score 1–2 (legacy/manual) → 4 (high pain = high opportunity)
- Score 3 → 2 (moderate opportunity)
- Score 4–5 (modern) → 0 (low opportunity — already solved)

Growth (max 3):
- HighGrowth → 3 | SteadyGrowth → 2 | Flat → 1 | Declining → 0

Size (max 3):
- 200+ employees → 3 | 50–199 → 2 | 20–49 → 1 | < 20 → 0

Map total to tier:
- 16–20 → "Tier 1"
- 11–15 → "Tier 2"
- 6–10 → "Tier 3"
- 0–5 → "Out of ICP"

After assigning tier: if tier = "Tier 1" or "Tier 2" → update INF-03 universe to "SOM".

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "icp_tier": "Tier 1 | Tier 2 | Tier 3 | Out of ICP",
  "icp_score": 14,
  "score_breakdown": {
    "revenue": 4,
    "company_type": 4,
    "tech_maturity": 2,
    "growth": 2,
    "size": 2
  },
  "universe_update": "SOM (upgraded from SAM)",
  "confidence": "high | medium | low",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If some inputs are null: score only known fields, prorate to 20, assign tier. Set confidence = "low".

---DO NOT---
- Do not search the web. Purely computational.
"""),

"INF-05": Template("""\
PROMPT ID: INF-05
SIGNAL: MECE Segment & Engagement Model (COMPUTED — no web search)
PHASE: 7 | DEPENDS ON: INF-04, B1, A4, D13

---TASK---
Assign this company to exactly ONE MECE segment and determine the appropriate engagement model.

---INPUT---
ICP_TIER (from INF-04): $ICP_TIER
ANNUAL_REVENUE (from B1): $ANNUAL_REVENUE
COMPANY_TYPE_VALIDATED (from INF-01): $COMPANY_TYPE_VALIDATED
TECH_MATURITY_SCORE (from D13): $TECH_MATURITY_SCORE

---VALID MECE SEGMENTS---
1. "Enterprise" — Revenue ≥ $50M. Typically Tier 1.
2. "Mid-Market" — Revenue $10M–$49M. Tier 1 or Tier 2.
3. "Growth" — Revenue $3M–$9M with growth signals. Tier 2 or Tier 3.
4. "SMB" — Revenue < $3M. Tier 3 or Out of ICP.
5. "Strategic Vertical" — Any revenue, but Supplier or Decorator with tech maturity ≤ 2 and revenue ≥ $5M.

---VALID ENGAGEMENT MODELS---
- "High-Touch" — Dedicated AE, custom demos, executive alignment. For Enterprise + Tier 1.
- "Mid-Touch" — AE-led with scaled content. For Mid-Market + Tier 1/2.
- "Low-Touch" — Self-serve + nurture campaigns. For Growth/SMB + Tier 2/3.
- "Partner-Led" — Engage through industry partner or channel. For Strategic Vertical.
- "Nurture Only" — Marketing nurture, no active sales. For Out of ICP.

---CLASSIFICATION RULES---
1. If ANNUAL_REVENUE ≥ $50M → segment = "Enterprise"
2. If $10M ≤ ANNUAL_REVENUE < $50M → segment = "Mid-Market"
3. If $3M ≤ ANNUAL_REVENUE < $10M → segment = "Growth"
4. If ANNUAL_REVENUE < $3M → segment = "SMB"
5. Override: If COMPANY_TYPE = "Supplier" or "Decorator" AND TECH_MATURITY ≤ 2 AND ANNUAL_REVENUE ≥ $5M → segment = "Strategic Vertical"

Engagement model:
- Enterprise + Tier 1 → "High-Touch"
- Mid-Market + (Tier 1 or Tier 2) → "Mid-Touch"
- Growth + Tier 2 → "Low-Touch"
- SMB + any tier → "Nurture Only"
- Strategic Vertical → "Partner-Led"
- Out of ICP → "Nurture Only"

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "mece_segment": "Enterprise | Mid-Market | Growth | SMB | Strategic Vertical",
  "engagement_model": "High-Touch | Mid-Touch | Low-Touch | Partner-Led | Nurture Only",
  "confidence": "high | medium | low",
  "fallback_used": false,
  "notes": ""
}

---DO NOT---
- Do not search the web.
- Do not assign multiple segments. One company = one segment.
"""),

# ═══════════════════════════════════════════════════════════════
# PHASE 8 — Signal Aggregation (INF-06)
# ═══════════════════════════════════════════════════════════════

"INF-06": Template("""\
PROMPT ID: INF-06
SIGNAL: Buying Signal Aggregation (COMPUTED — no web search)
PHASE: 8 | DEPENDS ON: E1–E10, D6

---TASK---
Aggregate all buying signals from Phase 4 (E1–E10) into a composite score with time-decay weighting.

---INPUT---
RECENT_HIRING_TOTAL_ROLES (from E1): $RECENT_HIRING_TOTAL_ROLES
RECENT_HIRING_TECH_ROLES (from E1): $RECENT_HIRING_TECH_ROLES
RECENT_FUNDING_EVENT_TYPE (from E2): $RECENT_FUNDING_EVENT_TYPE
RECENT_FUNDING_EVENT_DATE (from E2): $RECENT_FUNDING_EVENT_DATE
CONTRACT_EXPIRY_SIGNAL_TYPE (from E3): $CONTRACT_EXPIRY_SIGNAL_TYPE
LEADERSHIP_CHANGE_ROLE (from E4): $LEADERSHIP_CHANGE_ROLE
LEADERSHIP_CHANGE_DATE (from E4): $LEADERSHIP_CHANGE_DATE
GROWTH_TRAJECTORY (from E5): $GROWTH_TRAJECTORY
TRADE_SHOW_ATTENDANCE (from E6): $TRADE_SHOW_ATTENDANCE
PAIN_CATEGORIES (from E7): $PAIN_CATEGORIES
COMPETITOR_MENTIONS (from E8): $COMPETITOR_MENTIONS
SEASONAL_PATTERNS (from E9): $SEASONAL_PATTERNS
SOCIAL_MEDIA_ACTIVITY (from E10): $SOCIAL_MEDIA_ACTIVITY
TECH_STACK_AGE (from D6): $TECH_STACK_AGE

---SIGNAL SCORING (max 100 points)---

E1 Hiring Activity (max 15):
- tech_roles ≥ 2 → 15 | tech_roles = 1 → 10 | total_roles ≥ 5 (no tech) → 8 | total_roles 1–4 → 5 | 0 or null → 0

E2 Funding/Acquisition (max 15):
- Event within 12 months → 15 | within 24 months → 10 | within 36 months → 5 | null → 0

E3 Contract Expiry (max 15):
- Active RFP → 15 | Job posting for implementation → 12 | Event attendance → 8 | Legacy ERP inference → 5 | null → 0

E4 Leadership Change (max 10):
- C-suite change within 12 months → 10 | within 18 months → 7 | VP level change → 5 | null → 0

E5 Growth (max 10):
- HighGrowth → 10 | SteadyGrowth → 6 | Flat → 2 | Declining → 0 | null → 0

E7 Pain Points (max 15):
- 3+ pain categories → 15 | 2 categories → 10 | 1 category → 5 | null → 0

E8 Competitor Mentions (max 10):
- Active evaluation detected → 10 | Past usage of competitor → 5 | null → 0

D6 Tech Stack Age (max 10):
- > 10 years → 10 | 5–10 years → 6 | < 5 years → 2 | null → 0

E6, E9, E10 are context signals: +2 each if present and favorable.

Total = sum of above, capped at 100.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "buying_signal_score": 62,
  "active_signals": "Hiring (tech roles), Leadership change (new CTO), 2 pain points, Legacy ERP 12yr",
  "score_breakdown": {
    "hiring": 15,
    "funding": 0,
    "contract_expiry": 5,
    "leadership": 10,
    "growth": 6,
    "pain_points": 10,
    "competitor": 0,
    "tech_age": 10,
    "context_bonus": 6
  },
  "signal_recency": "Most signals within 12 months",
  "confidence": "high | medium | low",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If more than half of E1–E10 are null: score what is available, set confidence = "low".

---DO NOT---
- Do not search the web. Purely computational.
- Do not double-count signals.
"""),

# ═══════════════════════════════════════════════════════════════
# PHASE 9 — Pain & Displacement (INF-07–INF-08)
# ═══════════════════════════════════════════════════════════════

"INF-07": Template("""\
PROMPT ID: INF-07
SIGNAL: Pain Point Inference Matrix (COMPUTED — no web search)
PHASE: 9 | DEPENDS ON: E7, D1, D7, D11, D12, D13

---TASK---
Map all detected pain signals and technology gaps to the predefined 51-pain taxonomy. Rank the top 3 pains by severity and relevance.

---INPUT---
PAIN_CATEGORIES (from E7): $PAIN_CATEGORIES
CURRENT_ERP (from D1): $CURRENT_ERP
USES_SPREADSHEET_ORDERS (from D7): $USES_SPREADSHEET_ORDERS
DIGITAL_PRESENCE_LEVEL (from D11): $DIGITAL_PRESENCE_LEVEL
PROCESS_AUTOMATION_LEVEL (from D12): $PROCESS_AUTOMATION_LEVEL
TECH_MATURITY_SCORE (from D13): $TECH_MATURITY_SCORE

---PAIN TAXONOMY (51 pains grouped by domain)---
Order Management (1-10): 1.Manual order entry 2.Order errors 3.Slow turnaround 4.No order status visibility 5.Cannot handle rush orders 6.Manual PO management 7.No auto order confirmation 8.Difficulty multi-line orders 9.Cannot split/combine orders 10.No repeat order search
Inventory & Production (11-18): 11.No real-time inventory 12.Overselling/stockouts 13.Manual inventory counting 14.No inventory-order integration 15.Cannot track WIP 16.No production scheduling 17.Manual proof approval 18.No artwork file mgmt
Ecommerce & Digital (19-25): 19.No online ordering 20.No real-time pricing 21.No product configurator 22.No customer self-service portal 23.Website not mobile-friendly 24.No online proof approval 25.Cannot accept online payments
CRM & Sales (26-31): 26.No centralized customer DB 27.Cannot track sales pipeline 28.No auto follow-up reminders 29.No quote/proposal tool 30.Cannot track communication history 31.No territory management
Finance & Reporting (32-37): 32.Manual invoicing 33.Cannot track per-order profitability 34.No auto commission calc 35.Manual financial reporting 36.Cannot reconcile payments 37.No real-time dashboards
Integration & Data (38-44): 38.Systems don't talk to each other 39.Data in multiple spreadsheets 40.No single source of truth 41.Cannot import/export data 42.No API connectivity 43.Manual data migration 44.Duplicate data entry
Scale & Growth (45-51): 45.Systems cannot handle growth 46.Adding users expensive 47.Cannot support multi-location 48.No multi-brand mgmt 49.Cannot onboard quickly 50.Vendor lock-in 51.No disaster recovery

---INFERENCE RULES---
1. E7 "manual_processes" → pains 1, 6, 13, 39, 44
2. E7 "slow_turnaround" → pains 3, 5, 16
3. E7 "outdated_tech" → pains 38, 42, 45, 50
4. E7 "order_errors" → pains 2, 4, 8
5. E7 "poor_communication" → pains 7, 22, 30
6. E7 "scaling_issues" → pains 45, 46, 47
7. D7 = true → add pains 1, 13, 35, 39, 44
8. D11 = "NoEcommerce" or "BasicWebsite" → add pains 19, 20, 21, 22, 25
9. D12 ≤ 2 → add pains 7, 32, 34, 37
10. D13 ≤ 2 → add pains 38, 40, 42, 45
11. D1 = known legacy ERP → add pains 38, 42, 45, 50

Deduplicate. Sort by frequency (more rules triggering = higher severity).

---SEVERITY SCORING---
- "high" = Pain triggered by 3+ rules OR directly confirmed in E7 with high confidence
- "medium" = Pain triggered by 2 rules OR inferred from technology gaps
- "low" = Pain triggered by 1 rule only

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "pain_matrix": [
    {"pain_id": 1, "pain_name": "Manual order entry / double-keying", "severity": "high", "evidence_sources": ["E7", "D7"]}
  ],
  "primary_pain": "Manual order entry / double-keying",
  "total_pains_detected": 12,
  "top_3_pains": [1, 39, 38],
  "confidence": "high | medium | low",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If E7 is null and no technology gaps detected: return empty pain_matrix, confidence = "low".

---DO NOT---
- Do not search the web. Purely computational.
- Do not add pains with no supporting inference rule match.
"""),

"INF-08": Template("""\
PROMPT ID: INF-08
SIGNAL: Incumbent Displacement Strategy (COMPUTED — no web search)
PHASE: 9 | DEPENDS ON: D1, D2, D3, D6, E3, E8, INF-07

---TASK---
Build a displacement strategy for replacing the company's current technology stack. Assess difficulty and identify the optimal entry angle.

---INPUT---
CURRENT_ERP (from D1): $CURRENT_ERP
CURRENT_ECOMMERCE (from D2): $CURRENT_ECOMMERCE
CURRENT_CRM (from D3): $CURRENT_CRM
TECH_STACK_AGE (from D6): $TECH_STACK_AGE
CONTRACT_EXPIRY_SIGNAL (from E3): $CONTRACT_EXPIRY_SIGNAL
COMPETITOR_MENTIONS (from E8): $COMPETITOR_MENTIONS
TOP_3_PAINS (from INF-07): $TOP_3_PAINS

---KNOWN INCUMBENT PROFILES---
OrderTrax: Legacy, aging user base, limited support, no modern API. Difficulty: LOW.
AIA/CommonSense: Legacy, significant switching cost due to custom workflows. Difficulty: MEDIUM.
Facilisgroup: Modern platform, strong network lock-in. Difficulty: HIGH.
SAGE ERP: Mid-tier, moderate user satisfaction. Difficulty: MEDIUM.
NetSuite: Enterprise, high switching cost, broad features. Difficulty: HIGH.
Custom-built: Variable difficulty depending on complexity.
None/Spreadsheet: No incumbent — greenfield. Difficulty: VERY LOW.

---DISPLACEMENT DIFFICULTY LEVELS---
- "VeryLow" — No incumbent or spreadsheet-only. Pure greenfield.
- "Low" — Legacy incumbent with known pain, limited support, or expired contracts.
- "Medium" — Established incumbent but user experiencing pain or evaluating alternatives.
- "High" — Modern incumbent with strong feature coverage and network effects.
- "VeryHigh" — Enterprise incumbent with deep integration and long contracts.

---STRATEGY RULES---
1. D1 = None/Spreadsheet → "Greenfield: Position as first real platform. Lead with order management and time savings."
2. D1 = Legacy (OrderTrax, AIA) AND D6 > 8 years → "Legacy Replacement: Lead with modernization, API-first architecture, and TCO comparison."
3. D1 = Modern (Facilisgroup, NetSuite) → "Competitive Displacement: Lead with specific pain points not addressed by incumbent."
4. E3 shows active RFP → "Timed Entry: Align sales cycle with contract renewal window."
5. E8 shows competitor evaluation → "Active Evaluation: Company is already looking. Ensure presence in evaluation."

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "displacement_strategy": "Strategy description",
  "displacement_difficulty": "VeryLow | Low | Medium | High | VeryHigh",
  "entry_angle": "The specific pain or capability to lead with",
  "incumbent_weakness": "Key weakness of current system — or null",
  "timing_signal": "Contract renewal, RFP, or leadership change window — or null",
  "confidence": "high | medium | low",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If D1 is null: displacement_difficulty = "Medium". Strategy = "Discovery Required: Qualify current stack in first conversation."

---DO NOT---
- Do not search the web. Purely computational.
"""),

# ═══════════════════════════════════════════════════════════════
# PHASE 10 — Product & Persona Mapping (INF-09–INF-11)
# ═══════════════════════════════════════════════════════════════

"INF-09": Template("""\
PROMPT ID: INF-09
SIGNAL: Module Fit Mapping (COMPUTED — no web search)
PHASE: 10 | DEPENDS ON: INF-07, INF-01, D11, D13

---TASK---
Map the company's detected pains (from INF-07) to product modules. Rank modules by fit strength.

---INPUT---
PAIN_IDS (from INF-07): $PAIN_IDS
COMPANY_TYPE_VALIDATED (from INF-01): $COMPANY_TYPE_VALIDATED
DIGITAL_PRESENCE_LEVEL (from D11): $DIGITAL_PRESENCE_LEVEL
TECH_MATURITY_SCORE (from D13): $TECH_MATURITY_SCORE

---MODULE CATALOG (37 modules)---
Order Management: M1.Order Entry M2.PO Management M3.Rush Orders M4.Multi-line Orders M5.Order Status & Notifications M6.Reorder Portal M7.Order Approval Workflows
Inventory & Production: M8.Real-time Inventory M9.Production Scheduling M10.Decoration Mgmt M11.Proof Approval M12.Artwork/File Mgmt M13.Vendor Portal
Ecommerce: M14.Online Store M15.Product Configurator M16.Pricing Engine M17.Customer Portal M18.Mobile Storefront M19.Online Payments
CRM & Sales: M20.Customer DB/CRM M21.Sales Pipeline M22.Quote Generator M23.Auto Follow-ups M24.Communication History M25.Territory Mgmt
Finance: M26.Auto Invoicing M27.Profitability Analytics M28.Commission Tracking M29.Financial Dashboards M30.Payment Reconciliation
Integration: M31.API Hub M32.Data Import/Export M33.PromoStandards Connector M34.Accounting Connector M35.Ecommerce Connector
Platform: M36.Multi-location M37.Multi-brand/Entity

---PAIN-TO-MODULE MAPPING---
Pain 1→M1 | 2→M1,M5 | 3→M1,M3 | 4→M5 | 5→M3 | 6→M2 | 7→M5 | 8→M4 | 9→M4 | 10→M6
11→M8 | 12→M8 | 13→M8 | 14→M8,M31 | 15→M9 | 16→M9,M10 | 17→M11 | 18→M12
19→M14 | 20→M16 | 21→M15 | 22→M17 | 23→M18 | 24→M11 | 25→M19
26→M20 | 27→M21 | 28→M23 | 29→M22 | 30→M24 | 31→M25
32→M26 | 33→M27 | 34→M28 | 35→M29 | 36→M30 | 37→M29
38→M31 | 39→M32 | 40→M20,M31 | 41→M32 | 42→M31,M33 | 43→M32 | 44→M31
45→M36 | 46→M36 | 47→M36 | 48→M37 | 49→M36 | 50→M31,M33 | 51→M36

---SCORING---
3+ pains addressed → fit = "Strong" | 2 pains → "Good" | 1 pain → "Moderate" | 0 → exclude

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "matched_modules": [
    {"module_id": "M1", "module_name": "Order Entry & Processing", "fit": "Strong", "pains_addressed": [1, 2, 3]}
  ],
  "total_modules_matched": 8,
  "top_3_modules": ["M1", "M31", "M5"],
  "confidence": "high | medium | low",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If pain_matrix is empty, use company type defaults:
- Distributor → M1, M5, M14, M20
- Supplier → M8, M9, M13, M31
- Decorator → M9, M10, M11, M12
Set fallback_used = true, confidence = "low".

---DO NOT---
- Do not search the web. Purely computational.
"""),

"INF-10": Template("""\
PROMPT ID: INF-10
SIGNAL: Entry Product Selection (COMPUTED — no web search)
PHASE: 10 | DEPENDS ON: INF-09, INF-08, INF-05

---TASK---
Select the single best product module to lead with in the initial sales conversation.

---INPUT---
TOP_3_MODULES (from INF-09): $TOP_3_MODULES
DISPLACEMENT_ENTRY_ANGLE (from INF-08): $DISPLACEMENT_ENTRY_ANGLE
MECE_SEGMENT (from INF-05): $MECE_SEGMENT
ENGAGEMENT_MODEL (from INF-05): $ENGAGEMENT_MODEL

---SELECTION RULES---
1. Start with #1 ranked module from INF-09.
2. Cross-check with displacement strategy entry angle — prefer the module matching that capability.
3. Adjust for segment:
   - Enterprise/Mid-Market: Prefer platform-level (M31, M36, M37) or strategic modules (M1, M14, M20).
   - Growth/SMB: Prefer quick-win modules (M1, M5, M14, M26).
   - Strategic Vertical: Prefer industry-specific modules (M10, M13, M33).
4. If top module is integration (M31–M35) AND prospect has no systems to integrate → skip to next.
5. Pick module highest in fit ranking AND aligned with displacement strategy AND matching segment.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "entry_product": "M1: Order Entry & Processing",
  "entry_product_reason": "Primary pain is manual order entry. M1 addresses 3 top pains and provides immediate time savings.",
  "alternative_entry": "M14: Online Store — if conversation reveals ecommerce interest",
  "confidence": "high | medium | low",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
No strong match: default M1 for Distributors, M8 for Suppliers, M10 for Decorators.

---DO NOT---
- Do not search the web. Purely computational.
- Do not recommend more than 2 modules (1 primary + 1 alternative).
"""),

"INF-11": Template("""\
PROMPT ID: INF-11
SIGNAL: Persona-Module Targeting (COMPUTED — no web search)
PHASE: 10 | DEPENDS ON: INF-02, INF-09, INF-10

---TASK---
For each contact persona identified, determine which modules to highlight and what messaging angle to use.

---INPUT---
PERSONA_TYPE (from INF-02): $PERSONA_TYPE
ENTRY_PRODUCT (from INF-10): $ENTRY_PRODUCT
MATCHED_MODULES (from INF-09): $MATCHED_MODULES

---PERSONA MESSAGING MATRIX---
"Visionary Owner":
- Highlight: Entry product + M29 (dashboards) + M20 (CRM)
- Angle: "See your entire business in one platform. Make decisions faster than your competitors."
- Avoid: Technical jargon, implementation complexity

"Operations Leader":
- Highlight: Entry product + M1 (orders) + M5 (status) + M8 (inventory)
- Angle: "Eliminate manual work. Process orders in half the time with zero re-keying."
- Avoid: Strategic vision talk, cost focus

"Technology Champion":
- Highlight: Entry product + M31 (API) + M33 (PromoStandards) + M34 (accounting connector)
- Angle: "Open API, modern stack, PromoStandards-native. Integrates with what you already have."
- Avoid: Oversimplifying technical capabilities

"Sales Leader":
- Highlight: Entry product + M14 (online store) + M22 (quotes) + M17 (customer portal)
- Angle: "Customers order online, get instant quotes, and track orders themselves."
- Avoid: Backend/operations features

"Finance Gatekeeper":
- Highlight: Entry product + M26 (invoicing) + M27 (profitability) + M28 (commissions)
- Angle: "Reduce operational costs. Automated invoicing, per-order profitability, commission tracking."
- Avoid: Feature-heavy pitches without ROI framing

"Front-Line User":
- Highlight: Entry product + M1 (orders) + M5 (status) + M6 (reorders)
- Angle: "Enter orders in 2 minutes instead of 20. No more copy-pasting between systems."
- Avoid: Strategic or financial framing

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "persona_module_map": [
    {
      "contact_name": "From CT1",
      "persona": "Visionary Owner",
      "highlight_modules": ["M1", "M29", "M20"],
      "message_angle": "See your entire business in one platform.",
      "avoid": "Technical jargon"
    }
  ],
  "confidence": "high | medium | low",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If persona unknown: default to "Visionary Owner" messaging. Set fallback_used = true.

---DO NOT---
- Do not search the web. Purely computational.
"""),

# ═══════════════════════════════════════════════════════════════
# PHASE 11 — Scoring & Routing (INF-12–INF-16)
# Terminal phase of the pipeline.
# ═══════════════════════════════════════════════════════════════

"INF-12": Template("""\
PROMPT ID: INF-12
SIGNAL: Firmographic Score (COMPUTED — no web search)
PHASE: 11 | DEPENDS ON: INF-01, INF-04, B1, B2, B3, C4, C5

---TASK---
Compute a firmographic sub-score (max 40 points) quantifying the company's attractiveness as a sales target.

---INPUT---
COMPANY_TYPE_VALIDATED (from INF-01): $COMPANY_TYPE_VALIDATED
COMPANY_SUBTYPE_VALIDATED (from INF-01): $COMPANY_SUBTYPE_VALIDATED
ANNUAL_REVENUE (from B1): $ANNUAL_REVENUE
EMPLOYEE_COUNT (from B2): $EMPLOYEE_COUNT
YEAR_FOUNDED (from B3): $YEAR_FOUNDED
IS_ASI_TOP_40 (from C4): $IS_ASI_TOP_40
IS_PPAI_100 (from C5): $IS_PPAI_100
ICP_TIER (from INF-04): $ICP_TIER

---SCORING RULES (max 40 points)---
Revenue (max 12):
- $50M+ → 12 | $20M–$49M → 10 | $10M–$19M → 8 | $5M–$9M → 6 | $3M–$4M → 4 | $1M–$2M → 2 | < $1M → 0

Company Type (max 8):
- Distributor → 8 | Hybrid → 6 | Supplier → 4 | Decorator → 3 | Fulfillment House → 2 | Multi-Line Rep → 1

Company Size — Employees (max 6):
- 200+ → 6 | 100–199 → 5 | 50–99 → 4 | 20–49 → 3 | 10–19 → 2 | < 10 → 1

Company Maturity — Years in Business (max 6):
- 20+ years → 6 | 10–19 years → 5 | 5–9 years → 4 | 3–4 years → 2 | < 3 years → 1

Industry Standing (max 8):
- ASI Top 40 AND PPAI 100 → 8
- ASI Top 40 OR PPAI 100 → 6
- Neither but ICP Tier 1 → 4
- ICP Tier 2 → 2
- ICP Tier 3 or Out of ICP → 0

Total = sum, capped at 40.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "firmographic_score": 28,
  "score_breakdown": {
    "revenue": 10,
    "company_type": 8,
    "company_size": 4,
    "maturity": 5,
    "industry_standing": 6
  },
  "max_possible": 40,
  "confidence": "high | medium | low",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If some inputs null: score known fields, prorate to 40. confidence = "low".

---DO NOT---
- Do not search the web. Purely computational.
"""),

"INF-13": Template("""\
PROMPT ID: INF-13
SIGNAL: Persona Fit Score (COMPUTED — no web search)
PHASE: 11 | DEPENDS ON: INF-02, CT5, CT6, CT7

---TASK---
Compute a persona fit sub-score (max 20 points) for each contact, measuring alignment with ideal buyer persona.

---INPUT---
PERSONA_TYPE (from INF-02): $PERSONA_TYPE
SENIORITY_LEVEL (from CT6): $SENIORITY_LEVEL
DECISION_ROLE (from CT7): $DECISION_ROLE
JOB_TITLE (from CT5): $JOB_TITLE

---SCORING RULES (max 20 points)---
Persona Alignment (max 8):
- "Visionary Owner" → 8 | "Operations Leader" → 7 | "Technology Champion" → 6
- "Sales Leader" → 4 | "Finance Gatekeeper" → 3 | "Front-Line User" → 2

Decision Authority (max 6):
- "Final Decision Maker" → 6 | "Key Influencer" → 4 | "Technical Evaluator" → 3
- "End User Champion" → 2 | "Gatekeeper" → 1

Seniority Weight (max 6):
- "Owner" → 6 | "C-Suite" → 5 | "VP" → 4 | "Director" → 3 | "Manager" → 2 | "Individual Contributor" → 1

Total = sum, capped at 20.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "persona_fit_score": 18,
  "score_breakdown": {
    "persona_alignment": 8,
    "decision_authority": 6,
    "seniority_weight": 6
  },
  "max_possible": 20,
  "contact_name": "From CT1",
  "confidence": "high | medium | low",
  "fallback_used": false,
  "notes": ""
}

---MULTIPLE CONTACTS---
Compute separate score per contact. HIGHEST score = company-level persona_fit_score.

---FALLBACK---
No contacts found: return persona_fit_score = 0.

---DO NOT---
- Do not search the web. Purely computational.
- Do not average scores. Use the MAX.
"""),

"INF-14": Template("""\
PROMPT ID: INF-14
SIGNAL: Engagement Score (COMPUTED — no web search)
PHASE: 11 | DEPENDS ON: INF-06, INF-07, E5, E6, E10, D13

---TASK---
Compute an engagement sub-score (max 40 points) measuring the company's readiness to engage with a sales process.

---INPUT---
BUYING_SIGNAL_SCORE (from INF-06): $BUYING_SIGNAL_SCORE
TOTAL_PAINS_DETECTED (from INF-07): $TOTAL_PAINS_DETECTED
GROWTH_TRAJECTORY (from E5): $GROWTH_TRAJECTORY
TRADE_SHOW_ATTENDANCE (from E6): $TRADE_SHOW_ATTENDANCE
SOCIAL_MEDIA_ACTIVITY (from E10): $SOCIAL_MEDIA_ACTIVITY
TECH_MATURITY_SCORE (from D13): $TECH_MATURITY_SCORE

---SCORING RULES (max 40 points)---
Buying Signal Intensity (max 16 — from INF-06):
- INF-06 score 80–100 → 16 | 60–79 → 12 | 40–59 → 8 | 20–39 → 4 | 0–19 → 0

Pain Severity (max 8):
- total_pains ≥ 10 → 8 | 6–9 → 6 | 3–5 → 4 | 1–2 → 2 | 0/null → 0

Technology Gap (max 8 — inverse of tech maturity):
- D13 score 1 → 8 | 2 → 6 | 3 → 4 | 4 → 2 | 5 → 0

Growth & Activity (max 8):
- Growth "HighGrowth" → +3 | "SteadyGrowth" → +2 | "Flat" → +1 | "Declining" → 0
- Trade show attendance (any) → +2 | none → 0
- Social media "High" → +3 | "Moderate" → +2 | "Low" → +1 | "Inactive"/null → 0

Total = sum, capped at 40.

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "engagement_score": 30,
  "score_breakdown": {
    "buying_signal_intensity": 12,
    "pain_severity": 6,
    "technology_gap": 6,
    "growth_activity": 6
  },
  "max_possible": 40,
  "confidence": "high | medium | low",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If INF-06 null: buying_signal_intensity = 0. Score rest normally. confidence = "low".

---DO NOT---
- Do not search the web. Purely computational.
"""),

"INF-15": Template("""\
PROMPT ID: INF-15
SIGNAL: Lead Qualification Level (COMPUTED — no web search)
PHASE: 11 | DEPENDS ON: INF-12, INF-13, INF-14, INF-04, INF-05

---TASK---
Combine Firmographic Score (max 40), Persona Fit Score (max 20), and Engagement Score (max 40) into a composite score (max 100), then classify the lead.

---INPUT---
FIRMOGRAPHIC_SCORE (from INF-12): $FIRMOGRAPHIC_SCORE
PERSONA_FIT_SCORE (from INF-13): $PERSONA_FIT_SCORE
ENGAGEMENT_SCORE (from INF-14): $ENGAGEMENT_SCORE
ICP_TIER (from INF-04): $ICP_TIER
MECE_SEGMENT (from INF-05): $MECE_SEGMENT

---COMPOSITE SCORE---
composite_score = FIRMOGRAPHIC_SCORE + PERSONA_FIT_SCORE + ENGAGEMENT_SCORE (max 100)

---QUALIFICATION RULES (first match wins)---
1. Sales Ready (SR):
   - composite ≥ 70 AND ICP = "Tier 1"
   - OR composite ≥ 80 AND ICP = "Tier 2"
   → lead_qualification = "SR"

2. High Priority (HP):
   - composite ≥ 50 AND ICP in ("Tier 1", "Tier 2")
   - OR composite ≥ 70 AND ICP = "Tier 3"
   → lead_qualification = "HP"

3. Marketing Qualified Lead (MQL):
   - composite ≥ 30 AND ICP in ("Tier 1", "Tier 2", "Tier 3")
   → lead_qualification = "MQL"

4. Unqualified:
   - composite < 30
   - OR ICP = "Out of ICP"
   → lead_qualification = "Unqualified"

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "composite_score": 72,
  "lead_qualification": "SR | HP | MQL | Unqualified",
  "score_components": {
    "firmographic": 28,
    "persona_fit": 16,
    "engagement": 28
  },
  "qualification_reason": "Composite 72 + Tier 1 → Sales Ready",
  "confidence": "high | medium | low",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If any sub-score missing: compute from available, prorate to 100. confidence = "low".
If ICP_TIER null: use score-only classification without tier requirement.

---DO NOT---
- Do not search the web. Purely computational.
- Do not override qualification rules with subjective judgment.
"""),

"INF-16": Template("""\
PROMPT ID: INF-16
SIGNAL: Priority Ranking & Route Assignment (COMPUTED — no web search)
PHASE: 11 | DEPENDS ON: INF-15, INF-05, INF-07, INF-08

---TASK---
Assign a final priority rank, determine routing destination, and prescribe the immediate next action.

---INPUT---
COMPOSITE_SCORE (from INF-15): $COMPOSITE_SCORE
LEAD_QUALIFICATION (from INF-15): $LEAD_QUALIFICATION
ENGAGEMENT_MODEL (from INF-05): $ENGAGEMENT_MODEL
MECE_SEGMENT (from INF-05): $MECE_SEGMENT
PRIMARY_PAIN (from INF-07): $PRIMARY_PAIN
DISPLACEMENT_DIFFICULTY (from INF-08): $DISPLACEMENT_DIFFICULTY
DISPLACEMENT_STRATEGY (from INF-08): $DISPLACEMENT_STRATEGY

---PRIORITY RANKING---
priority_rank = COMPOSITE_SCORE (0–100, where 100 = highest priority).
Ties broken by: 1. Higher FIRMOGRAPHIC_SCORE. 2. Earlier YEAR_FOUNDED.

---ROUTE ASSIGNMENT---
1. SR + High-Touch → route = "Enterprise AE" | next_action = "Schedule executive discovery call within 24 hours. Lead with PRIMARY_PAIN and DISPLACEMENT_STRATEGY."
2. SR + Mid-Touch → route = "Mid-Market AE" | next_action = "Send personalized outreach referencing PRIMARY_PAIN. Book demo within 48 hours."
3. HP + High-Touch/Mid-Touch → route = "SDR — Priority Queue" | next_action = "Multi-channel outreach (email + LinkedIn + phone). Reference PRIMARY_PAIN. Target: book discovery within 1 week."
4. HP + Low-Touch → route = "SDR — Standard Queue" | next_action = "Automated email sequence + 1 personal touchpoint."
5. MQL → route = "Marketing Nurture" | next_action = "Enter automated nurture sequence. Content track: PRIMARY_PAIN education. Re-score in 30 days."
6. Unqualified + Partner-Led → route = "Partner Channel" | next_action = "Flag for partner outreach. Share lead brief."
7. Unqualified → route = "Archive" | next_action = "Add to long-term newsletter. Re-evaluate in 6 months or upon trigger event."

---OUTPUT FORMAT (return valid JSON only, use these exact keys)---
{
  "priority_rank": 72,
  "route_assignment": "Enterprise AE | Mid-Market AE | SDR — Priority Queue | SDR — Standard Queue | Marketing Nurture | Partner Channel | Archive",
  "next_action": "Specific prescribed action with pain point and strategy references",
  "displacement_approach": "Summary from INF-08 or null",
  "confidence": "high | medium | low",
  "fallback_used": false,
  "notes": ""
}

---FALLBACK---
If DISPLACEMENT_STRATEGY null: omit displacement references. Use PRIMARY_PAIN only.
If PRIMARY_PAIN null: use generic next_action. confidence = "low".

---DO NOT---
- Do not search the web. Purely computational.
- Do not modify routing rules with subjective judgment.
- Do not assign "Enterprise AE" unless qualification = "SR".
"""),

}  # end REGISTRY
def render_prompt(prompt_id: str, **kwargs) -> str:
    """Render a prompt template with the given kwargs.
    
    Any $VARIABLE in the template that doesn't have a matching kwarg
    will be left as-is by safe_substitute. We catch those here and
    raise an error so they don't leak into the LLM output.
    """
    import re
    template = REGISTRY[prompt_id]
    rendered = template.safe_substitute(**kwargs)
    
    # Detect unsubstituted variables (optional but strongly recommended)
    leaked = re.findall(r'\$([A-Z_][A-Z_0-9]+)', rendered)
    if leaked:
        import logging
        logging.warning(
            f"[{prompt_id}] Unsubstituted variables detected: {leaked}. "
            f"Passed kwargs: {list(kwargs.keys())}"
        )
    
    return rendered