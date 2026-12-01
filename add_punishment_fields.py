"""
Add structured punishment fields to bns_final_dataset.csv
=============================================================
No new scraping — this extracts punishment information that's already
present as prose inside your `full_text` column, using pattern matching
on common BNS drafting phrases like:
  "shall be punished with imprisonment ... for a term which may extend
   to <N> years"
  "shall not be less than <N> years, but which may extend to
   imprisonment for life"
  "shall be punished with death or imprisonment for life, and shall
   also be liable to fine"

NEW COLUMNS ADDED
-------------------
  punishment_death           Yes/No  — death penalty is a possible sentence
  punishment_life            Yes/No  — life imprisonment is a possible sentence
  imprisonment_min           e.g. "10 year(s)" or blank if no minimum specified
  imprisonment_max           e.g. "7 year(s)" or "life" or blank
  fine_mentioned             Yes/No  — a fine is part of the punishment
  fine_amount                specific Rupee figure if the text names one
                              (most BNS sections just say "liable to fine"
                              with no fixed amount — this stays blank then)
  community_service          Yes/No
  punishment_raw_text        the actual sentence(s) containing "punish...",
                              truncated to 300 chars — KEEP THIS COLUMN.
                              It's your audit trail: since number words
                              ("ten years") and multi-clause sentences are
                              genuinely hard to parse with 100% accuracy,
                              this lets you (or anyone reviewing your
                              dataset) manually verify any row where the
                              structured fields look off.

IMPORTANT — accuracy expectations
------------------------------------
This is rule-based extraction on legal prose, not a solved problem —
expect roughly 85-95% field-level accuracy, not 100%. Sections with
unusual phrasing, multiple offence variants in one section (e.g. §64's
subsections (1) and (2) each carry different terms), or unusually long
sentences may need manual correction. Treat this as a strong first
annotation pass to speed up manual review, not a finished ground truth.
Definition-only sections (like §63's definition of rape, vs §64's actual
punishment) will correctly show blank/No across the board — that's
accurate, not a bug: the definition section itself carries no penalty.

USAGE
-------
  python add_punishment_fields.py bns_final_dataset.csv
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

NUM_WORD = r'(?:\d+|[a-zA-Z][a-zA-Z\s\-]{0,20}?)'

MIN_MAX_PATTERN = re.compile(
    rf'shall not be less than\s+({NUM_WORD})\s+(years?|months?)[,]?\s*(?:but\s+)?'
    rf'which may extend to\s+(?:({NUM_WORD})\s+(years?|months?)|(imprisonment for life))',
    re.IGNORECASE
)
MAX_ONLY_PATTERN = re.compile(
    rf'(?:for a term |which )?may extend to\s+({NUM_WORD})\s+(years?|months?)',
    re.IGNORECASE
)
DEATH_PATTERN = re.compile(r'\bpunished with death\b', re.IGNORECASE)
LIFE_PATTERN = re.compile(r'imprisonment for life', re.IGNORECASE)
FINE_PATTERN = re.compile(
    r'\bliable to fine\b|\bwith fine\b|\bshall also be liable to fine\b',
    re.IGNORECASE
)
FINE_AMOUNT_PATTERN = re.compile(
    r'fine (?:of|which may extend to|not less than)\s+(?:Rs\.?|rupees)?\s*'
    r'([\d,]+|[a-zA-Z][a-zA-Z\s\-]{0,30}?)\s*rupees',
    re.IGNORECASE
)
COMMUNITY_SERVICE_PATTERN = re.compile(r'\bcommunity service\b', re.IGNORECASE)
PUNISH_SENTENCE_PATTERN = re.compile(r'[^.]*\bpunish[a-z]*\b[^.]*\.', re.IGNORECASE)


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


def extract_punishment(text: str) -> dict:
    result = {
        "punishment_death": "No",
        "punishment_life": "No",
        "imprisonment_min": "",
        "imprisonment_max": "",
        "fine_mentioned": "No",
        "fine_amount": "",
        "community_service": "No",
        "punishment_raw_text": "",
    }
    if not text:
        return result

    result["punishment_death"] = "Yes" if DEATH_PATTERN.search(text) else "No"
    result["punishment_life"] = "Yes" if LIFE_PATTERN.search(text) else "No"
    result["fine_mentioned"] = "Yes" if FINE_PATTERN.search(text) else "No"
    result["community_service"] = "Yes" if COMMUNITY_SERVICE_PATTERN.search(text) else "No"

    mm = MIN_MAX_PATTERN.search(text)
    if mm:
        min_val = word_to_num(mm.group(1))
        min_unit = mm.group(2).lower()
        if min_val is not None:
            unit_label = "month" if "month" in min_unit else "year"
            result["imprisonment_min"] = f"{min_val} {unit_label}(s)"

        if mm.group(5):  # "imprisonment for life" as the max clause
            result["imprisonment_max"] = "life"
        elif mm.group(3):
            max_val = word_to_num(mm.group(3))
            max_unit = (mm.group(4) or "").lower()
            if max_val is not None:
                unit_label = "month" if "month" in max_unit else "year"
                result["imprisonment_max"] = f"{max_val} {unit_label}(s)"
    else:
        mo = MAX_ONLY_PATTERN.search(text)
        if mo:
            val = word_to_num(mo.group(1))
            unit = mo.group(2).lower()
            if val is not None:
                unit_label = "month" if "month" in unit else "year"
                result["imprisonment_max"] = f"{val} {unit_label}(s)"

    fa = FINE_AMOUNT_PATTERN.search(text)
    if fa:
        result["fine_amount"] = fa.group(1).strip()

    sentences = PUNISH_SENTENCE_PATTERN.findall(text)
    result["punishment_raw_text"] = " ".join(s.strip() for s in sentences)[:300]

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

    new_cols = ["punishment_death", "punishment_life", "imprisonment_min",
                "imprisonment_max", "fine_mentioned", "fine_amount",
                "community_service", "punishment_raw_text"]

    stats = {"death": 0, "life": 0, "fine": 0, "min_max": 0, "community": 0, "blank": 0}

    for row in rows:
        extracted = extract_punishment(row.get("full_text", ""))
        row.update(extracted)

        if extracted["punishment_death"] == "Yes":
            stats["death"] += 1
        if extracted["punishment_life"] == "Yes":
            stats["life"] += 1
        if extracted["fine_mentioned"] == "Yes":
            stats["fine"] += 1
        if extracted["imprisonment_min"] or extracted["imprisonment_max"]:
            stats["min_max"] += 1
        if extracted["community_service"] == "Yes":
            stats["community"] += 1
        if not (extracted["punishment_death"] == "Yes" or extracted["punishment_life"] == "Yes"
                or extracted["imprisonment_min"] or extracted["imprisonment_max"]
                or extracted["fine_mentioned"] == "Yes" or extracted["community_service"] == "Yes"):
            stats["blank"] += 1

    final_fieldnames = fieldnames + [c for c in new_cols if c not in fieldnames]

    out_path = args.out or args.input_csv
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=final_fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Processed {len(rows)} rows.")
    print(f"  Death penalty flagged:      {stats['death']}")
    print(f"  Life imprisonment flagged:  {stats['life']}")
    print(f"  Fine mentioned:             {stats['fine']}")
    print(f"  Imprisonment term captured: {stats['min_max']}")
    print(f"  Community service flagged:  {stats['community']}")
    print(f"  Rows with NO punishment info found: {stats['blank']} "
          f"(expected for definition/procedural sections)")
    print(f"\nSaved to {out_path}")
    print("\nReminder: spot-check a sample of rows against `punishment_raw_text` "
          "before treating the structured fields as ground truth for your report.")


if __name__ == "__main__":
    main()
