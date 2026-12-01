"""
BNS <-> IPC Mapping Scraper (v3 — real <table> extraction)
==============================================================
Source: https://bnblegal.com/article/comparison-of-bharatiya-nyaya-sanhita-bns-2023-and-indian-penal-code-ipc-1860/

v2 assumed the rows were <li> bullets — wrong. On a plain `requests` fetch
(no JS rendering), the page only has ~86 <li> elements, all of which are
navigation menu items, not table data. The actual comparison table is a
genuine HTML <table>, so this version extracts it directly via <tr>/<td>,
which is far more reliable than any text-based guessing: real cell
boundaries mean no ambiguity about where one column ends and the next
begins (this is exactly the problem that made the original PDF approach
fail).

Column order confirmed from the page's own header row:
  BNS SECTIONS | IPC SECTIONS | SUBJECT | COMPARISON

OUTPUT COLUMNS
----------------
  bns_section       e.g. "63", "70(1)"
  bns_section_base  e.g. "63", "70"        (for joining to your main dataset)
  ipc_section       corresponding IPC section(s), or "New"/"-"
  subject           short description (from the SUBJECT column)
  notes             the COMPARISON column's text

FALLBACK STRATEGY
--------------------
If no <table> is found (page structure changed, or the table only renders
via JavaScript), this script:
  1. Tries the old <li>-based approach as a second attempt.
  2. If that also fails, saves the raw HTML to debug_ipc_page.html and
     tells you what to send back so the parser can be fixed for real.
"""

import argparse
import csv
import json
import re

import requests
from bs4 import BeautifulSoup

URL = "https://bnblegal.com/article/comparison-of-bharatiya-nyaya-sanhita-bns-2023-and-indian-penal-code-ipc-1860/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
}

BNS_SEC_FULL = re.compile(r'^\d{1,3}(?:\s*\([0-9a-zA-Z]{1,4}\))?(?:\s*,?\s*\([0-9a-zA-Z]{1,4}\))*$')
BNS_SEC_START = re.compile(r'^(\d{1,3}(?:\s*\([0-9a-zA-Z]{1,4}\))?(?:\s*,?\s*\([0-9a-zA-Z]{1,4}\))*)\s+')

IPC_UNIT = (
    r'(?:'
    r'\d+\s*Clause[\s\-\u2013]*\d+'
    r'|\d+[A-Za-z]{0,4}(?:\([0-9A-Za-z]+\))?'
    r'|\([0-9A-Za-z]+\)'
    r')'
)
IPC_TOKEN_FULL = re.compile(
    rf'^(?:{IPC_UNIT}|NEW|New|new|-)(?:\s*(?:,|&|/|to|and)\s*(?:{IPC_UNIT}|NEW|New|new|-))*$',
    re.IGNORECASE
)
IPC_TOKEN_START = re.compile(
    rf'^((?:{IPC_UNIT}|NEW|New|new|-)(?:\s*(?:,|&|/|to|and)\s*(?:{IPC_UNIT}|NEW|New|new|-))*)\s+',
    re.IGNORECASE
)


def base_section(bns_sec: str) -> str:
    m = re.match(r"^(\d+)", bns_sec.strip())
    return m.group(1) if m else bns_sec.strip()


def try_table_extraction(soup: BeautifulSoup):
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
            if not BNS_SEC_FULL.match(first):
                continue  # header row or unrelated row

            if len(texts) >= 4:
                bns_sec, ipc_sec, subject, notes = texts[0], texts[1], texts[2], " ".join(texts[3:])
            elif len(texts) == 3:
                bns_sec, ipc_sec, subject = texts
                notes = ""
            else:
                continue

            rows.append({
                "bns_section": bns_sec,
                "bns_section_base": base_section(bns_sec),
                "ipc_section": ipc_sec,
                "subject": subject,
                "notes": notes,
            })
    return rows


def try_li_extraction(soup: BeautifulSoup):
    rows = []
    for li in soup.find_all("li"):
        text = li.get_text(separator=" ", strip=True)
        m = BNS_SEC_START.match(text)
        if not m:
            continue
        bns_sec = m.group(1).strip()
        rest = text[m.end():]
        ipc_m = IPC_TOKEN_START.match(rest)
        if ipc_m:
            ipc_sec = ipc_m.group(1).strip()
            notes = rest[ipc_m.end():].strip()
        else:
            ipc_sec = ""
            notes = rest.strip()
        rows.append({
            "bns_section": bns_sec,
            "bns_section_base": base_section(bns_sec),
            "ipc_section": ipc_sec,
            "subject": "",
            "notes": notes,
        })
    return rows


def scrape():
    print(f"Fetching {URL} ...")
    resp = requests.get(URL, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    print(f"Got {len(resp.text):,} bytes.")
    soup = BeautifulSoup(resp.text, "html.parser")

    rows = try_table_extraction(soup)
    if rows:
        print(f"Table extraction succeeded: {len(rows)} rows.")
        return rows

    print("Table extraction found nothing usable. Trying <li>-based extraction...")
    rows = try_li_extraction(soup)
    if rows:
        print(f"<li> extraction succeeded: {len(rows)} rows.")
        return rows

    print(">>> Both strategies found 0 rows. Saving raw HTML to debug_ipc_page.html")
    with open("debug_ipc_page.html", "w", encoding="utf-8") as f:
        f.write(resp.text)
    print(">>> Open that file, search (Ctrl+F) for 'Rape' or '1(1)' to find the real")
    print(">>> table/list markup, and send me the surrounding ~20 lines of HTML.")
    return []


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="bns_ipc_mapping")
    args = parser.parse_args()

    rows = scrape()
    if not rows:
        return

    fieldnames = ["bns_section", "bns_section_base", "ipc_section", "subject", "notes"]
    with open(f"{args.out}.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    with open(f"{args.out}.json", "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)

    print(f"\nSaved {len(rows)} rows to {args.out}.csv / .json")


if __name__ == "__main__":
    main()
