"""
BNS Dataset Scraper — advocatekhoj.com  (v2 — fixed chapter bug)
====================================================================
Source: https://www.advocatekhoj.com/library/bareacts/bharatiyanyayasanhita/index.php

OUTPUT COLUMNS: chapter, section_no, title, full_text
--------------------------------------------------------
v1 tried to re-derive the chapter name AND a sub-heading from each
detail page's raw text using a fixed "look back N lines" heuristic.
That broke because the page's boilerplate text ("Add AdvocateKhoj as
a Preferred Source") doesn't render as a single line consistently —
sometimes it's one text node, sometimes several — so the lookback
window sometimes missed the real "Chapter I" line entirely and
grabbed junk instead.

Fix: `chapter` now comes ONLY from the index page's table, which is
100% reliable (it's a clean two-column table: "Chapter I" | "Preliminary").
We no longer try to re-derive it from the detail page, and we no
longer output an unreliable sub_heading column at all.

full_text extraction is unchanged — it already worked correctly (it
anchors on the "<section_no>. <Title>" line itself, which is
unambiguous, and stops at the next Back/Act Index/Next nav line).

source_url is no longer included in the output (kept internally only
to know which page to fetch).

WHAT THIS DOESN'T GIVE YOU
-----------------------------
IPC Equivalent / Punishment as separate columns — not present on this
site as structured fields. Say the word and I'll build a second
script to merge those in from an official BNS-IPC comparison table.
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
INDEX_URL = f"{BASE}/library/bareacts/bharatiyanyayasanhita/index.php"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

NAV_MARKERS = {"back", "act index", "next"}  # lowercase, checked per-line


@dataclass
class BNSSection:
    chapter: str = ""
    section_no: str = ""
    title: str = ""
    full_text: str = ""
    _source_url: str = ""  # internal use only — not written to output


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


def parse_index(soup: BeautifulSoup) -> list[BNSSection]:
    """Walk the index page's table. Chapter-header rows have a short first
    cell like 'Chapter I' and a plain-text second cell (the chapter name).
    Section rows have a numeric first cell and a linked title in the second."""
    sections: list[BNSSection] = []
    current_chapter = ""

    rows = soup.select("table tr")
    if not rows:
        print("  [!] No <table><tr> rows found on the index page — "
              "AdvocateKhoj may have changed their template.")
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

        # Section row: first cell should be a number like "63." or "63"
        sec_match = re.match(r"^(\d+[A-Za-z]?)\.?$", first)
        if not sec_match:
            continue

        link = second_cell.find("a")
        title = link.get_text(strip=True) if link else second_text
        href = urljoin(BASE + "/library/bareacts/bharatiyanyayasanhita/", link["href"]) if (link and link.has_attr("href")) else ""

        sections.append(BNSSection(
            chapter=current_chapter,
            section_no=sec_match.group(1),
            title=title,
            _source_url=href,
        ))

    return sections


def extract_full_text(soup: BeautifulSoup, section_no: str) -> str:
    """Returns the section's full text, anchored on the '<section_no>. ' line
    and cut off at the next Back/Act Index/Next navigation line."""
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


def scrape(limit: int | None, delay: float, out_prefix: str, only_sections: set[str] | None = None):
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

    if only_sections:
        sections = [s for s in sections if s.section_no in only_sections]
        print(f"Filtered to {len(sections)} section(s) matching --sections.")
    elif limit:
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

    # Retry pass: transient network blips (DNS failures, momentary
    # connection drops) can leave a handful of rows with empty full_text
    # even though the section itself scraped fine everywhere else. Give
    # those specific rows a second chance with longer backoff before
    # giving up on them for good.
    failed = [s for s in sections if s._source_url and not s.full_text]
    if failed:
        print(f"\nRetrying {len(failed)} section(s) that failed the first pass: "
              f"{', '.join(s.section_no for s in failed)}")
        for sec in failed:
            print(f"  Retrying section {sec.section_no}...")
            time.sleep(3)  # give the network a moment longer than the normal delay
            try:
                detail_soup = get_soup(session, sec._source_url, retries=4, delay=3.0)
                sec.full_text = extract_full_text(detail_soup, sec.section_no)
                if sec.full_text:
                    print(f"    -> recovered.")
                else:
                    print(f"    -> still empty (text extraction issue, not network).")
            except RuntimeError as e:
                print(f"    -> still failing: {e}")

    # Only write the 4 public columns — drop the internal _source_url field.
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
        # Most common cause on Windows: the target file is open in Excel/
        # another program, or is marked read-only. Rather than losing an
        # entire scrape's worth of work (which can take many minutes),
        # fall back to a timestamped filename that can't collide.
        import datetime
        fallback = f"{out_prefix}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
        print(f"\n[!] Could not write to {out_prefix}.csv ({e}).")
        print(f"    This usually means the file is open in Excel/another program, "
              f"or is read-only.")
        print(f"    Saving to {fallback}.csv instead so your scraped data isn't lost...")
        write_outputs(fallback)
        used_prefix = fallback

    print(f"\nSaved {len(rows)} rows to {used_prefix}.csv / .json / .jsonl")
    missing = [r["section_no"] for r in rows if not r["full_text"]]
    if missing:
        print(f"({len(missing)} rows still have empty full_text after retries: "
              f"{', '.join(missing)})")
        print("Re-run with just those sections if you want to fill them in, e.g.:")
        print(f"  python scrape_advocatekhoj.py --out gap_fill --sections {','.join(missing)}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None,
                         help="Only scrape the first N sections (use this to test first!).")
    parser.add_argument("--delay", type=float, default=1.0,
                         help="Seconds between requests — be polite to the server.")
    parser.add_argument("--out", default="bns_dataset_advocatekhoj")
    parser.add_argument("--sections", default=None,
                         help="Comma-separated section numbers to scrape only these "
                              "(e.g. --sections 326,150) — handy for filling gaps "
                              "left by a failed earlier run.")
    args = parser.parse_args()

    only = set(s.strip() for s in args.sections.split(",")) if args.sections else None
    scrape(limit=args.limit, delay=args.delay, out_prefix=args.out, only_sections=only)


if __name__ == "__main__":
    main()
