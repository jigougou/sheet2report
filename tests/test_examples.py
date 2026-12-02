"""Runnable examples and regression coverage for nonnumeric count columns."""

import json
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

from sheet2report.analyze import analyze
from sheet2report.config import Metric, ReportConfig
from sheet2report.load import clean, load_table
from sheet2report.sample import (
    make_expense_sample,
    make_orders_sample,
    make_tickets_sample,
)

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = [
    ("sales", "examples/sales_sample.xlsx", "examples/config.yaml"),
    ("orders", "examples/orders/data.csv", "examples/orders/config.yaml"),
    ("expenses", "examples/expenses/data.csv", "examples/expenses/config.yaml"),
    ("tickets", "examples/tickets/data.csv", "examples/tickets/config.yaml"),
]
GENERATORS = [
    (make_orders_sample, "orders"),
    (make_expense_sample, "expenses"),
    (make_tickets_sample, "tickets"),
]


@pytest.mark.parametrize(("name", "data", "config"), EXAMPLES)
def test_example_cli(tmp_path, name, data, config):
    output = tmp_path / name
    result = subprocess.run(
        [sys.executable, "-m", "sheet2report", "run", data, "-c", config, "-o", str(output)],
        cwd=ROOT, capture_output=True, text=True, timeout=180, check=False,
    )
    assert result.returncode == 0, result.stderr
    for filename in ("report.docx", "report.md", "report.html", "summary.txt"):
        assert (output / filename).stat().st_size > 0, filename
    facts = json.loads((output / "facts.json").read_text(encoding="utf-8"))
    cfg = ReportConfig.from_yaml(ROOT / config)
    raw = load_table(ROOT / data).drop_duplicates()
    assert facts["clean"]["rows_out"] == len(raw)
    dates = pd.to_datetime(raw[cfg.date_col])
    if cfg.period == "week":
        iso = dates.dt.isocalendar()
        labels = iso.year.astype(str) + "-W" + iso.week.astype(str).str.zfill(2)
        assert "2026-W01" in facts["periods"]
    else:
        labels = dates.dt.strftime("%Y-%m")
    for metric in cfg.metrics:
        expected = raw.groupby(labels)[metric.col].agg(metric.agg).sort_index()
        assert facts["totals"][metric.col] == [round(float(v), 2) for v in expected]
        assert facts["latest"]["values"][metric.col] == round(float(expected.iloc[-1]), 2)
        old, new = expected.iloc[-2:]
        assert facts["latest"]["mom_pct"][metric.col] == round((new - old) / old * 100, 1)


@pytest.mark.parametrize(("generate", "name"), GENERATORS)
def test_samples_reproducible_and_match_committed_data(tmp_path, generate, name):
    first = generate(tmp_path / "first.csv", seed=42)
    second = generate(tmp_path / "second.csv", seed=42)
    assert first.read_bytes() == second.read_bytes()
    assert first.read_bytes() == (ROOT / "examples" / name / "data.csv").read_bytes()
    other = generate(tmp_path / "other.csv", seed=17)
    assert first.read_bytes() != other.read_bytes()
    excel = generate(tmp_path / "sample.xlsx", seed=42)
    csv_data, excel_data = load_table(first), load_table(excel)
    cfg = ReportConfig.from_yaml(ROOT / "examples" / name / "config.yaml")
    csv_data[cfg.date_col] = pd.to_datetime(csv_data[cfg.date_col])
    pd.testing.assert_frame_equal(csv_data, excel_data, check_dtype=False)


def test_count_accepts_strings_and_ignores_null_without_dropping_rows():
    cfg = ReportConfig("计数周报", "日期", [Metric("编号", "count"), Metric("时长", "mean")],
                       ["渠道"], period="week")
    raw = pd.DataFrame({
        "日期": ["2020-12-28", "2021-01-03", "2021-01-04", "2021-01-05", "2021-01-06",
               "2021-01-07"],
        "编号": ["O001", "O002", "O003", None, "O004", "O005"],
        "时长": [10, 30, 60, 20, 40, "bad"],
        "渠道": ["A", "B", "A", "B", "A", "B"],
    })
    original = raw.copy(deep=True)
    df, report = clean(raw, cfg)
    pd.testing.assert_frame_equal(raw, original)
    assert report.bad_numbers == 1 and report.rows_out == 5
    assert df["编号"].dropna().tolist() == ["O001", "O002", "O003", "O004"]
    assert pd.isna(df.loc[3, "编号"])
    facts = analyze(df, cfg)
    assert facts["periods"] == ["2020-W53", "2021-W01"]
    assert facts["totals"] == {"编号": [2, 2], "时长": [20, 40]}
    assert facts["latest"]["mom_pct"] == {"编号": 0, "时长": 100}
    assert facts["by_dimension"]["渠道"] == [
        {"name": "A", "value": 2, "share_pct": 100},
        {"name": "B", "value": 0, "share_pct": 0},
    ]
