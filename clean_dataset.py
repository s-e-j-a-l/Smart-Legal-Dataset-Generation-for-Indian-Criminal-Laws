"""
Post-processing for the scraped BNS dataset.

Usage:
    python clean_dataset.py bns_dataset.csv

Does:
  - Drops exact-duplicate rows
  - Strips stray whitespace/newlines from every field
  - Normalizes section numbers (e.g. "Section 4" -> "4", "4." -> "4")
  - Flags rows with missing title/text so you can spot scraper gaps
  - Prints a quick summary (row count, chapters found, rows missing text)
  - Writes out `<input>_clean.csv` and `<input>_clean.jsonl`
"""

import argparse
import json
import re
import sys

import pandas as pd


def normalize_section_no(val: str) -> str:
    if not isinstance(val, str):
        return val
    val = val.strip()
    val = re.sub(r"(?i)^section\s*", "", val)
    val = val.rstrip(".")
    return val.strip()


def clean(df: pd.DataFrame) -> pd.DataFrame:
    # Strip whitespace on all string columns
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].astype(str).str.strip()
        df[col] = df[col].replace({"nan": "", "None": ""})

    if "section_no" in df.columns:
        df["section_no"] = df["section_no"].apply(normalize_section_no)

    before = len(df)
    df = df.drop_duplicates(subset=[c for c in ("section_no", "title") if c in df.columns])
    after = len(df)
    if before != after:
        print(f"Dropped {before - after} duplicate rows.")

    return df.reset_index(drop=True)


def summarize(df: pd.DataFrame) -> None:
    print(f"\nTotal rows: {len(df)}")
    if "chapter" in df.columns:
        n_chapters = df["chapter"].nunique()
        print(f"Distinct chapters: {n_chapters}")
    if "full_text" in df.columns:
        missing_text = (df["full_text"] == "").sum()
        print(f"Rows with empty full_text: {missing_text} "
              f"({missing_text / len(df):.1%})" if len(df) else "")
        if missing_text:
            print("  -> These likely mean DETAIL_TEXT_SELECTOR (or the click-reveal "
                  "logic) needs adjusting for those specific pages.")
    if "title" in df.columns:
        missing_title = (df["title"] == "").sum()
        print(f"Rows with empty title: {missing_title}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input_csv")
    parser.add_argument("--out-prefix", default=None)
    args = parser.parse_args()

    df = pd.read_csv(args.input_csv, dtype=str, keep_default_na=False)
    print(f"Loaded {len(df)} rows from {args.input_csv}")

    df = clean(df)
    summarize(df)

    prefix = args.out_prefix or args.input_csv.rsplit(".", 1)[0] + "_clean"
    df.to_csv(f"{prefix}.csv", index=False)
    with open(f"{prefix}.jsonl", "w", encoding="utf-8") as f:
        for row in df.to_dict(orient="records"):
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"\nSaved cleaned dataset to {prefix}.csv and {prefix}.jsonl")


if __name__ == "__main__":
    main()
