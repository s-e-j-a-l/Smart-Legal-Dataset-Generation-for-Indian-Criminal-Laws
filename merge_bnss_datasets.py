"""
Merge script — produces ONE final BNSS dataset
==================================================
Combines:
  1. bnss_dataset.csv        (chapter, section_no, title, full_text)
     — from scrape_bnss.py
  2. bnss_crpc_mapping.csv   (bnss_section, bnss_section_base,
                               crpc_section, subject, comparison_notes)
     — from scrape_crpc_mapping.py

...into a single file: bnss_final_dataset.csv

Same grouping logic as the BNS merge: one BNSS section can have several
CrPC-mapping subsection rows (e.g. "2" has 2(1)(a), 2(1)(b), ... as
separate mapping rows), so this groups by bnss_section_base and combines
them into one row per BNSS section — same grain as your main dataset.

FINAL COLUMNS
---------------
  chapter                 from bnss_dataset.csv
  section_no               from bnss_dataset.csv
  title                    from bnss_dataset.csv
  full_text                from bnss_dataset.csv
  crpc_equivalent          all CrPC section(s) mapped to this BNSS section,
                            joined with "; " (e.g. "375" or "41; 41A")
  crpc_comparison_notes    the mapping table's notes for each subsection,
                            labeled and joined

USAGE
-------
  python merge_bnss_datasets.py \\
      --bnss bnss_dataset.csv \\
      --crpc bnss_crpc_mapping.csv \\
      --out bnss_final_dataset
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
    parser.add_argument("--bnss", default="bnss_dataset.csv")
    parser.add_argument("--crpc", default="bnss_crpc_mapping.csv")
    parser.add_argument("--out", default="bnss_final_dataset")
    args = parser.parse_args()

    print(f"Loading {args.bnss} ...")
    bnss_rows = load_csv(args.bnss)
    print(f"  {len(bnss_rows)} BNSS sections loaded.")

    print(f"Loading {args.crpc} ...")
    crpc_rows = load_csv(args.crpc)
    print(f"  {len(crpc_rows)} CrPC mapping rows loaded.")

    by_base = defaultdict(list)
    for row in crpc_rows:
        by_base[row["bnss_section_base"]].append(row)

    matched = 0
    unmatched = []

    final_rows = []
    for row in bnss_rows:
        section_no = row["section_no"].strip()
        crpc_group = by_base.get(section_no, [])

        if crpc_group:
            matched += 1
            crpc_sections = [r["crpc_section"] for r in crpc_group if r["crpc_section"] and r["crpc_section"] != "-"]
            crpc_equivalent = "; ".join(dict.fromkeys(crpc_sections)) if crpc_sections else "-"

            note_parts = [f"[{r['bnss_section']}] {r['comparison_notes']}" for r in crpc_group if r["comparison_notes"]]
            crpc_notes = " | ".join(note_parts)
        else:
            unmatched.append(section_no)
            crpc_equivalent = ""
            crpc_notes = ""

        final_rows.append({
            "chapter": row.get("chapter", ""),
            "section_no": section_no,
            "title": row.get("title", ""),
            "full_text": row.get("full_text", ""),
            "crpc_equivalent": crpc_equivalent,
            "crpc_comparison_notes": crpc_notes,
        })

    print(f"\nMatched {matched}/{len(bnss_rows)} BNSS sections to a CrPC mapping.")
    if unmatched:
        print(f"{len(unmatched)} sections had NO CrPC mapping row found: "
              f"{', '.join(unmatched[:20])}{' ...' if len(unmatched) > 20 else ''}")
        print("(These need manual review — check whether the source table just "
              "skipped them, the same way BNS Section 132 was silently missing.)")

    fieldnames = ["chapter", "section_no", "title", "full_text",
                  "crpc_equivalent", "crpc_comparison_notes"]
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
