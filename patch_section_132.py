"""
Patch script — inserts the missing BNS Section 132
=======================================================
Your scraped dataset silently skipped Section 132 during the original
scrape_advocatekhoj.py run (jumps straight from 131 to 133). This is a
real, legitimate BNS section — not a gap in the Act's own numbering —
verified against multiple independent sources (vidhijudicial.com,
devgan.in/bns, vakeel360.com's IPC-to-BNS mapping).

Section 132: "Assault or criminal force to deter public servant from
discharge of his duty" — corresponds to old IPC Section 353.

This inserts the row in the correct position (between 131 and 133) and
fills EVERY column your pipeline produces, so the row is consistent with
the rest of your dataset rather than being a half-filled patch.

USAGE
-------
  python patch_section_132.py bns_final_dataset.csv
  (inserts the row in place and overwrites the file; use --out to write
   elsewhere instead)
"""

import argparse
import csv

FULL_TEXT_132 = (
    "132. Assault or criminal force to deter public servant from discharge of his duty.\n"
    "Whoever assaults or uses criminal force to any person being a public servant in "
    "the execution of his duty as such public servant, or with intent to prevent or "
    "deter that person from discharging his duty as such public servant, or in "
    "consequence of anything done or attempted to be done by such person in the "
    "lawful discharge of his duty as such public servant, shall be punished with "
    "imprisonment of either description for a term which may extend to two years, "
    "or with fine, or with both."
)

NEW_ROW = {
    "chapter": "Chapter VI - Of Offences Affecting The Human Body",
    "section_no": "132",
    "title": "Assault or criminal force to deter public servant from discharge of his duty",
    "full_text": FULL_TEXT_132,
    "ipc_equivalent": "353",
    "ipc_comparison_notes": "[132] Assault or criminal force to deter public servant from discharge of duty. No substantive change — punishment remains imprisonment up to 2 years, or fine, or both.",
    "punishment_death": "No",
    "punishment_life": "No",
    "imprisonment_min": "",
    "imprisonment_max": "2 year(s)",
    "fine_mentioned": "Yes",
    "fine_amount": "",
    "community_service": "No",
    "punishment_raw_text": "Whoever assaults or uses criminal force to any person being a public servant in the execution of his duty as such public servant, or with intent to prevent or deter that person from discharging his duty as such public servant, or in consequence of anything done or attempted to be done by such person in the lawful discharge of his duty as such public servant, shall be punished with imprisonment of either description for a term which may extend to two years, or with fine, or with both.",
    "offence_category": "Offences Against the Human Body",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input_csv")
    parser.add_argument("--out", default=None, help="Output path (default: overwrite input)")
    args = parser.parse_args()

    with open(args.input_csv, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = list(reader)

    if any(r["section_no"] == "132" for r in rows):
        print("Section 132 is already present — no changes made.")
        return

    # Find the correct insertion point: right after section 131
    insert_at = None
    for i, r in enumerate(rows):
        if r["section_no"] == "131":
            insert_at = i + 1
            break

    if insert_at is None:
        print("[!] Could not find section 131 to insert after — appending at the end instead. "
              "Check manually that ordering is still correct.")
        insert_at = len(rows)

    # Only include columns that actually exist in this file (in case you're
    # running this before or after the punishment/taxonomy steps).
    row_to_insert = {col: NEW_ROW.get(col, "") for col in fieldnames}
    rows.insert(insert_at, row_to_insert)

    out_path = args.out or args.input_csv
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Inserted Section 132 at position {insert_at} (between 131 and 133).")
    print(f"Dataset now has {len(rows)} rows.")
    print(f"Saved to {out_path}")


if __name__ == "__main__":
    main()
