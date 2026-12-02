"""Headless charts with portable Chinese font fallback."""

import logging
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib import font_manager
from matplotlib import pyplot as plt

LOGGER = logging.getLogger(__name__)
COLORS = ["#326a82", "#6c8c79", "#b28b5e", "#8a8198", "#71889a"]


def _font():
    candidates = [Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")]
    candidates += sorted(Path("/usr/share/fonts/opentype/noto").glob("*Sans*CJK*"))
    candidates += sorted(Path("/usr/share/fonts").rglob("DroidSansFallbackFull.ttf"))
    for path in candidates:
        if path.is_file():
            try:
                font_manager.fontManager.addfont(str(path))
                plt.rcParams["font.family"] = font_manager.FontProperties(fname=path).get_name()
                plt.rcParams["axes.unicode_minus"] = False
                return
            except (OSError, RuntimeError):
                continue
    LOGGER.warning("未找到可用中文字体，图表中的中文可能显示为方块")


def make_charts(df, facts, cfg, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    _font()
    paths = []
    for index, metric in enumerate(cfg.metrics):
        fig, ax = plt.subplots(figsize=(9, 4.4), layout="constrained")
        try:
            ax.plot(facts["periods"], facts["totals"][metric.col], marker="o",
                    color=COLORS[index % len(COLORS)], linewidth=2)
            ax.set_title(f"{metric.label}趋势")
            ax.set_ylabel(metric.unit)
            ax.tick_params(axis="x", rotation=35)
            if len(facts["periods"]) > 16:
                step = max(1, len(facts["periods"]) // 12)
                ax.set_xticks(range(0, len(facts["periods"]), step))
            ax.grid(axis="y", alpha=0.18)
            ax.spines[["top", "right"]].set_visible(False)
            path = out_dir / f"trend_{index + 1}.png"
            fig.savefig(path, dpi=150)
            paths.append(path)
        finally:
            plt.close(fig)
    main = cfg.metrics[0]
    for index, dimension in enumerate(cfg.dimensions):
        rows = facts["by_dimension"][dimension]
        fig, ax = plt.subplots(figsize=(9, max(3.2, len(rows) * 0.42 + 1.5)), layout="constrained")
        try:
            positions = list(range(len(rows)))
            ax.barh(positions, [row["value"] for row in rows], color=COLORS[0])
            ax.set_yticks(positions, labels=[row["name"] for row in rows])
            ax.invert_yaxis()
            ax.set_title(f"{facts['latest']['period']} {dimension} Top {cfg.top_n}")
            ax.set_xlabel(f"{main.label}（{main.unit}）")
            ax.grid(axis="x", alpha=0.18)
            ax.spines[["top", "right"]].set_visible(False)
            path = out_dir / f"dimension_{index + 1}.png"
            fig.savefig(path, dpi=150)
            paths.append(path)
        finally:
            plt.close(fig)
    return paths
