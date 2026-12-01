"""
BNSS <-> CrPC Mapping Scraper
================================
Source: https://bnblegal.com/article/comparison-of-bharatiya-nyaya-suraksha-sanhita-bnss-2023-and-code-of-criminal-procedure-crpc1973/

Same site and same approach that worked for the BNS<->IPC mapping
(scrape_ipc_mapping.py), but this table is even more reliable: it's a
genuine HTML <table> with clean <td> cells (verified directly), so there's
no ambiguous text-splitting needed — each column (BNSS section, CrPC
section, subject, comparison) is already cleanly separated by the table
markup itself.

ONE STRUCTURAL DIFFERENCE FROM THE BNS/IPC TABLE
----------------------------------------------------
BNSS section numbers can nest three levels deep for definition sub-clauses
(e.g. "2(1)(a)" = Section 2, sub-section (1), clause (a)), one level
deeper than BNS ever needed. The section-number pattern below allows for
that.

OUTPUT COLUMNS
----------------
  bnss_section       e.g. "63", "2(1)(a)"
  bnss_section_base  e.g. "63", "2"        (for joining to your main dataset)
  crpc_section       corresponding CrPC section(s), or "-" if newly added
                     in BNSS with no CrPC equivalent
  subject            short description
  comparison_notes   what changed vs CrPC (or "No change")

USAGE
-------
  python scrape_crpc_mapping.py
"""

import argparse
import csv
import json
import re

import requests
from bs4 import BeautifulSoup

URL = "https://bnblegal.com/article/comparison-of-bharatiya-nyaya-suraksha-sanhita-bnss-2023-and-code-of-criminal-procedure-crpc1973/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
}

# Allows up to THREE nested parenthetical groups, e.g. "2(1)(a)" — one
# level deeper than the BNS<->IPC table ever needed.
BNSS_SEC_FULL = re.compile(
    r'^\d{1,3}(?:\s*\([0-9a-zA-Z]{1,4}\))?(?:\s*\([0-9a-zA-Z]{1,4}\))?(?:\s*\([0-9a-zA-Z]{1,4}\))?$'
)


def base_section(bnss_sec: str) -> str:
    m = re.match(r"^(\d+)", bnss_sec.strip())
    return m.group(1) if m else bnss_sec.strip()


def normalize_dash(text: str) -> str:
    """The site uses an en-dash (–) for 'no CrPC equivalent' — normalize
    to a plain hyphen so downstream code doesn't need to special-case
    unicode characters."""
    text = text.strip()
    if text in ("–", "—", "-", ""):
        return "-"
    return text


def scrape():
    print(f"Fetching {URL} ...")
    resp = requests.get(URL, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    print(f"Got {len(resp.text):,} bytes.")
    soup = BeautifulSoup(resp.text, "html.parser")

    rows = []
    tables = soup.find_all("table")
    print(f"Found {len(tables)} <table> element(s).")

    for table in tables:
        for tr in table.find_all("tr"):
            cells = tr.find_all(["td", "th"])
            if len(cells) < 3:
                continue
            texts = [c.get_text(separator=" ", strip=True) for c in cells]
            first = texts[0]
            if not BNSS_SEC_FULL.match(first):
                continue  # header row or unrelated row

            if len(texts) >= 4:
                bnss_sec, crpc_sec, subject, notes = texts[0], texts[1], texts[2], " ".join(texts[3:])
            elif len(texts) == 3:
                bnss_sec, crpc_sec, subject = texts
                notes = ""
            else:
                continue

            rows.append({
                "bnss_section": bnss_sec,
                "bnss_section_base": base_section(bnss_sec),
                "crpc_section": normalize_dash(crpc_sec),
                "subject": subject,
                "comparison_notes": notes,
            })

    print(f"Parsed {len(rows)} mapping rows.")
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="bnss_crpc_mapping")
    args = parser.parse_args()

    rows = scrape()
    if not rows:
        print(">>> Got 0 rows — the page structure may have changed. "
              "Save the page HTML and send a snippet to fix the parser.")
        return

    fieldnames = ["bnss_section", "bnss_section_base", "crpc_section", "subject", "comparison_notes"]
    with open(f"{args.out}.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    with open(f"{args.out}.json", "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)

    print(f"\nSaved {len(rows)} rows to {args.out}.csv / .json")

    blank_crpc = sum(1 for r in rows if r["crpc_section"] == "-")
    print(f"({blank_crpc} rows have no CrPC equivalent — newly added provisions in BNSS)")


if __name__ == "__main__":
    main()
