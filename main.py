#!/usr/bin/env python3
"""
Data Cleaner — Clean messy CSV files into a tidy CSV/Excel-ready file
=====================================================================

A third portfolio demo for freelance data-cleaning work.
It shows the entry-level service clients ask for most often:
"take this messy spreadsheet, clean it, and give me a tidy file
I can use in Excel or Google Sheets."

What it does:
  - Trims extra whitespace from every text value
  - Standardizes column names to snake_case
    (e.g. "Customer Name" -> "customer_name")
  - Removes exact duplicate rows (after trimming/cleaning)
  - Standardizes dates to YYYY-MM-DD (accepts DD/MM/YYYY
    and YYYY-MM-DD in the input)
  - Normalizes emails to lowercase and phones to digits only
  - Reports missing values per column — it never invents data
    to fill a blank cell; blanks stay blank in the output
  - Saves a clean CSV, and optionally an .xlsx file too

Usage:
    pip install -r requirements.txt
    python3 main.py
    python3 main.py --input data/messy_sample.csv --output data/clean_sample.csv
    python3 main.py --excel                # also write clean_sample.xlsx
    python3 main.py --excel data/out.xlsx  # also write to a chosen .xlsx path

Output:
    data/clean_sample.csv — clean columns, no duplicates, ISO dates
"""

import argparse
import re
import sys
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT = BASE_DIR / "data" / "messy_sample.csv"
DEFAULT_OUTPUT = BASE_DIR / "data" / "clean_sample.csv"

# Columns handled by name after snake_case standardisation.
# Anything else is still trimmed and kept as-is.
DATE_COLUMNS = {"order_date", "date", "created_at", "purchase_date"}
EMAIL_COLUMNS = {"email", "e_mail", "email_address"}
PHONE_COLUMNS = {"phone", "telephone", "phone_number", "mobile"}


def to_snake_case(name):
    """Turn a messy column name into snake_case."""
    name = str(name).strip().lower()
    name = re.sub(r"[^a-z0-9]+", "_", name)
    return name.strip("_")


def clean_phone(value):
    """Keep only digits (and a leading +) from a phone number."""
    if pd.isna(value):
        return value
    text = str(value).strip()
    if text.startswith("+"):
        return "+" + re.sub(r"\D", "", text)
    return re.sub(r"\D", "", text)


def clean_frame(df):
    """Clean a DataFrame. Returns (cleaned_df, report_dict)."""
    report = {"rows_in": len(df)}

    # 1. Standardize column names to snake_case.
    df = df.rename(columns={c: to_snake_case(c) for c in df.columns})

    # 2. Trim whitespace from every text value.
    for col in df.columns:
        if df[col].dtype == object:
            df[col] = df[col].apply(
                lambda v: v.strip() if isinstance(v, str) else v
            )

    # 3. Normalize emails to lowercase, phones to digits only.
    for col in df.columns:
        if col in EMAIL_COLUMNS:
            df[col] = df[col].apply(
                lambda v: v.lower() if isinstance(v, str) else v
            )
        elif col in PHONE_COLUMNS:
            df[col] = df[col].apply(clean_phone)

    # 4. Standardize dates to YYYY-MM-DD (day-first, as in Brazil).
    for col in df.columns:
        if col in DATE_COLUMNS:
            parsed = pd.to_datetime(df[col], dayfirst=True, format="mixed", errors="coerce")
            unparsed = df[col].notna() & parsed.isna()
            report[f"unparsed_dates_in_{col}"] = int(unparsed.sum())
            df[col] = parsed.dt.strftime("%Y-%m-%d")

    # 5. Title-case names/cities/products for a tidy look.
    for col in df.columns:
        if col in {"customer_name", "name", "city", "product"}:
            df[col] = df[col].apply(
                lambda v: v.title() if isinstance(v, str) else v
            )

    # 6. Report missing values explicitly — never invent data.
    report["missing_values"] = {
        col: int(df[col].isna().sum())
        for col in df.columns
        if int(df[col].isna().sum()) > 0
    }

    # 7. Remove exact duplicate rows (after all cleaning above).
    before = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    report["duplicates_removed"] = before - len(df)
    report["rows_out"] = len(df)
    return df, report


def main():
    parser = argparse.ArgumentParser(description="Clean a messy CSV into a tidy CSV.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT,
                        help=f"Messy input CSV (default {DEFAULT_INPUT}).")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT,
                        help=f"Clean output CSV (default {DEFAULT_OUTPUT}).")
    parser.add_argument("--excel", nargs="?", const=True, default=None,
                        help="Also write an .xlsx file: use --excel for "
                             "<output>.xlsx, or --excel <path> for a chosen path.")
    args = parser.parse_args()

    if not args.input.exists():
        print(f"Error: input file not found: {args.input}", file=sys.stderr)
        sys.exit(1)

    try:
        df = pd.read_csv(args.input, dtype=str, keep_default_na=True)
    except Exception as exc:
        print(f"Error: could not read {args.input}: {exc}", file=sys.stderr)
        sys.exit(1)

    cleaned, report = clean_frame(df)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    cleaned.to_csv(args.output, index=False, encoding="utf-8")

    excel_path = None
    if args.excel is not None:
        excel_path = (
            args.output.with_suffix(".xlsx")
            if args.excel is True
            else Path(args.excel)
        )
        excel_path.parent.mkdir(parents=True, exist_ok=True)
        cleaned.to_excel(excel_path, index=False)

    print(f"Input:  {args.input} ({report['rows_in']} rows)")
    print(f"Output: {args.output} ({report['rows_out']} rows)")
    print(f"Duplicates removed: {report['duplicates_removed']}")
    if report["missing_values"]:
        print("Missing values (left blank, not invented):")
        for col, count in report["missing_values"].items():
            print(f"  - {col}: {count}")
    else:
        print("Missing values: none")
    for key, count in report.items():
        if key.startswith("unparsed_dates_in_") and count:
            print(f"Warning: {count} date(s) in {key} could not be parsed and were left blank.")
    if excel_path is not None:
        print(f"Excel:  {excel_path}")
    print(f"Columns: {', '.join(cleaned.columns)}")


if __name__ == "__main__":
    main()
