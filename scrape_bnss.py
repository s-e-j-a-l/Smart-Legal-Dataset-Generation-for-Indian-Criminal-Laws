"""
BNSS Dataset Scraper — Phase 1 (Structured Corpus)
======================================================
Source: https://lawx.in/acts/act/100
(Bharatiya Nagarik Suraksha Sanhita, 2023 — full bare act, 39 chapters,
531 sections)

This mirrors the same approach used for the BNS dataset (scrape_advocatekhoj.py):
same 4 output columns, same text-anchor extraction technique, same
CSV/JSON/JSONL output, same permission-error fallback.

WHY THIS SOURCE
-----------------
Unlike the BNS scrape, the BNSS index page (https://lawx.in/acts/act/100)
lists EVERY section's number, title, AND direct URL on a single page —
verified by fetching it directly. This means:
  - No guessing URL patterns (unlike the BNS case, where section URLs
    had to be inferred)
  - The section title is already known before visiting the detail page,
    which makes full-text extraction on the detail page more reliable:
    we search for the section's own (already-known) title as the anchor,
    rather than a generic numeric pattern.

HOW EXTRACTION WORKS
-----------------------
1. Index page: every <a> tag whose href matches
   /acts/section/100/<chapter_id>/<section_id> is a section link. Its
   link text is "<section_no> - <title>". The chapter it belongs to is
   found by searching backward in the page for the nearest preceding
   text matching "Chapter <N> - <ChapterName>" (BeautifulSoup's
   find_previous, which searches the whole document in reading order —
   robust regardless of the exact tag/class structure used).

2. Detail page: fetch the section's own page, flatten to plain text,
   locate the line matching the section's own title (already known from
   the index — much more reliable than a generic anchor), and capture
   everything from there until the "Back to Act" navigation marker.

OUTPUT COLUMNS
-----------------
  chapter, section_no, title, full_text
(same 4-column schema as the BNS Phase 1 dataset, for consistency)

USAGE
-------
  python scrape_bnss.py --check          # diagnose site structure first
  python scrape_bnss.py --limit 5 --out test_run   # test on a few rows
  python scrape_bnss.py --delay 1        # full run (531 sections)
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

BASE = "https://lawx.in"
INDEX_URL = "https://lawx.in/acts/act/100"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

SECTION_LINK_PATTERN = re.compile(r'^/acts/section/100/\d+/\d+$')
LINK_TEXT_PATTERN = re.compile(r'^\s*(\d+[A-Za-z]{0,2})\s*-\s*(.+?)\s*$')
CHAPTER_PATTERN = re.compile(r'^Chapter\s+\d+\s*-\s*.+$', re.IGNORECASE)

NAV_END_MARKERS = ["back to act", "we make lawyer", "explore", "law resources"]


@dataclass
class BNSSSection:
    chapter: str = ""
    section_no: str = ""
    title: str = ""
    full_text: str = ""
    _source_url: str = ""  # internal only, not written to output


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


def parse_index(soup: BeautifulSoup) -> list[BNSSSection]:
    sections: list[BNSSSection] = []

    links = soup.find_all("a", href=True)
    section_links = [a for a in links if SECTION_LINK_PATTERN.match(a["href"])]
    print(f"Found {len(section_links)} section links on the index page.")

    for a in section_links:
        link_text = a.get_text(strip=True)
        m = LINK_TEXT_PATTERN.match(link_text)
        if not m:
            print(f"  [!] Couldn't parse link text: {link_text!r} — skipping")
            continue
        section_no, title = m.group(1), m.group(2)

        # Search backward through the document for the nearest preceding
        # text matching "Chapter N - Name". find_previous(string=...)
        # walks the whole document in reading order, so this works
        # regardless of what tag/class actually wraps the heading.
        chapter_text = ""
        prev = a.find_previous(string=CHAPTER_PATTERN)
        if prev:
            chapter_text = prev.strip()

        sections.append(BNSSSection(
            chapter=chapter_text,
            section_no=section_no,
            title=title,
            _source_url=urljoin(BASE, a["href"]),
        ))

    return sections


def extract_full_text(soup: BeautifulSoup, known_title: str) -> str:
    """Anchor on the section's own (already-known) title line, capture
    until a navigation/footer marker."""
    for tag in soup.select("script, style"):
        tag.decompose()

    raw = soup.get_text(separator="\n")
    lines = [l.strip() for l in raw.split("\n") if l.strip()]

    # Find the line that matches the known title (case-insensitive,
    # allowing minor punctuation differences at the edges).
    target = known_title.strip().lower().rstrip(".")
    start_idx = None
    for i, line in enumerate(lines):
        candidate = line.strip().lower().rstrip(".")
        if candidate == target or candidate.endswith(target):
            start_idx = i
            break

    if start_idx is None:
        return ""

    end_idx = len(lines)
    for j in range(start_idx + 1, len(lines)):
        low = lines[j].strip().lower()
        if any(marker in low for marker in NAV_END_MARKERS):
            end_idx = j
            break

    return "\n".join(lines[start_idx:end_idx])


def check_scenario(session: requests.Session):
    print(f"Fetching {INDEX_URL} ...")
    resp = session.get(INDEX_URL, headers=HEADERS, timeout=20)
    print(f"Status code: {resp.status_code}, length: {len(resp.text)} chars")
    if resp.status_code != 200:
        print(">>> Non-200 response — site may be blocking scripted requests.")
        return
    soup = BeautifulSoup(resp.text, "html.parser")
    links = soup.find_all("a", href=True)
    section_links = [a for a in links if SECTION_LINK_PATTERN.match(a["href"])]
    print(f"Section links found: {len(section_links)}")
    if len(section_links) > 100:
        print(">>> Looks good — index page is static and has section links. Proceed with a full run.")
    else:
        print(">>> Fewer links than expected — saving debug_index.html for inspection.")
        with open("debug_index.html", "w", encoding="utf-8") as f:
            f.write(resp.text)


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
        print(f"  [{i}/{len(sections)}] Section {sec.section_no}: {sec.title[:60]}")
        try:
            detail_soup = get_soup(session, sec._source_url)
        except RuntimeError as e:
            print(f"      [!] {e}")
            continue

        sec.full_text = extract_full_text(detail_soup, sec.title)
        if not sec.full_text:
            print(f"      [!] Could not extract full text for section {sec.section_no}.")

        time.sleep(delay)

    # Retry pass for transient failures (same approach as the BNS scraper)
    failed = [s for s in sections if s._source_url and not s.full_text]
    if failed:
        print(f"\nRetrying {len(failed)} section(s) that failed the first pass: "
              f"{', '.join(s.section_no for s in failed)}")
        for sec in failed:
            print(f"  Retrying section {sec.section_no}...")
            time.sleep(3)
            try:
                detail_soup = get_soup(session, sec._source_url, retries=4, delay=3.0)
                sec.full_text = extract_full_text(detail_soup, sec.title)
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
              f"File may be open elsewhere. Saving to {fallback}.csv instead...")
        write_outputs(fallback)
        used_prefix = fallback

    print(f"\nSaved {len(rows)} rows to {used_prefix}.csv / .json / .jsonl")
    missing = [r["section_no"] for r in rows if not r["full_text"]]
    if missing:
        print(f"({len(missing)} rows still have empty full_text: {', '.join(missing)})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true",
                         help="Diagnose the index page structure, then exit.")
    parser.add_argument("--limit", type=int, default=None,
                         help="Only scrape the first N sections (use this to test first!).")
    parser.add_argument("--delay", type=float, default=1.0,
                         help="Seconds between requests — be polite to the server.")
    parser.add_argument("--out", default="bnss_dataset")
    args = parser.parse_args()

    session = requests.Session()

    if args.check:
        check_scenario(session)
        return

    scrape(limit=args.limit, delay=args.delay, out_prefix=args.out)


if __name__ == "__main__":
    main()
