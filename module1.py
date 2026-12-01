"""
Add offence_category taxonomy column to bns_final_dataset.csv
==================================================================
No new scraping — this derives a clean category label from your existing
`chapter` column. The 20 BNS chapters ARE the official statutory
taxonomy (this is how the Indian legislature itself organized the Sanhita),
so this isn't an invented classification — it's a normalized, short label
version of what's already legally authoritative in your data.

NEW COLUMN ADDED
------------------
  offence_category   a short category label, e.g. "Offences Against Women & Children",
                      "Offences Against the Human Body", "Property Offences", etc.

Three chapters (I, II, III, XX) aren't offence categories at all — they're
structural/administrative (Preliminary, Punishments, General Exceptions,
Repeal and Savings). These get the category "Administrative / Procedural"
so you can easily filter them out of any offence-classification analysis
without losing the rows.

USAGE
-------
  python add_offence_taxonomy.py bns_final_dataset.csv
  (adds the column and overwrites the file; use --out to write elsewhere)
"""

import argparse
import csv

# Keyed on a substring of the `chapter` column value (case-insensitive
# contains-match), since your chapter strings look like:
# "Chapter V - Of Offences Against Woman and Child"
CHAPTER_TO_CATEGORY = [
    ("Preliminary",                          "Administrative / Procedural"),
    ("Of Punishments",                       "Administrative / Procedural"),
    ("General Exceptions",                   "Administrative / Procedural"),
    ("Repeal and Savings",                   "Administrative / Procedural"),
    ("Abetment, Criminal Conspiracy",        "Inchoate Offences (Abetment/Conspiracy/Attempt)"),
    ("Offences Against Woman and Child",     "Offences Against Women & Children"),
    ("Offences Affecting The Human Body",    "Offences Against the Human Body"),
    ("Offences Against The State",           "Offences Against the State"),
    ("Army, Navy and Air Force",             "Offences Relating to the Armed Forces"),
    ("Relating to Elections",                "Election Offences"),
    ("Coin, Currency-Notes",                 "Offences Relating to Currency & Government Stamps"),
    ("Public Tranquillity",                  "Offences Against Public Tranquility"),
    ("by or Relating to Public Servants",    "Offences by/Relating to Public Servants"),
    ("Contempts of The Lawful Authority",    "Contempt of Lawful Authority"),
    ("False Evidence and Offences Against Public Justice", "Offences Against Public Justice"),
    ("Public Health, Safety, Convenience",   "Offences Against Public Health & Safety"),
    ("Relating to Religion",                 "Religious Offences"),
    ("Offences Against Property",            "Property Offences"),
    ("Relating to Documents and to Property Marks", "Offences Relating to Documents & Property Marks"),
    ("Criminal Intimidation, Insult, Annoyance, Defamation", "Criminal Intimidation, Insult & Defamation"),
]


def categorize(chapter_text: str) -> str:
    if not chapter_text:
        return "Uncategorized"
    for keyword, category in CHAPTER_TO_CATEGORY:
        if keyword.lower() in chapter_text.lower():
            return category
    return "Uncategorized"  # flags anything the mapping didn't anticipate


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input_csv")
    parser.add_argument("--out", default=None, help="Output path (default: overwrite input)")
    args = parser.parse_args()

    with open(args.input_csv, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = list(reader)

    from collections import Counter
    counts = Counter()

    for row in rows:
        category = categorize(row.get("chapter", ""))
        row["offence_category"] = category
        counts[category] += 1

    if "Uncategorized" in counts:
        print(f"[!] {counts['Uncategorized']} row(s) fell through to 'Uncategorized' — "
              f"their chapter text didn't match any known keyword. Check these manually:")
        for row in rows:
            if row["offence_category"] == "Uncategorized":
                print(f"    section {row.get('section_no','?')}: chapter = {row.get('chapter','')!r}")

    final_fieldnames = fieldnames + (["offence_category"] if "offence_category" not in fieldnames else [])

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
