"""
Merge script — produces ONE final BSA dataset
=================================================
Combines:
  1. bsa_dataset.csv       (chapter, section_no, title, full_text)
     — from scrape_bsa.py
  2. bsa_iea_mapping.csv   (bsa_section, bsa_section_base, iea_section,
                             subject, comparison_notes)
     — from scrape_evidence_mapping.py

...into a single file: bsa_final_dataset.csv

Same grouping logic as the BNS/BNSS merges: one BSA section can have
several IEA-mapping subsection rows (e.g. Section 2 has 2(1)(a), 2(1)(b),
etc.), so this groups by bsa_section_base and combines them into one row
per BSA section.

FINAL COLUMNS
---------------
  chapter                from bsa_dataset.csv
  section_no              from bsa_dataset.csv
  title                   from bsa_dataset.csv
  full_text               from bsa_dataset.csv
  iea_equivalent           all IEA section(s) mapped to this BSA section,
                           joined with "; "
  iea_comparison_notes    the mapping table's notes for each subsection,
                          labeled and joined

USAGE
-------
  python merge_bsa_datasets.py \\
      --bsa bsa_dataset.csv \\
      --iea bsa_iea_mapping.csv \\
      --out bsa_final_dataset
"""

import argparse
import csv
import json
from collections import defaultdict


def load_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bsa", default="bsa_dataset.csv")
    parser.add_argument("--iea", default="bsa_iea_mapping.csv")
    parser.add_argument("--out", default="bsa_final_dataset")
    args = parser.parse_args()

    print(f"Loading {args.bsa} ...")
    bsa_rows = load_csv(args.bsa)
    print(f"  {len(bsa_rows)} BSA sections loaded.")

    print(f"Loading {args.iea} ...")
    iea_rows = load_csv(args.iea)
    print(f"  {len(iea_rows)} IEA mapping rows loaded.")

    by_base = defaultdict(list)
    for row in iea_rows:
        by_base[row["bsa_section_base"]].append(row)

    matched = 0
    unmatched = []

    final_rows = []
    for row in bsa_rows:
        section_no = row["section_no"].strip()
        iea_group = by_base.get(section_no, [])

        if iea_group:
            matched += 1
            iea_sections = [r["iea_section"] for r in iea_group if r["iea_section"] and r["iea_section"] != "-"]
            iea_equivalent = "; ".join(dict.fromkeys(iea_sections)) if iea_sections else "-"

            note_parts = [f"[{r['bsa_section']}] {r['comparison_notes']}" for r in iea_group if r["comparison_notes"]]
            iea_notes = " | ".join(note_parts)
        else:
            unmatched.append(section_no)
            iea_equivalent = ""
            iea_notes = ""

        final_rows.append({
            "chapter": row.get("chapter", ""),
            "section_no": section_no,
            "title": row.get("title", ""),
            "full_text": row.get("full_text", ""),
            "iea_equivalent": iea_equivalent,
            "iea_comparison_notes": iea_notes,
        })

    print(f"\nMatched {matched}/{len(bsa_rows)} BSA sections to an IEA mapping.")
    if unmatched:
        print(f"{len(unmatched)} sections had NO IEA mapping row found: "
              f"{', '.join(unmatched[:20])}{' ...' if len(unmatched) > 20 else ''}")
        print("(Check these manually — some may be combined entries like "
              "'132(1) and 131(2)' that the scraper's regex didn't catch.)")

    fieldnames = ["chapter", "section_no", "title", "full_text",
                  "iea_equivalent", "iea_comparison_notes"]
    with open(f"{args.out}.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(final_rows)
    with open(f"{args.out}.json", "w", encoding="utf-8") as f:
        json.dump(final_rows, f, ensure_ascii=False, indent=2)
    with open(f"{args.out}.jsonl", "w", encoding="utf-8") as f:
        for r in final_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"\nSaved final unified dataset: {args.out}.csv / .json / .jsonl "
          f"({len(final_rows)} rows, {len(fieldnames)} columns)")


if __name__ == "__main__":
    main()
