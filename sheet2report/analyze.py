"""Deterministic statistics; all displayed numeric claims originate here."""

import math

import pandas as pd

from .load import CleanReport


def period_labels(dates, period):
    if period == "month":
        return dates.dt.strftime("%Y-%m")
    iso = dates.dt.isocalendar()
    return iso.year.astype(str) + "-W" + iso.week.astype(str).str.zfill(2)


def _number(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("统计结果超出有效数值范围")
    return round(result, 2)


def analyze(df, cfg):
    if df.empty:
        raise ValueError("清洗后没有有效数据，无法生成报表")
    labels = period_labels(df[cfg.date_col], cfg.period)
    periods = sorted(labels.unique().tolist())
    totals, raw = {}, {}
    for metric in cfg.metrics:
        values = df.groupby(labels)[metric.col].agg(metric.agg).reindex(periods)
        raw[metric.col] = values
        totals[metric.col] = [_number(v) for v in values]
    latest_period = periods[-1]
    latest_date = df.loc[labels == latest_period, cfg.date_col].max()
    if cfg.period == "month":
        previous = (latest_date.to_period("M") - 1).strftime("%Y-%m")
    else:
        previous = (latest_date - pd.Timedelta(days=7)).strftime("%G-W%V")
    latest_values, changes = {}, {}
    for metric in cfg.metrics:
        series = raw[metric.col]
        value = float(series[latest_period])
        old = float(series[previous]) if previous in series.index else None
        latest_values[metric.col] = _number(value)
        changes[metric.col] = (
            round((value - old) / old * 100, 1) if old is not None and old != 0 else None
        )
        if changes[metric.col] is not None and not math.isfinite(changes[metric.col]):
            raise ValueError("环比超出有效数值范围")
    main = cfg.metrics[0]
    current = df.loc[labels == latest_period]
    dimensions = {}
    for dimension in cfg.dimensions:
        grouped = current.groupby(dimension, dropna=False)[main.col].agg(main.agg)
        grouped = grouped.sort_values(ascending=False, kind="stable").head(cfg.top_n)
        base = float(raw[main.col][latest_period])
        dimensions[dimension] = [
            {"name": "未填写" if pd.isna(name) else str(name), "value": _number(value),
             "share_pct": round(float(value) / base * 100, 1)
             if base and main.agg != "mean" else None}
            for name, value in grouped.items()
        ]
    report = df.attrs.get("clean_report", CleanReport(len(df), len(df)).to_dict())
    if isinstance(report, CleanReport):
        report = report.to_dict()
    facts = {
        "period": cfg.period, "periods": periods, "totals": totals,
        "latest": {"period": latest_period, "values": latest_values, "mom_pct": changes},
        "by_dimension": dimensions, "clean": report, "highlights": [],
    }
    change = changes[main.col]
    facts["highlights"].append(
        f"{latest_period} {main.label}为 {latest_values[main.col]:,.2f} {main.unit}。"
    )
    if change is not None:
        facts["highlights"].append(f"{main.label}环比变化 {change:+.1f}%。")
    for dimension, items in dimensions.items():
        if items:
            top = items[0]
            facts["highlights"].append(
                f"{dimension}中{top['name']}居首，{main.label} {top['value']:,.2f} {main.unit}。"
            )
    return facts
