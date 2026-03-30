"""Push enrichment output (companies, contacts, eval report) to Notion databases.

Usage:
    # Push companies + contacts from CSV output
    python push_to_notion.py --companies output/companies.csv --contacts output/contacts.csv

    # Push eval report
    python push_to_notion.py --eval evals/eval_report.json

    # Push everything at once
    python push_to_notion.py --companies output/companies.csv --contacts output/contacts.csv --eval evals/eval_report.json

    # Auto-create databases under a Notion page (first run)
    python push_to_notion.py --create-dbs --parent-page <PAGE_ID> --companies output/companies.csv --contacts output/contacts.csv --eval evals/eval_report.json

Environment variables required in .env:
    NOTION_API_KEY          - Internal integration token
    NOTION_COMPANIES_DB_ID  - Target database for companies (or use --create-dbs)
    NOTION_CONTACTS_DB_ID   - Target database for contacts (or use --create-dbs)
    NOTION_EVAL_DB_ID       - Target database for eval results (or use --create-dbs)
"""

from dotenv import load_dotenv
load_dotenv()

import argparse
import csv
import json
import logging
import sys
from pathlib import Path

# Add promo_pipeline to path so we can import the tool
sys.path.insert(0, str(Path(__file__).resolve().parent / "promo_pipeline"))

from tools.notion import (
    create_database,
    push_companies,
    push_contacts,
    push_eval_report,
    COMPANIES_SCHEMA,
    CONTACTS_SCHEMA,
    EVAL_REPORT_SCHEMA,
)
from config import NOTION_COMPANIES_DB_ID, NOTION_CONTACTS_DB_ID, NOTION_EVAL_DB_ID, NOTION_PARENT_PAGE_ID

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)
log = logging.getLogger("push_to_notion")


def _read_csv(path: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Push enrichment results to Notion databases."
    )
    parser.add_argument("--companies", help="Path to companies.csv")
    parser.add_argument("--contacts", help="Path to contacts.csv")
    parser.add_argument("--eval", help="Path to eval_report.json")
    parser.add_argument(
        "--create-dbs",
        action="store_true",
        help="Auto-create Notion databases under --parent-page.",
    )
    parser.add_argument(
        "--parent-page",
        default=NOTION_PARENT_PAGE_ID,
        help="Notion page ID to create databases under (defaults to NOTION_PARENT_PAGE_ID env var).",
    )
    args = parser.parse_args()

    if not args.companies and not args.contacts and not args.eval:
        parser.print_help()
        print("\nError: provide at least one of --companies, --contacts, or --eval.")
        return 1

    # ── Auto-create databases if requested ──
    companies_db = NOTION_COMPANIES_DB_ID
    contacts_db = NOTION_CONTACTS_DB_ID
    eval_db = NOTION_EVAL_DB_ID

    if args.create_dbs:
        if not args.parent_page:
            print("Error: --create-dbs requires --parent-page <PAGE_ID>.")
            return 1
        page_id = args.parent_page
        if args.companies:
            log.info("Creating Companies database...")
            companies_db = create_database(page_id, "Enrichment — Companies", COMPANIES_SCHEMA)
            print(f"  Companies DB: {companies_db}")
            print(f"  Set NOTION_COMPANIES_DB_ID={companies_db} in .env to reuse")
        if args.contacts:
            log.info("Creating Contacts database...")
            contacts_db = create_database(page_id, "Enrichment — Contacts", CONTACTS_SCHEMA)
            print(f"  Contacts DB: {contacts_db}")
            print(f"  Set NOTION_CONTACTS_DB_ID={contacts_db} in .env to reuse")
        if args.eval:
            log.info("Creating Eval Report database...")
            eval_db = create_database(page_id, "Enrichment — Eval Report", EVAL_REPORT_SCHEMA)
            print(f"  Eval DB: {eval_db}")
            print(f"  Set NOTION_EVAL_DB_ID={eval_db} in .env to reuse")

    # ── Push data ──
    total = 0

    if args.companies:
        rows = _read_csv(args.companies)
        n = push_companies(rows, database_id=companies_db)
        print(f"Pushed {n}/{len(rows)} companies to Notion.")
        total += n

    if args.contacts:
        rows = _read_csv(args.contacts)
        n = push_contacts(rows, database_id=contacts_db)
        print(f"Pushed {n}/{len(rows)} contacts to Notion.")
        total += n

    if args.eval:
        n = push_eval_report(args.eval, database_id=eval_db)
        print(f"Pushed {n} eval rows to Notion.")
        total += n

    print(f"\nDone. Total rows pushed: {total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
