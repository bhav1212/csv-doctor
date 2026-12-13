# CSV Doctor

![Status: alpha](https://img.shields.io/badge/status-alpha-205782)

Diagnose a table, choose the changes, and take home the exact runnable pandas script.

![Real synthetic table showing findings and a result preview](docs/demo.png)

## The problem

A cleaned spreadsheet without a recipe is hard to trust or reproduce. CSV Doctor separates warnings from transformations. It never silently imputes missing values, guesses units or drops an outlier.

## Features

Local CSV and `.xlsx` profiling; severity, counts and plain-language explanations for blanks, duplicates, case variants, whitespace, invalid dates, unusual numbers, unit mixes and German decimals (`1.234,56`). Export the JSON report, cleaned CSV and standalone Python code. Text identifiers keep their leading zeroes.

## Quickstart

With Git and [uv](https://docs.astral.sh/uv/):

```sh
git clone https://github.com/bhav1212/csv-doctor.git
cd csv-doctor
uv run --locked csv-doctor --example --out .work/demo --apply trim numbers duplicates
uv run --locked python .work/demo/clean.py .work/demo/example.csv .work/demo/replayed.csv
uv run --locked streamlit run app.py
```

Open <http://127.0.0.1:8501> and click **Run example**, or replace `--example` with `--input your-file.xlsx` in the CLI. Use a new output directory on subsequent runs. Without `--apply`, the output preserves all cell values and rows, not the original file formatting.

## Configuration and limits

No keys or model needed; nothing is uploaded. All decisions are deterministic. Optional transformations: `trim`, `categories` (case/space variants), `numbers` (German decimals in otherwise numeric columns), `duplicates` (exact rows after selected changes). Inspect the preview and script before applying to another table. Generated scripts require pandas and, for Excel, openpyxl.

UTF-8 CSV with a detected delimiter or a worksheet of `.xlsx`; select a sheet in the browser before profiling. The CLI defaults to the first sheet. Limits are 20 MB, 100,000 rows, 256 columns. Date checks recognize ISO and German numeric dates. IQR fences are a heuristic, not evidence that a row is wrong. Treat untrusted spreadsheet cells as untrusted when opening exported files in other programs.

## Architecture

```mermaid
flowchart LR
  Input[CSV or XLSX] --> Table[Pandas string table]
  Table --> Profile[Issue list]
  Profile --> Plan[Reviewed transformations]
  Plan --> Script[Standalone Python]
  Plan --> Output[Cleaned CSV]
```

## Roadmap

Per-column approval controls and explicit locale selection. No automatic unit conversion or imputation.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Use invented tables, never customer data.

## License

[MIT](LICENSE).
