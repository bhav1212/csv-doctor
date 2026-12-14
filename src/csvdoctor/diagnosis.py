import inspect
import json
import re
from collections import Counter, defaultdict
from datetime import datetime

import pandas as pd

from . import cleaner

EXAMPLE = b"""item;category;price;delivery_date;weight;count
001;Books;1.234,56;2025-03-01;1 kg;10
002;books;12,50;2025-03-02;500 g;11
002;books;12,50;2025-03-02;500 g;11
003; Books ;4,20;2025-02-31;1 kg;10
004;;5,00;2025-03-04;750 g;12
005;Books;5,25;2025-03-05;1 kg;999
"""
CHOICES = ("trim", "categories", "numbers", "duplicates")


def profile(frame, *, samples=None):
    """Optionally collect up to five row positions per finding outside the report."""
    frame = frame.reset_index(drop=True)
    issues = []
    groups = {}
    numbers = []

    def add(col, kind, level, positions, detail):
        if samples is not None:
            samples.append(positions[:5].tolist())
        issues.append(
            dict(
                column=col,
                issue=kind,
                severity=level,
                count=len(positions),
                explanation=detail,
            )
        )

    dup = frame.index[frame.duplicated()]
    if len(dup):
        add(
            "(rows)",
            "duplicates",
            "review",
            dup,
            "Exact repeated rows. Repeated observations may be legitimate.",
        )
    for col in frame:
        values = frame[col]
        stripped = values.str.strip()
        non = stripped[stripped != ""]
        missing = frame.index[stripped == ""]
        if len(missing):
            add(
                col,
                "missing",
                "warning",
                missing,
                "Blank cells; no values will be invented.",
            )
        whitespace = frame.index[values != stripped]
        if len(whitespace):
            add(
                col,
                "whitespace",
                "info",
                whitespace,
                "Leading or trailing whitespace changes exact matches.",
            )
        if non.empty:
            continue
        parsed = non.map(lambda v: bool(cleaner.GERMAN.fullmatch(v)))
        if parsed.any():
            add(
                col,
                "German number format",
                "review",
                non.index[parsed],
                "Comma decimals and optional thousands dots; conversion is opt-in.",
            )
            if (parsed | non.str.fullmatch(r"[+-]?(?:0|[1-9]\d*)")).all():
                numbers.append(col)
        grouped = defaultdict(Counter)
        for raw in values:
            if raw.strip() and len(raw) < 80 and re.search(r"[^\W\d_]", raw):
                grouped[raw.strip().casefold()][raw] += 1
        variants = {}
        for records in grouped.values():
            if len(records) > 1:
                preferred = sorted(
                    records, key=lambda s: (-records[s], s != s.strip(), s)
                )[0].strip()
                variants.update({raw: preferred for raw in records if raw != preferred})
        if variants:
            groups[col] = variants
            add(
                col,
                "category variants",
                "review",
                values.index[values.isin(variants)],
                "Labels differ only in case or surrounding whitespace; confirm they mean the same thing.",
            )
        dates = non.str.fullmatch(r"\d{4}-\d{2}-\d{2}|\d{1,2}\.\d{1,2}\.\d{4}")
        if dates.mean() >= 0.5 or re.search(r"date|datum", col, re.I):
            bad = []
            for position, value in non.items():
                for fmt in ("%Y-%m-%d", "%d.%m.%Y"):
                    try:
                        datetime.strptime(value, fmt)
                        break
                    except ValueError:
                        continue
                else:
                    bad.append(position)
            if bad:
                add(
                    col,
                    "invalid or unsupported dates",
                    "warning",
                    pd.Index(bad),
                    "Expected a real ISO date or German day.month.year; left unchanged.",
                )
        units = (
            non.str.extract(
                r"(?i)^[+-]?[\d.,]+\s*(kg|g|mg|lb|km|cm|m|ml|l|h|min|s)$", expand=False
            )
            .dropna()
            .str.lower()
        )
        if units.nunique() > 1:
            add(
                col,
                "mixed units",
                "warning",
                units.index,
                "Multiple unit labels: "
                + ", ".join(sorted(units.unique()))
                + ". No conversion is assumed.",
            )
        numeric = pd.to_numeric(
            non.map(
                lambda v: (
                    v.replace(".", "").replace(",", ".")
                    if cleaner.GERMAN.fullmatch(v)
                    else v
                )
            ),
            errors="coerce",
        )
        if len(numeric) >= 5 and numeric.notna().all():
            q1, q3 = numeric.quantile([0.25, 0.75])
            span = q3 - q1
            outliers = numeric.index[
                (numeric < q1 - 1.5 * span) | (numeric > q3 + 1.5 * span)
            ]
            if len(outliers):
                add(
                    col,
                    "possible outliers",
                    "review",
                    outliers,
                    "Outside the 1.5 IQR fences. These are review hints, not rows to delete.",
                )
    return {
        "rows": len(frame),
        "columns": list(frame),
        "issues": issues,
        "categories": groups,
        "numbers": numbers,
    }


def plan(report, selected):
    if set(selected) - set(CHOICES):
        raise ValueError("Unknown cleaning choice.")
    return {
        "columns": report["columns"],
        "trim": "trim" in selected,
        "duplicates": "duplicates" in selected,
        "categories": report["categories"] if "categories" in selected else {},
        "numbers": report["numbers"] if "numbers" in selected else [],
    }


def script(plan):
    return (
        inspect.getsource(cleaner)
        + "\n\nif __name__ == '__main__':\n    import json\n    run_plan(json.loads("
        + repr(json.dumps(plan, ensure_ascii=True))
        + "))\n"
    )
