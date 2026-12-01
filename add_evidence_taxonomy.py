"""
Add evidence_category taxonomy column to bsa_final_dataset.csv
===================================================================
No new scraping — derives a clean category label from your existing
`chapter` column, the same technique used for BNS's offence_category
and BNSS's procedural_category. BSA's 12 chapters map to 8 categories
reflecting what kind of evidence rule each section is — again, this
reflects the Act's own official structure, not an invented scheme.

NEW COLUMN ADDED
------------------
  evidence_category   e.g. "Relevancy Rules", "Documentary & Electronic
                        Evidence", "Witness Testimony", etc.

USAGE
-------
  python add_evidence_taxonomy.py bsa_final_dataset.csv
  (adds the column and overwrites the file; use --out to write elsewhere)
"""

import argparse
import csv
from collections import Counter

CHAPTER_TO_CATEGORY = [
    ("Preliminary",                                            "Administrative / Procedural"),
    ("Repeal and Savings",                                      "Administrative / Procedural"),
    ("Relevancy of Facts",                                      "Relevancy Rules"),
    ("Facts which need not be Proved",                          "Judicial Notice & Admitted Facts"),
    ("Of Oral Evidence",                                        "Oral Evidence"),
    ("Of Documentary Evidence",                                 "Documentary & Electronic Evidence"),
    ("Of The Exclusion of Oral Evidence by Documentary Evidence", "Documentary & Electronic Evidence"),
    ("Of The Burden of Proof",                                  "Burden of Proof & Estoppel"),
    ("Estoppel",                                                "Burden of Proof & Estoppel"),
    ("Of Witnesses",                                            "Witness Testimony"),
    ("Of Examination of Witnesses",                             "Witness Testimony"),
    ("Of Improper Admission and Rejection of Evidence",         "Evidentiary Procedure"),
]


def categorize(chapter_text: str) -> str:
    if not chapter_text:
        return "Uncategorized"
    for keyword, category in CHAPTER_TO_CATEGORY:
        if keyword.lower() in chapter_text.lower():
            return category
    return "Uncategorized"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input_csv")
    parser.add_argument("--out", default=None, help="Output path (default: overwrite input)")
    args = parser.parse_args()

    with open(args.input_csv, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = list(reader)

    counts = Counter()
    for row in rows:
        category = categorize(row.get("chapter", ""))
        row["evidence_category"] = category
        counts[category] += 1

    if "Uncategorized" in counts:
        print(f"[!] {counts['Uncategorized']} row(s) fell through to 'Uncategorized' — check these:")
        for row in rows:
            if row["evidence_category"] == "Uncategorized":
                print(f"    section {row.get('section_no','?')}: chapter = {row.get('chapter','')!r}")

    final_fieldnames = fieldnames + (["evidence_category"] if "evidence_category" not in fieldnames else [])

    out_path = args.out or args.input_csv
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=final_fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nProcessed {len(rows)} rows. Category breakdown:")
    for category, n in counts.most_common():
        print(f"  {category}: {n}")

    print(f"\nSaved to {out_path}")


if __name__ == "__main__":
    main()
