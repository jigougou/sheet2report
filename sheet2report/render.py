"""Word, Markdown and standalone HTML presentations of the same facts."""

import base64
import html
import os
from pathlib import Path
from urllib.parse import quote

from docx import Document
from docx.shared import Inches
from jinja2 import Environment


def _metrics(facts, cfg):
    rows = []
    for metric in cfg.metrics:
        change = facts["latest"]["mom_pct"][metric.col]
        rows.append([metric.label, f"{facts['latest']['values'][metric.col]:,.2f} {metric.unit}",
                     "无可比数据" if change is None else f"{change:+.1f}%"])
    return rows


def _dimensions(facts, cfg):
    for dimension, items in facts["by_dimension"].items():
        yield dimension, [[row["name"], f"{row['value']:,.2f}",
                           "—" if row["share_pct"] is None else f"{row['share_pct']:.1f}%"]
                          for row in items]


def _clean_text(facts):
    report = facts["clean"]
    return (f"原始 {report['rows_in']} 行，有效 {report['rows_out']} 行；"
            f"重复 {report['duplicates']} 行，坏日期 {report['bad_dates']} 行，"
            f"坏数值 {report['bad_numbers']} 行。计数按清洗顺序互不重叠。")


def _destination(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _doc_table(document, headers, rows):
    table = document.add_table(rows=1, cols=len(headers))
    table.style = "Light Shading Accent 1"
    for cell, value in zip(table.rows[0].cells, headers):
        cell.text = str(value)
    for row in rows:
        for cell, value in zip(table.add_row().cells, row):
            cell.text = str(value)


def render_docx(facts, narrative, chart_paths, cfg, path):
    document = Document()
    document.add_heading(cfg.title, 0)
    document.add_paragraph(f"统计周期：{facts['latest']['period']}")
    document.add_heading("经营解读", 1)
    document.add_paragraph(narrative)
    _doc_table(document, ["指标", "本期", "环比"], _metrics(facts, cfg))
    for dimension, rows in _dimensions(facts, cfg):
        document.add_heading(f"{dimension} Top {cfg.top_n}（{cfg.metrics[0].label}）", 1)
        _doc_table(document, [dimension, cfg.metrics[0].unit or "数值", "占本期主指标"], rows)
    document.add_heading("图表", 1)
    for chart in chart_paths:
        document.add_picture(str(chart), width=Inches(6))
    document.add_heading("数据质量", 1)
    document.add_paragraph(_clean_text(facts))
    document.save(_destination(path))
    return Path(path)


def _md(value):
    return html.escape(str(value), quote=False).replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ")


def _md_table(headers, rows):
    return ["| " + " | ".join(_md(value) for value in headers) + " |",
            "| " + " | ".join("---" for _ in headers) + " |",
            *("| " + " | ".join(_md(value) for value in row) + " |" for row in rows)]


def render_markdown(facts, narrative, chart_paths, cfg, path):
    path = _destination(path)
    lines = [f"# {_md(cfg.title)}", "", f"统计周期：{facts['latest']['period']}", "",
             "## 经营解读", "", _md(narrative), ""]
    lines += _md_table(["指标", "本期", "环比"], _metrics(facts, cfg))
    for dimension, rows in _dimensions(facts, cfg):
        lines += ["", f"## {_md(dimension)} Top {cfg.top_n}（{_md(cfg.metrics[0].label)}）", ""]
        lines += _md_table([dimension, cfg.metrics[0].unit or "数值", "占本期主指标"], rows)
    lines += ["", "## 图表", ""]
    for chart in chart_paths:
        relative = quote(Path(os.path.relpath(chart, path.parent)).as_posix(), safe="/")
        lines += [f"![统计图表]({relative})", ""]
    lines += ["## 数据质量", "", _clean_text(facts), ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


HTML = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ cfg.title }}</title><style>
body{font-family:system-ui,sans-serif;line-height:1.8;background:#f3f5f6;color:#23343b;
margin:0;padding:20px}main{max-width:920px;margin:auto;background:white;padding:28px;
border-radius:12px;overflow-wrap:anywhere}h1{line-height:1.4}h2{color:#326a82}
img{max-width:100%;height:auto}table{border-collapse:collapse;width:100%;margin:16px 0}
th,td{padding:10px;text-align:left;border-bottom:1px solid #dce2e4}
th{background:#edf3f5}.narrative{white-space:pre-wrap}.quality{color:#58676c}
@media(max-width:600px){body{padding:8px}main{padding:16px}th,td{padding:6px;font-size:14px}}
</style></head><body><main><h1>{{ cfg.title }}</h1>
<p>统计周期：{{ facts.latest.period }}</p><h2>经营解读</h2>
<p class="narrative">{{ narrative }}</p>
<table><tr><th>指标</th><th>本期</th><th>环比</th></tr>
{% for row in metrics %}<tr>{% for cell in row %}<td>{{ cell }}</td>{% endfor %}</tr>{% endfor %}
</table>{% for dimension, rows in dimensions %}
<h2>{{ dimension }} Top {{ cfg.top_n }}（{{ cfg.metrics[0].label }}）</h2>
<table><tr><th>{{ dimension }}</th><th>{{ cfg.metrics[0].unit or '数值' }}</th><th>占本期主指标</th></tr>
{% for row in rows %}<tr>{% for cell in row %}<td>{{ cell }}</td>{% endfor %}</tr>{% endfor %}
</table>{% endfor %}<h2>图表</h2>
{% for chart in charts %}<img alt="统计图表" src="data:image/png;base64,{{ chart }}">{% endfor %}
<h2>数据质量</h2><p class="quality">{{ quality }}</p></main></body></html>"""


def render_html(facts, narrative, chart_paths, cfg, path):
    template = Environment(autoescape=True).from_string(HTML)
    charts = [base64.b64encode(Path(chart).read_bytes()).decode("ascii") for chart in chart_paths]
    output = template.render(cfg=cfg, facts=facts, narrative=narrative, metrics=_metrics(facts, cfg),
                             dimensions=list(_dimensions(facts, cfg)), charts=charts,
                             quality=_clean_text(facts))
    path = _destination(path)
    path.write_text(output, encoding="utf-8")
    return path
