"""Short group message assembled from verified statistics."""

from .narrative import safe_label


def make_summary(facts, cfg):
    metric = cfg.metrics[0]
    latest = facts["latest"]
    change = latest["mom_pct"][metric.col]
    movement = "无可比上期" if change is None else f"环比 {change:+}%"
    title = safe_label(str(cfg.title)[:60], facts)
    label = safe_label(str(metric.label)[:32], facts)
    unit = safe_label(str(metric.unit)[:16], facts)
    parts = [title, f"{latest['period']} {label} {latest['values'][metric.col]} {unit}，{movement}。"]
    advice = "建议：复核重点门店库存与渠道表现，再安排补货和促销。"
    for dimension, rows in facts["by_dimension"].items():
        if rows:
            top = rows[0]
            item = (f"{safe_label(dimension[:24], facts)} Top1："
                    f"{safe_label(top['name'][:32], facts)}，{top['value']} {unit}。")
            if len("\n".join([*parts, item, advice])) <= 300:
                parts.append(item)
    if len("\n".join([*parts, advice])) > 300:
        parts = [title, f"{latest['period']} 主指标 {latest['values'][metric.col]}，{movement}。"]
    return "\n".join([*parts, advice])
