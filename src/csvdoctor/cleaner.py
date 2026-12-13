"""Portable pandas cleaner. The generated script includes this module verbatim."""

import csv
import io
import re
from pathlib import Path

import pandas as pd

GERMAN = re.compile(r"[+-]?(?:0|[1-9]\d*|[1-9]\d{0,2}(?:\.\d{3})+),\d+\Z")


def validate_size(data):
    if not data or len(data) > 20_000_000:
        raise ValueError("Choose a nonempty file under 20 MB.")


def worksheet_names(data):
    validate_size(data)
    with pd.ExcelFile(io.BytesIO(data), engine="openpyxl") as workbook:
        if not workbook.sheet_names:
            raise ValueError("The workbook has no worksheets.")
        return workbook.sheet_names


def load(data, name, sheet=None):
    validate_size(data)
    if name.lower().endswith(".xlsx"):
        frame = pd.read_excel(
            io.BytesIO(data),
            engine="openpyxl",
            sheet_name=0 if sheet is None else sheet,
            dtype=str,
            keep_default_na=False,
            header=None,
            nrows=100002,
        )
        if frame.empty:
            raise ValueError("The selected worksheet is empty.")
        header = frame.iloc[0].tolist()
        frame = frame.iloc[1:].reset_index(drop=True)
    elif name.lower().endswith(".csv"):
        text = data.decode("utf-8-sig")
        try:
            delim = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|").delimiter
        except csv.Error:
            if any(d in text.splitlines()[0] for d in ",;\t|"):
                raise ValueError("Ambiguous CSV delimiter.")
            delim = ","
        stream = csv.reader(io.StringIO(text, newline=""), delimiter=delim, strict=True)
        header = next(stream, [])
        rows = []
        for i, row in enumerate(stream, 2):
            if not row:
                continue
            if len(row) != len(header):
                raise ValueError(f"CSV record {i} has the wrong number of fields.")
            if len(rows) >= 100000:
                raise ValueError("Limit: 100,000 rows.")
            rows.append(row)
        frame = pd.DataFrame(rows, columns=header)
    else:
        raise ValueError("Choose a UTF-8 CSV or .xlsx workbook.")
    if (
        not header
        or any(not str(h).strip() for h in header)
        or len(set(header)) != len(header)
    ):
        raise ValueError("Column headers must be nonempty and unique.")
    if len(frame) > 100000 or len(header) > 256:
        raise ValueError("Limit: 100,000 rows and 256 columns.")
    frame.columns = header
    return frame.fillna("").astype(str)


def clean(frame, plan):
    if list(frame.columns) != plan["columns"]:
        raise ValueError("Input headers do not match this reviewed plan.")
    result = frame.copy()
    if plan["trim"]:
        for col in result:
            result[col] = result[col].str.strip()
    for col, variants in plan["categories"].items():
        result[col] = result[col].replace(variants)
    for col in plan["numbers"]:
        result[col] = result[col].map(
            lambda v: (
                v.strip().replace(".", "").replace(",", ".")
                if GERMAN.fullmatch(v.strip())
                else v
            )
        )
    if plan["duplicates"]:
        result = result.drop_duplicates(ignore_index=True)
    return result


def run_plan(plan):
    import argparse

    parser = argparse.ArgumentParser(description="Apply the reviewed CSV Doctor plan.")
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve() or args.output.exists():
        parser.error("Choose a new output file; never overwrite the input.")
    clean(
        load(args.input.read_bytes(), args.input.name, plan.get("sheet")), plan
    ).to_csv(args.output, index=False)
