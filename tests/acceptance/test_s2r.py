"""验收测试：表格进、报表出（sheet2report）。由总指挥编写，执行者不得修改。"""
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

from sheet2report.analyze import analyze
from sheet2report.config import Metric, ReportConfig
from sheet2report.load import clean, load_table
from sheet2report.narrative import check_numbers, write_narrative
from sheet2report.sample import make_sample

ROOT = Path(__file__).resolve().parents[2]


def cfg():
    return ReportConfig(
        title="门店销售月报", date_col="日期",
        metrics=[Metric(col="销售额", agg="sum", label="销售额", unit="元"),
                 Metric(col="销量", agg="sum", label="销量", unit="件")],
        dimensions=["门店", "品类"], period="month", top_n=3,
    )


@pytest.fixture()
def sample(tmp_path):
    p = tmp_path / "sales.xlsx"
    make_sample(p, months=6, seed=42)
    return p


def test_sample_deterministic(tmp_path, sample):
    p2 = tmp_path / "s2.xlsx"
    make_sample(p2, months=6, seed=42)
    a, b = pd.read_excel(sample), pd.read_excel(p2)
    assert list(a.columns) == ["日期", "门店", "品类", "商品", "渠道", "销量", "单价", "销售额"]
    assert a.equals(b) and len(a) > 300
    d = pd.to_datetime(a["日期"])
    assert d.min() >= pd.Timestamp("2026-05-01") and d.max() <= pd.Timestamp("2026-10-31")


def test_load_csv_gbk_and_clean(tmp_path):
    df = pd.DataFrame({"日期": ["2026-10-01", "2026-10-01", "坏日期", "2026-10-02"],
                       "门店": ["A", "A", "B", "B"], "品类": ["x"] * 4,
                       "销量": ["2", "2", "3", "abc"], "销售额": [10, 10, 20, 30]})
    p = tmp_path / "d.csv"
    df.to_csv(p, index=False, encoding="gbk")
    raw = load_table(p)
    assert len(raw) == 4
    out, rep = clean(raw, cfg())
    assert rep.rows_in == 4 and rep.duplicates == 1 and rep.bad_dates == 1 and rep.bad_numbers == 1
    assert rep.rows_out == len(out) == 1  # 4 行 − 1 重复 − 1 坏日期 − 1 坏数值
    assert pd.api.types.is_datetime64_any_dtype(out["日期"])


def test_analyze_matches_pandas(sample):
    df, _ = clean(load_table(sample), cfg())
    f = analyze(df, cfg())
    assert f["period"] == "month"
    assert f["periods"] == ["2026-05", "2026-06", "2026-07", "2026-08", "2026-09", "2026-10"]
    m = df.groupby(df["日期"].dt.strftime("%Y-%m"))["销售额"].sum()
    assert f["totals"]["销售额"] == [round(float(m[p]), 2) for p in f["periods"]]
    latest, prev = float(m["2026-10"]), float(m["2026-09"])
    assert f["latest"]["period"] == "2026-10"
    assert f["latest"]["values"]["销售额"] == round(latest, 2)
    assert f["latest"]["mom_pct"]["销售额"] == round((latest - prev) / prev * 100, 1)
    stores = f["by_dimension"]["门店"]
    assert len(stores) == 3
    oct_df = df[df["日期"].dt.strftime("%Y-%m") == "2026-10"]
    top = oct_df.groupby("门店")["销售额"].sum().sort_values(ascending=False)
    assert stores[0]["name"] == top.index[0] and stores[0]["value"] == round(float(top.iloc[0]), 2)
    assert stores[0]["share_pct"] == round(float(top.iloc[0]) / latest * 100, 1)
    assert f["clean"]["rows_out"] == len(df)


FACTS = {"periods": ["2026-09", "2026-10"],
         "latest": {"period": "2026-10", "values": {"销售额": 52340.5}, "mom_pct": {"销售额": 12.3}},
         "by_dimension": {"门店": [{"name": "门店A", "value": 31000.2, "share_pct": 59.2}]}}


def test_check_numbers():
    ok = "2026年10月销售额 52,340.5 元，环比增长 12.3%，其中门店A贡献 3.1 万元，占 59.2%。前 3 名如下。"
    assert check_numbers(ok, FACTS) == []
    bad = "10 月销售额 52340.5 元，环比增长 37.5%，门店A 达到 4.2 万元。"
    flagged = check_numbers(bad, FACTS)
    assert any("37.5" in x for x in flagged) and any("4.2" in x for x in flagged)
    assert not any("52340.5" in x for x in flagged)


class SeqLLM:
    def __init__(self, texts):
        self.texts, self.calls = list(texts), []

    def chat(self, messages, **kw):
        self.calls.append(messages)
        t = self.texts[min(len(self.calls), len(self.texts)) - 1]
        return type("R", (), {"text": t, "cost_cny": 0.0})()


def test_narrative_fallback_and_llm_guard(sample):
    df, _ = clean(load_table(sample), cfg())
    f = analyze(df, cfg())
    text = write_narrative(f, cfg(), llm=None)
    assert "2026-10" in text or "10 月" in text or "10月" in text
    assert check_numbers(text, f) == []

    liar = SeqLLM(["销售额暴涨 999.9%"])
    text2 = write_narrative(f, cfg(), llm=liar)
    assert len(liar.calls) == 2  # 发现编造数字 → 带反馈重试一次 → 仍不对就退回模板
    assert check_numbers(text2, f) == [] and "999.9" not in text2

    honest = SeqLLM([f"本月销售额 {f['latest']['values']['销售额']} 元。"])
    assert write_narrative(f, cfg(), llm=honest).startswith("本月销售额")


def test_cli_end_to_end(tmp_path, sample):
    cfg_file = ROOT / "examples" / "config.yaml"
    assert ReportConfig.from_yaml(cfg_file).date_col == "日期"
    out = tmp_path / "out"
    r = subprocess.run([sys.executable, "-m", "sheet2report", "run", str(sample), "-c", str(cfg_file),
                        "-o", str(out)], cwd=ROOT, capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, r.stderr
    for name in ("report.docx", "report.md", "report.html", "summary.txt"):
        assert (out / name).exists() and (out / name).stat().st_size > 0, name
    assert list((out / "charts").glob("*.png"))
    import docx
    doc_text = "\n".join(p.text for p in docx.Document(out / "report.docx").paragraphs)
    assert "门店销售月报" in doc_text
    assert len((out / "summary.txt").read_text(encoding="utf-8")) <= 400
