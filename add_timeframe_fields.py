"""
Add structured timeframe fields to bnss_final_dataset.csv
==============================================================
No new scraping — extracts procedural deadlines that already exist as
prose inside your `full_text` column. This is the BNSS-equivalent of
BNS's punishment extraction: just as BNS is defined by its punishment
terms, BNSS is defined by its procedural deadlines (24-hour production
before a magistrate, investigation timelines, etc.) — this is central
annotation for a procedural code, not a cosmetic add-on.

PHRASING PATTERNS HANDLED
----------------------------
  "within twenty-four hours"                  -> Fixed period
  "not exceeding one year"                     -> Maximum period
  "shall not ... exceed twenty-four hours"     -> Maximum period
  "not to be detained more than twenty-four
   hours"                                      -> Maximum period
  "forthwith"                                  -> Immediate (forthwith)
  "without delay"                              -> Immediate (without delay)

NEW COLUMNS ADDED
-------------------
  has_timeframe        Yes/No — does this section mention any procedural
                        deadline at all?
  timeframe_value       numeric value, e.g. "24", "6", "1" (blank for
                        "forthwith"/"without delay" cases, which have no
                        numeric value)
  timeframe_unit        "hour" / "day" / "month" / "year" (blank if N/A)
  timeframe_type         "Fixed period" / "Maximum period (not exceeding)"
                        / "Immediate (forthwith)" / "Immediate (without
                        delay)"
  timeframe_raw_text    the actual sentence(s) the extraction is based
                        on, truncated to 300 chars — KEEP THIS COLUMN,
                        it is your audit trail (same principle as BNS's
                        punishment_raw_text)

IMPORTANT — accuracy expectations
------------------------------------
Rule-based extraction on legal prose is not 100% — legal drafting uses
many phrasings for the same concept. This was built and tested against
real sections from your dataset (§39, §58, §78, §87, §11, §33, and
others), but sections with unusual phrasing may still be missed. When a
section clearly should have a timeframe but doesn't, check
`timeframe_raw_text` — if it's blank too, the section's specific wording
fell outside the patterns above and needs a manual look or a pattern
addition.

A section can mention MULTIPLE different time periods for different
sub-clauses (e.g. one for police action, another for magistrate action).
This extractor captures the FIRST one found as the structured value, but
`timeframe_raw_text` includes every timeframe-related sentence found, so
nothing is silently lost — just not fully split into per-clause rows.

USAGE
-------
  python add_timeframe_fields.py bnss_final_dataset.csv
  (adds the new columns and overwrites the file; use --out to write
   elsewhere instead)
"""

import argparse
import csv
import re

WORD_NUM = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100,
}

NUM_WORD = r'(?:\d+|[a-zA-Z][a-zA-Z\s\-]{0,25}?)'

WITHIN_PATTERN = re.compile(rf'within\s+({NUM_WORD})\s+(hours?|days?|months?|years?)', re.IGNORECASE)
NOT_EXCEEDING_PATTERN = re.compile(rf'not\s+exceeding\s+({NUM_WORD})\s+(hours?|days?|months?|years?)', re.IGNORECASE)
EXCEED_OR_MORE_THAN_PATTERN = re.compile(
    rf'(?:shall not[,\s\w]*?exceed|not\s+exceed|more than)\s+({NUM_WORD})\s+(hours?|days?|months?|years?)',
    re.IGNORECASE
)
FORTHWITH_PATTERN = re.compile(r'\bforthwith\b', re.IGNORECASE)
WITHOUT_DELAY_PATTERN = re.compile(r'\bwithout\s+delay\b', re.IGNORECASE)

TIMEFRAME_SENTENCE = re.compile(
    r'[^.]*\b(?:within\s+[\w\s\-]+?\s+(?:hours?|days?|months?|years?)'
    r'|not\s+exceeding\s+[\w\s\-]+?\s+(?:hours?|days?|months?|years?)'
    r'|(?:shall not[,\s\w]*?exceed|not\s+exceed|more than)\s+[\w\s\-]+?\s+(?:hours?|days?|months?|years?)'
    r'|forthwith|without\s+delay)[^.]*\.',
    re.IGNORECASE
)


def word_to_num(s: str):
    s = s.strip().lower().replace("-", " ")
    if re.match(r'^\d+$', s):
        return int(s)
    total = 0
    matched_any = False
    for tok in s.split():
        if tok in WORD_NUM:
            matched_any = True
            if tok == "hundred":
                total = (total or 1) * 100
            else:
                total += WORD_NUM[tok]
    return total if matched_any else None


def extract_timeframe(text: str) -> dict:
    result = {
        "has_timeframe": "No",
        "timeframe_value": "",
        "timeframe_unit": "",
        "timeframe_type": "",
        "timeframe_raw_text": "",
    }
    if not text:
        return result

    m = WITHIN_PATTERN.search(text)
    if m:
        val = word_to_num(m.group(1))
        if val is not None:
            result["has_timeframe"] = "Yes"
            result["timeframe_value"] = str(val)
            result["timeframe_unit"] = m.group(2).lower().rstrip("s")
            result["timeframe_type"] = "Fixed period"

    if not result["timeframe_value"]:
        m2 = NOT_EXCEEDING_PATTERN.search(text)
        if m2:
            val = word_to_num(m2.group(1))
            if val is not None:
                result["has_timeframe"] = "Yes"
                result["timeframe_value"] = str(val)
                result["timeframe_unit"] = m2.group(2).lower().rstrip("s")
                result["timeframe_type"] = "Maximum period (not exceeding)"

    if not result["timeframe_value"]:
        m3 = EXCEED_OR_MORE_THAN_PATTERN.search(text)
        if m3:
            val = word_to_num(m3.group(1))
            if val is not None:
                result["has_timeframe"] = "Yes"
                result["timeframe_value"] = str(val)
                result["timeframe_unit"] = m3.group(2).lower().rstrip("s")
                result["timeframe_type"] = "Maximum period (not exceeding)"

    if not result["timeframe_value"]:
        if FORTHWITH_PATTERN.search(text):
            result["has_timeframe"] = "Yes"
            result["timeframe_type"] = "Immediate (forthwith)"
        elif WITHOUT_DELAY_PATTERN.search(text):
            result["has_timeframe"] = "Yes"
            result["timeframe_type"] = "Immediate (without delay)"

    matches = [mm.group(0) for mm in TIMEFRAME_SENTENCE.finditer(text)]
    result["timeframe_raw_text"] = " ".join(
        re.sub(r'\s+', ' ', s).strip() for s in matches
    )[:300]

    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input_csv")
    parser.add_argument("--out", default=None, help="Output path (default: overwrite input)")
    args = parser.parse_args()

    with open(args.input_csv, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = list(reader)

    new_cols = ["has_timeframe", "timeframe_value", "timeframe_unit",
                "timeframe_type", "timeframe_raw_text"]

    stats = {"yes": 0, "fixed": 0, "max": 0, "forthwith": 0, "without_delay": 0}

    for row in rows:
        extracted = extract_timeframe(row.get("full_text", ""))
        row.update(extracted)

        if extracted["has_timeframe"] == "Yes":
            stats["yes"] += 1
        if extracted["timeframe_type"] == "Fixed period":
            stats["fixed"] += 1
        elif extracted["timeframe_type"] == "Maximum period (not exceeding)":
            stats["max"] += 1
        elif extracted["timeframe_type"] == "Immediate (forthwith)":
            stats["forthwith"] += 1
        elif extracted["timeframe_type"] == "Immediate (without delay)":
            stats["without_delay"] += 1

    final_fieldnames = fieldnames + [c for c in new_cols if c not in fieldnames]

    out_path = args.out or args.input_csv
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=final_fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Processed {len(rows)} rows.")
    print(f"  Sections with a timeframe mentioned: {stats['yes']}")
    print(f"    Fixed period (e.g. 'within 24 hours'):       {stats['fixed']}")
    print(f"    Maximum period (e.g. 'not exceeding 1 year'): {stats['max']}")
    print(f"    Immediate - forthwith:                        {stats['forthwith']}")
    print(f"    Immediate - without delay:                    {stats['without_delay']}")
    print(f"  Sections with NO timeframe found: {len(rows) - stats['yes']} "
          f"(expected for definitional/administrative sections)")
    print(f"\nSaved to {out_path}")
    print("\nReminder: spot-check a sample against `timeframe_raw_text` before "
          "treating the structured fields as ground truth for your report.")


if __name__ == "__main__":
    main()
