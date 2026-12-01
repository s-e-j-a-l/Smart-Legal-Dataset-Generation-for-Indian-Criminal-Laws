"""
BSA <-> IEA (Indian Evidence Act, 1872) Mapping Scraper
============================================================
Source: https://bnblegal.com/article/comparison-of-bharatiya-sakshya-adhiniyam-bsa-2023-vs-indian-evidence-act-iea-1972/

Same site and table-based extraction approach that worked for the
BNS<->IPC and BNSS<->CrPC mappings — verified directly by fetching this
page before writing the script. Genuine HTML <table> with 4 columns:
BSA Section | IEA Section | Subject | Comparison.

PATTERNS SPECIFIC TO THIS TABLE
------------------------------------
  - Combined entries like "132(1) and 131(2)" or "146(2) and 146(3)"
    (one BSA provision assembled from two IEA sub-clauses) — the
    section-number pattern allows for this "X and Y" chaining.
  - Rows where the BSA column says "Removed in BSA" (an IEA provision
    with no BSA successor at all) are correctly skipped — there's no
    BSA section for such a row to annotate.
  - Rows where the IEA column says "New" or "Newly added" (a BSA
    provision with no IEA ancestor) ARE kept, with ieach_section
    normalized to "-".

OUTPUT COLUMNS
----------------
  bsa_section       e.g. "63", "132(1) and 131(2)"
  bsa_section_base  e.g. "63", "132"        (for joining to your main dataset —
                                             for combined entries, the base of
                                             the FIRST number is used)
  iea_section       corresponding IEA section(s), or "-" if newly added
  subject           short description
  comparison_notes  what changed vs IEA (or "No change")

USAGE
-------
  python scrape_evidence_mapping.py
"""

import argparse
import csv
import json
import re

import requests
from bs4 import BeautifulSoup

URL = "https://bnblegal.com/article/comparison-of-bharatiya-sakshya-adhiniyam-bsa-2023-vs-indian-evidence-act-iea-1972/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
}

# Allows "X(a)(b)" nesting, AND "X(a) and Y(b)" chaining for combined entries.
_UNIT = r'\d{1,3}(?:\([0-9a-zA-Z]{1,4}\))?(?:\([0-9a-zA-Z]{1,4}\))?'
BSA_SEC_FULL = re.compile(rf'^{_UNIT}(?:\s+and\s+{_UNIT})?\.?$', re.IGNORECASE)


def base_section(bsa_sec: str) -> str:
    m = re.match(r"^(\d+)", bsa_sec.strip())
    return m.group(1) if m else bsa_sec.strip()


def normalize_dash(text: str) -> str:
    text = text.strip()
    if not text or text.lower() in ("new", "newly added", "–", "—", "-"):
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
            if not BSA_SEC_FULL.match(first):
                continue  # header row, "Removed in BSA" row, or unrelated row

            if len(texts) >= 4:
                bsa_sec, iea_sec, subject, notes = texts[0], texts[1], texts[2], " ".join(texts[3:])
            elif len(texts) == 3:
                bsa_sec, iea_sec, subject = texts
                notes = ""
            else:
                continue

            rows.append({
                "bsa_section": bsa_sec,
                "bsa_section_base": base_section(bsa_sec),
                "iea_section": normalize_dash(iea_sec),
                "subject": subject,
                "comparison_notes": notes,
            })

    print(f"Parsed {len(rows)} mapping rows.")
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="bsa_iea_mapping")
    args = parser.parse_args()

    rows = scrape()
    if not rows:
        print(">>> Got 0 rows — the page structure may have changed. "
              "Save the page HTML and send a snippet to fix the parser.")
        return

    fieldnames = ["bsa_section", "bsa_section_base", "iea_section", "subject", "comparison_notes"]
    with open(f"{args.out}.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    with open(f"{args.out}.json", "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)

    print(f"\nSaved {len(rows)} rows to {args.out}.csv / .json")

    blank_iea = sum(1 for r in rows if r["iea_section"] == "-")
    print(f"({blank_iea} rows have no IEA equivalent — newly added provisions in BSA)")


if __name__ == "__main__":
    main()
