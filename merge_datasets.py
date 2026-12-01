"""
Merge script — produces ONE final BNS dataset
================================================
Combines:
  1. bns_dataset_advocatekhoj.csv  (chapter, section_no, title, full_text)
     — from scrape_advocatekhoj.py
  2. bns_ipc_mapping.csv  (bns_section, bns_section_base, ipc_section, notes)
     — from scrape_ipc_mapping.py

...into a single file: bns_final_dataset.csv

One BNS section (e.g. "70") often has several subsection rows in the IPC
mapping table (70(1), 70(2)), each with its own IPC section. This script
joins on bns_section_base == section_no, and AGGREGATES all of that
section's IPC mappings into one place, so the final dataset still has
exactly one row per BNS section — matching your main dataset's grain.

FINAL COLUMNS
---------------
  chapter            from advocatekhoj dataset
  section_no          from advocatekhoj dataset
  title               from advocatekhoj dataset
  full_text           from advocatekhoj dataset
  ipc_equivalent      all IPC section(s) mapped to this BNS section,
                       joined with "; " (e.g. "375" or "376(1); 376(2)")
  ipc_comparison_notes  the mapping table's notes for each subsection,
                         labeled and joined (e.g. "[63] Rape definition...")

Sections with no IPC mapping row at all (shouldn't happen often, but the
source table isn't 100% complete) get "" in both new columns — not
dropped from the dataset.

USAGE
-------
  python merge_datasets.py \\
      --bns bns_dataset_advocatekhoj.csv \\
      --ipc bns_ipc_mapping.csv \\
      --out bns_final_dataset
"""

import argparse
import csv
from collections import defaultdict


def load_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bns", default="bns_dataset_advocatekhoj.csv",
                         help="Main BNS dataset (chapter/section_no/title/full_text)")
    parser.add_argument("--ipc", default="bns_ipc_mapping.csv",
                         help="IPC mapping table (bns_section/bns_section_base/ipc_section/notes)")
    parser.add_argument("--out", default="bns_final_dataset")
    args = parser.parse_args()

    print(f"Loading {args.bns} ...")
    bns_rows = load_csv(args.bns)
    print(f"  {len(bns_rows)} BNS sections loaded.")

    print(f"Loading {args.ipc} ...")
    ipc_rows = load_csv(args.ipc)
    print(f"  {len(ipc_rows)} IPC mapping rows loaded.")

    # Group IPC mapping rows by base section number
    by_base = defaultdict(list)
    for row in ipc_rows:
        by_base[row["bns_section_base"]].append(row)

    matched = 0
    unmatched = []

    final_rows = []
    for row in bns_rows:
        section_no = row["section_no"].strip()
        ipc_group = by_base.get(section_no, [])

        if ipc_group:
            matched += 1
            ipc_sections = [r["ipc_section"] for r in ipc_group if r["ipc_section"]]
            ipc_equivalent = "; ".join(dict.fromkeys(ipc_sections))  # dedupe, keep order

            note_parts = [f"[{r['bns_section']}] {r['notes']}" for r in ipc_group if r["notes"]]
            ipc_notes = " | ".join(note_parts)
        else:
            unmatched.append(section_no)
            ipc_equivalent = ""
            ipc_notes = ""

        final_rows.append({
            "chapter": row.get("chapter", ""),
            "section_no": section_no,
            "title": row.get("title", ""),
            "full_text": row.get("full_text", ""),
            "ipc_equivalent": ipc_equivalent,
            "ipc_comparison_notes": ipc_notes,
        })

    print(f"\nMatched {matched}/{len(bns_rows)} BNS sections to an IPC mapping.")
    if unmatched:
        print(f"{len(unmatched)} sections had NO IPC mapping found: "
              f"{', '.join(unmatched[:20])}{' ...' if len(unmatched) > 20 else ''}")

    fieldnames = ["chapter", "section_no", "title", "full_text",
                  "ipc_equivalent", "ipc_comparison_notes"]
    with open(f"{args.out}.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(final_rows)

    import json
    with open(f"{args.out}.json", "w", encoding="utf-8") as f:
        json.dump(final_rows, f, ensure_ascii=False, indent=2)
    with open(f"{args.out}.jsonl", "w", encoding="utf-8") as f:
        for r in final_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"\nSaved final unified dataset: {args.out}.csv / .json / .jsonl "
          f"({len(final_rows)} rows, {len(fieldnames)} columns)")


if __name__ == "__main__":
    main()
