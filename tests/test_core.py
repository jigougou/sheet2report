"""Additional regression coverage for data loss, period boundaries and numeric claims."""

from types import SimpleNamespace

import pandas as pd
import pytest

from sheet2report.analyze import analyze
from sheet2report.config import Metric, ReportConfig
from sheet2report.load import clean
from sheet2report.narrative import check_numbers, write_narrative
from sheet2report.render import render_docx, render_html
from sheet2report.summary import make_summary


def config(**kwargs):
    return ReportConfig(title="测试报表", date_col="日期",
                        metrics=[Metric("金额", unit="元")], dimensions=["门店"], **kwargs)


def test_clean_counts_rows_once_and_keeps_input_unchanged():
    raw = pd.DataFrame({
        "日期": ["2026-01-01", "2026-01-01", "broken", "2026-02-01", "2026-02-02", None, "2026-02-03"],
        "金额": [10, 10, 99, "bad", float("inf"), None, 0],
        "门店": ["A", "A", "B", "C", "D", None, "E"],
    })
    original = raw.copy(deep=True)
    df, report = clean(raw, config())
    assert report.to_dict() == {"rows_in": 7, "rows_out": 2, "duplicates": 1,
                                "bad_dates": 2, "bad_numbers": 2}
    assert df["金额"].tolist() == [10, 0]
    assert df.attrs["clean_report"] == report.to_dict()
    pd.testing.assert_frame_equal(raw, original)


def test_iso_week_uses_iso_year_and_real_previous_week():
    raw = pd.DataFrame({"日期": ["2020-12-28", "2021-01-03", "2021-01-04"],
                        "金额": [10, 20, 60], "门店": ["A", "B", "A"]})
    cfg = config(period="week")
    df, _ = clean(raw, cfg)
    facts = analyze(df, cfg)
    assert facts["periods"] == ["2020-W53", "2021-W01"]
    assert facts["totals"]["金额"] == [30, 60]
    assert facts["latest"]["mom_pct"]["金额"] == 100


@pytest.mark.parametrize(("dates", "values"), [
    (["2026-01-01", "2026-03-01"], [10, 20]),
    (["2026-01-01", "2026-02-01"], [0, 20]),
])
def test_missing_or_zero_previous_period(dates, values):
    cfg = config()
    df, _ = clean(pd.DataFrame({"日期": dates, "金额": values, "门店": "A"}), cfg)
    assert analyze(df, cfg)["latest"]["mom_pct"]["金额"] is None


def test_mean_count_and_missing_dimension():
    cfg = ReportConfig("统计", "日期", [Metric("均值", "mean"), Metric("计数", "count")], ["门店"])
    raw = pd.DataFrame({"日期": ["2026-01-01", "2026-01-02", "2026-02-01"],
                        "均值": [10, 30, 60], "计数": [1, 2, 3], "门店": ["A", "B", None]})
    df, _ = clean(raw, cfg)
    facts = analyze(df, cfg)
    assert facts["totals"] == {"均值": [20, 60], "计数": [2, 1]}
    assert facts["latest"]["mom_pct"] == {"均值": 200, "计数": -50}
    assert facts["by_dimension"]["门店"][0]["name"] == "未填写"
    assert facts["by_dimension"]["门店"][0]["share_pct"] is None


def test_numeric_guard_does_not_round_both_sides_or_consume_dates():
    facts = {"a": 12.3, "b": 52340.5, "c": -31.25, "nested": [59.2, True]}
    assert check_numbers("12.3 2026-10；52,340.5 元；5.23 万；−31.25；2026-W43；前3名", facts) == []
    assert check_numbers("12.4%，0.2 万，-31.3%，11", facts) == ["12.4", "0.2 万", "-31.3", "11"]
    assert check_numbers("5.23405e4", facts) == []
    assert check_numbers("1e999999", facts) == ["1e999999"]
    assert check_numbers("2026 年 10 月 1 日，2026-W43", facts) == []
    assert check_numbers("37.5月", facts) == ["37.5"]


def test_retry_receives_feedback_and_failures_use_template():
    cfg = config()
    df, _ = clean(pd.DataFrame({"日期": ["2026-10-01"], "金额": [123.45], "门店": ["分店12345"]}), cfg)
    facts = analyze(df, cfg)
    calls = []

    class Retry:
        def chat(self, messages):
            calls.append(messages)
            return SimpleNamespace(text="增长 999.9%" if len(calls) == 1 else "金额 123.45 元。")

    assert write_narrative(facts, cfg, Retry()) == "金额 123.45 元。"
    assert len(calls) == 2 and "999.9" in calls[1][-1]["content"]
    assert len(calls[0]) == 2

    class Broken:
        def chat(self, messages):
            raise RuntimeError("provider unavailable")

    assert check_numbers(write_narrative(facts, cfg, Broken()), facts) == []
    assert len(make_summary(facts, cfg)) <= 300


def test_render_escapes_external_html_and_word_starts_with_title(tmp_path):
    import docx

    cfg = config()
    df, _ = clean(pd.DataFrame({"日期": ["2026-10-01"], "金额": [100], "门店": ["<script>evil</script>"]}), cfg)
    facts = analyze(df, cfg)
    html_path = tmp_path / "report.html"
    render_html(facts, "<img src=x onerror=alert(1)>", [], cfg, html_path)
    html = html_path.read_text(encoding="utf-8")
    assert "<script>evil</script>" not in html and "&lt;script&gt;" in html
    assert "<img src=x" not in html
    word = tmp_path / "report.docx"
    render_docx(facts, "说明", [], cfg, word)
    assert docx.Document(word).paragraphs[0].text == cfg.title
