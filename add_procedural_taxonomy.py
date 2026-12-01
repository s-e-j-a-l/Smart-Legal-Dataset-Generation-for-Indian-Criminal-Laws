"""
Add procedural_category taxonomy column to bnss_final_dataset.csv
=======================================================================
No new scraping — derives a clean category label from your existing
`chapter` column, the same technique used for BNS's offence_category,
but with categories that fit BNSS's nature as PROCEDURAL law rather than
substantive offences. BNSS's 39 chapters (56 labels once lettered
sub-parts like "(A) Summons" are counted separately) map to ~20 stages
of the criminal justice process — again, this reflects the Act's own
official structure, not an invented scheme.

NEW COLUMN ADDED
------------------
  procedural_category   e.g. "Arrest", "Bail & Bonds", "Trial Procedure",
                          "Evidence", "Appeals, Reference & Revision", etc.

USAGE
-------
  python add_procedural_taxonomy.py bnss_final_dataset.csv
  (adds the column and overwrites the file; use --out to write elsewhere)
"""

import argparse
import csv
from collections import Counter

# Keyed on a substring of the `chapter` column (case-insensitive
# contains-match). Order matters only in that the FIRST match wins —
# entries are ordered so lettered sub-parts of the same chapter
# (which all share the same main chapter title) fall under one category.
CHAPTER_TO_CATEGORY = [
    ("Preliminary",                                          "Administrative / Procedural"),
    ("Miscellaneous",                                         "Administrative / Procedural"),
    ("Constitution Of Criminal Courts And Offices",           "Court Structure & Jurisdiction"),
    ("Power Of Courts",                                       "Court Structure & Jurisdiction"),
    ("Jurisdiction Of The Criminal Courts",                   "Court Structure & Jurisdiction"),
    ("Powers Of Superior Officers Of Police",                 "Police Powers & Investigation"),
    ("Preventive Action Of The Police",                       "Police Powers & Investigation"),
    ("Information To The Police And Their Powers To Investigate", "Police Powers & Investigation"),
    ("Arrest Of Persons",                                     "Arrest"),
    ("Processes To Compel Appearance",                        "Summons, Warrants & Processes"),
    ("Processes To Compel The Production Of Things",          "Summons, Warrants & Processes"),
    ("Reciprocal Arrangements For Assistance",                "Cross-Jurisdiction Assistance & Property Attachment"),
    ("Security For Keeping The Peace",                        "Preventive Security Measures"),
    ("Maintenance Of Public Order And Tranquillity",          "Preventive Security Measures"),
    ("Order For Maintenance Of Wives, Children And Parents",  "Family Maintenance Orders"),
    ("Conditions Requisite For Initiation Of Proceedings",    "Initiation of Proceedings"),
    ("Complaints To Magistrates",                             "Initiation of Proceedings"),
    ("Commencement Of Proceedings Before Magistrates",        "Initiation of Proceedings"),
    ("The Charge",                                            "Framing of Charges"),
    ("Trial Before A Court Of Session",                       "Trial Procedure"),
    ("Trial Of Warrant-Cases By Magistrates",                 "Trial Procedure"),
    ("Trial Of Summons-Cases By Magistrates",                 "Trial Procedure"),
    ("Summary Trials",                                        "Trial Procedure"),
    ("Plea Bargaining",                                       "Trial Procedure"),
    ("Attendance Of Persons Confined Or Detained In Prisons", "Attendance & Custody Logistics"),
    ("Evidence In Inquiries And Trials",                      "Evidence Recording"),
    ("General Provisions As To Inquiries And Trials",         "Evidence Recording"),
    ("Provisions As To Accused Persons Of Unsound Mind",      "Special Categories of Accused"),
    ("Provisions As To Offences Affecting The Administration Of Justice", "Offences Against Administration of Justice"),
    ("The Judgment",                                          "Judgment"),
    ("Submission Of Death Sentences For Confirmation",        "Death Sentence Confirmation"),
    ("Appeals",                                               "Appeals, Reference & Revision"),
    ("Reference And Revision",                                "Appeals, Reference & Revision"),
    ("Transfer Of Criminal Cases",                            "Appeals, Reference & Revision"),
    ("Execution, Suspension, Remission And Commutation Of Sentences", "Sentence Execution"),
    ("Provisions As To Bail And Bonds",                       "Bail & Bonds"),
    ("Disposal Of Property",                                  "Property Disposal"),
    ("Irregular Proceedings",                                 "Irregularities & Limitation"),
    ("Limitation For Taking Cognizance Of Certain Offences",  "Irregularities & Limitation"),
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
        row["procedural_category"] = category
        counts[category] += 1

    if "Uncategorized" in counts:
        print(f"[!] {counts['Uncategorized']} row(s) fell through to 'Uncategorized' — check these:")
        for row in rows:
            if row["procedural_category"] == "Uncategorized":
                print(f"    section {row.get('section_no','?')}: chapter = {row.get('chapter','')!r}")

    final_fieldnames = fieldnames + (["procedural_category"] if "procedural_category" not in fieldnames else [])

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
