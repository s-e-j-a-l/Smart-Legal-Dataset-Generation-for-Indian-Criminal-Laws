"""
Patch script — fills 7 known IPC-mapping gaps in bns_final_dataset.csv
=========================================================================
These 7 BNS sections came back with an empty ipc_equivalent from the
automated scrape not because they lack an IPC equivalent, but because of
two specific, now-diagnosed issues:

  - Section 97: the source page prints "97." (with a trailing period)
    instead of "97 " — the scraper's regex required whitespace right
    after the digits, so this row was silently skipped. (Fixed in the
    current scrape_ipc_mapping.py for future re-runs, but doesn't fix
    data you've already scraped — hence this patch.)

  - Sections 118, 119, 120, 190, 191, 192: the source webpage itself is
    missing the BNS section number on these specific rows (a content
    gap in bnblegal.com's article, not a scraper bug) — the IPC number
    just appears with no BNS prefix at all, so there was nothing for
    any parser to anchor on.

Values below are cross-checked against the official Kerala Prisons Dept.
BNS<->IPC comparison PDF (a second, independent authoritative source):
  https://www.keralaprisons.gov.in/userfiles/act-and-rules/comparison_summary_BNS_to_IPC.pdf

USAGE
-------
  python patch_missing_ipc.py bns_final_dataset.csv
  (overwrites the file in place after printing what it changed; use
   --out to write to a different file instead)
"""

import argparse
import csv

PATCHES = {
    "97":  ("369", "[97] Kidnapping or abducting child under ten years with intent to steal from its person. No change."),
    "118": ("324; 326", "[118] Voluntarily causing hurt or grievous hurt by dangerous weapons or means. Fine increased to Rs. 20,000; mandatory minimum imprisonment of 1 year added for grievous hurt variant."),
    "119": ("327; 329", "[119] Voluntarily causing hurt or grievous hurt to extort property, or to constrain to an illegal act. Words 'any purpose referred to in sub-section (1)' added."),
    "120": ("330; 331", "[120] Voluntarily causing hurt or grievous hurt to extort confession, or to compel restoration of property. Words 'any purpose referred to in sub-section (1)' added."),
    "190": ("149", "[190] Every member of unlawful assembly guilty of offence committed in prosecution of common object. No change."),
    "191": ("146; 147; 148", "[191] Rioting - offence defined, punishment for rioting, and being armed with a deadly weapon. Upper limit of imprisonment for the armed variant increased from 3 to 5 years."),
    "192": ("153", "[192] Wantonly giving provocation with intent to cause riot. No change."),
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

    patched = 0
    for row in rows:
        sec = row["section_no"].strip()
        if sec in PATCHES and not row["ipc_equivalent"].strip():
            ipc_val, note = PATCHES[sec]
            row["ipc_equivalent"] = ipc_val
            row["ipc_comparison_notes"] = note
            patched += 1
            print(f"Patched section {sec}: ipc_equivalent = {ipc_val}")

    print(f"\nPatched {patched} row(s) out of {len(PATCHES)} known gaps "
          f"(fewer than {len(PATCHES)} means some were already filled or not found).")

    out_path = args.out or args.input_csv
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Saved to {out_path}")


if __name__ == "__main__":
    main()
