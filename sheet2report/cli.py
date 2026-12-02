"""Command-line entry point and shared report pipeline."""

import argparse
import json
import logging
from pathlib import Path

from .analyze import analyze
from .charts import make_charts
from .config import ReportConfig
from .llm import make_llm
from .load import clean, load_table
from .narrative import write_narrative
from .render import render_docx, render_html, render_markdown
from .sample import make_sample
from .summary import make_summary


def run_report(data_path, cfg, out_dir, llm=None):
    df, _ = clean(load_table(data_path), cfg)
    facts = analyze(df, cfg)
    narrative = write_narrative(facts, cfg, llm)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    charts = make_charts(df, facts, cfg, out_dir / "charts")
    render_docx(facts, narrative, charts, cfg, out_dir / "report.docx")
    render_markdown(facts, narrative, charts, cfg, out_dir / "report.md")
    render_html(facts, narrative, charts, cfg, out_dir / "report.html")
    (out_dir / "summary.txt").write_text(make_summary(facts, cfg), encoding="utf-8")
    (out_dir / "facts.json").write_text(
        json.dumps(facts, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    return facts


def main(argv=None):
    parser = argparse.ArgumentParser(description="表格进、报表出 sheet2report")
    commands = parser.add_subparsers(dest="command", required=True)
    sample = commands.add_parser("sample", help="生成虚构销售示例")
    sample.add_argument("output", type=Path)
    run = commands.add_parser("run", help="清洗数据并生成经营报表")
    run.add_argument("data", type=Path)
    run.add_argument("-c", "--config", required=True, type=Path)
    run.add_argument("-o", "--output", required=True, type=Path)
    run.add_argument("--llm", choices=["fake", "deepseek", "qwen", "openai"])
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    try:
        if args.command == "sample":
            make_sample(args.output)
            print(f"示例已生成：{args.output}")
        else:
            run_report(args.data, ReportConfig.from_yaml(args.config), args.output, make_llm(args.llm))
            print(f"报表已生成：{args.output}")
        return 0
    except Exception as exc:  # noqa: BLE001 -- CLI 边界将依赖库异常转为失败退出码。
        # 网络异常可能包含请求信息，仅输出类型；业务错误不包含密钥。
        message = str(exc) if isinstance(exc, (ValueError, FileNotFoundError)) else type(exc).__name__
        parser.exit(1, f"生成失败：{message}\n")
