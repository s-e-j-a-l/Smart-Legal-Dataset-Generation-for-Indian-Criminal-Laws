"""
BSA Dataset Scraper — Phase 1 (Structured Corpus)
=====================================================
Source: https://www.advocatekhoj.com/library/bareacts/bharatiyaaakshya2023/index.php
(Bharatiya Sakshya Adhiniyam, 2023 — full bare act, 15 chapters, 173
sections, plus one Schedule)

Same site as the BNS scraper (advocatekhoj.com), same exact page
structure — confirmed directly by fetching both the index page and a
section detail page before writing this. This is a lower-risk build
than the original BNS scraper was, since nothing here is guessed.

INDEX PAGE STRUCTURE (confirmed)
------------------------------------
A two-column table: "Sections | Particulars". Chapter header rows have
a short first cell like "Chapter I" and the chapter name in the second
cell. Section rows have a numeric first cell and a linked title in the
second cell. One extra row at the end, "The Schedule", links to a
Certificate schedule rather than a numbered section — this is
deliberately excluded (see parse_index).

DETAIL PAGE STRUCTURE (confirmed)
--------------------------------------
Same pattern as BNS: "Chapter <roman>", chapter name, "<section_no>.
<Title>.", full statutory text, then Back / Act Index / Next navigation
links. Full text is extracted the same way as the (already-fixed) BNS
scraper: chapter comes ONLY from the index page (reliable), never
re-derived from the detail page's text.

OUTPUT COLUMNS
-----------------
  chapter, section_no, title, full_text
(same 4-column schema as BNS and BNSS Phase 1, for consistency)

USAGE
-------
  python scrape_bsa.py --limit 5 --out test_run   # test first
  python scrape_bsa.py --delay 1                  # full run (173 sections)
"""

import argparse
import csv
import json
import re
import time
from dataclasses import dataclass, asdict
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

BASE = "https://www.advocatekhoj.com"
INDEX_URL = f"{BASE}/library/bareacts/bharatiyaaakshya2023/index.php"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

NAV_MARKERS = {"back", "act index", "next"}


@dataclass
class BSASection:
    chapter: str = ""
    section_no: str = ""
    title: str = ""
    full_text: str = ""
    _source_url: str = ""


def get_soup(session: requests.Session, url: str, retries: int = 3, delay: float = 1.5) -> BeautifulSoup:
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            resp = session.get(url, headers=HEADERS, timeout=20)
            if resp.status_code == 200:
                return BeautifulSoup(resp.text, "html.parser")
            print(f"  [!] HTTP {resp.status_code} on {url} (attempt {attempt}/{retries})")
            time.sleep(delay * attempt)
        except requests.RequestException as e:
            last_err = e
            print(f"  [!] Request failed (attempt {attempt}/{retries}): {e}")
            time.sleep(delay * attempt)
    raise RuntimeError(f"Failed to fetch {url}: {last_err}")


def parse_index(soup: BeautifulSoup) -> list[BSASection]:
    sections: list[BSASection] = []
    current_chapter = ""

    rows = soup.select("table tr")
    if not rows:
        print("  [!] No <table><tr> rows found — template may have changed.")
        return sections

    for row in rows:
        cells = row.find_all("td")
        if len(cells) < 2:
            continue
        first = cells[0].get_text(strip=True)
        second_cell = cells[1]
        second_text = second_cell.get_text(strip=True)

        if not first:
            continue

        if re.match(r"(?i)^chapter\s", first):
            current_chapter = f"{first} - {second_text}" if second_text else first
            continue

        # "The Schedule" row (Certificate) is not a numbered section — skip it.
        if not re.match(r"^\d+[A-Za-z]?\.?$", first):
            continue

        sec_match = re.match(r"^(\d+[A-Za-z]?)\.?$", first)
        link = second_cell.find("a")
        title = link.get_text(strip=True) if link else second_text
        href = urljoin(BASE + "/library/bareacts/bharatiyaaakshya2023/", link["href"]) if (link and link.has_attr("href")) else ""

        sections.append(BSASection(
            chapter=current_chapter,
            section_no=sec_match.group(1),
            title=title,
            _source_url=href,
        ))

    return sections


def extract_full_text(soup: BeautifulSoup, section_no: str) -> str:
    for tag in soup.select("script, style"):
        tag.decompose()

    raw = soup.get_text(separator="\n")
    lines = [l.strip() for l in raw.split("\n") if l.strip()]

    start_idx = None
    pattern = re.compile(rf"^{re.escape(section_no)}\.\s+\S")
    for i, line in enumerate(lines):
        if pattern.match(line):
            start_idx = i
            break

    if start_idx is None:
        return ""

    end_idx = len(lines)
    for j in range(start_idx + 1, len(lines)):
        if lines[j].strip().lower() in NAV_MARKERS:
            end_idx = j
            break

    return "\n".join(lines[start_idx:end_idx])


def scrape(limit: int | None, delay: float, out_prefix: str):
    session = requests.Session()

    print(f"Fetching index: {INDEX_URL}")
    index_soup = get_soup(session, INDEX_URL)
    sections = parse_index(index_soup)
    print(f"Parsed {len(sections)} sections from index.")

    if not sections:
        print(">>> Got 0 sections. Saving raw index HTML to debug_index.html for inspection.")
        with open("debug_index.html", "w", encoding="utf-8") as f:
            f.write(str(index_soup))
        return

    if limit:
        sections = sections[:limit]

    for i, sec in enumerate(sections, 1):
        if not sec._source_url:
            print(f"  [{i}/{len(sections)}] Section {sec.section_no}: no URL found, skipping.")
            continue
        print(f"  [{i}/{len(sections)}] Section {sec.section_no}: {sec.title[:60]}")
        try:
            detail_soup = get_soup(session, sec._source_url)
        except RuntimeError as e:
            print(f"      [!] {e}")
            continue

        sec.full_text = extract_full_text(detail_soup, sec.section_no)
        if not sec.full_text:
            print(f"      [!] Could not extract full text for section {sec.section_no}.")

        time.sleep(delay)

    # Retry pass for transient failures
    failed = [s for s in sections if s._source_url and not s.full_text]
    if failed:
        print(f"\nRetrying {len(failed)} section(s) that failed the first pass: "
              f"{', '.join(s.section_no for s in failed)}")
        for sec in failed:
            print(f"  Retrying section {sec.section_no}...")
            time.sleep(3)
            try:
                detail_soup = get_soup(session, sec._source_url, retries=4, delay=3.0)
                sec.full_text = extract_full_text(detail_soup, sec.section_no)
                print("    -> recovered." if sec.full_text else "    -> still empty.")
            except RuntimeError as e:
                print(f"    -> still failing: {e}")

    output_fields = ["chapter", "section_no", "title", "full_text"]
    rows = [{k: getattr(s, k) for k in output_fields} for s in sections]

    def write_outputs(prefix: str):
        with open(f"{prefix}.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=output_fields)
            writer.writeheader()
            writer.writerows(rows)
        with open(f"{prefix}.json", "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=2)
        with open(f"{prefix}.jsonl", "w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    try:
        write_outputs(out_prefix)
        used_prefix = out_prefix
    except PermissionError as e:
        import datetime
        fallback = f"{out_prefix}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
        print(f"\n[!] Could not write to {out_prefix}.csv ({e}). "
              f"Saving to {fallback}.csv instead...")
        write_outputs(fallback)
        used_prefix = fallback

    print(f"\nSaved {len(rows)} rows to {used_prefix}.csv / .json / .jsonl")
    missing = [r["section_no"] for r in rows if not r["full_text"]]
    if missing:
        print(f"({len(missing)} rows still have empty full_text: {', '.join(missing)})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None,
                         help="Only scrape the first N sections (use this to test first!).")
    parser.add_argument("--delay", type=float, default=1.0,
                         help="Seconds between requests — be polite to the server.")
    parser.add_argument("--out", default="bsa_dataset")
    args = parser.parse_args()

    scrape(limit=args.limit, delay=args.delay, out_prefix=args.out)


if __name__ == "__main__":
    main()
