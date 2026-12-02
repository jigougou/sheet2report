"""Report configuration loaded from safe YAML."""

from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class Metric:
    col: str
    agg: str = "sum"
    label: str = ""
    unit: str = ""

    def __post_init__(self):
        if not isinstance(self.col, str) or not self.col:
            raise ValueError("指标 col 必须为非空字符串")
        if self.agg not in {"sum", "mean", "count"}:
            raise ValueError("指标 agg 只支持 sum、mean、count")
        if not isinstance(self.label, str) or not isinstance(self.unit, str):
            raise TypeError("指标 label 和 unit 必须为字符串")
        self.label = self.label or self.col


@dataclass
class ReportConfig:
    title: str
    date_col: str
    metrics: list[Metric]
    dimensions: list[str] = field(default_factory=list)
    period: str = "month"
    top_n: int = 5

    def __post_init__(self):
        if not isinstance(self.title, str) or not self.title.strip():
            raise ValueError("title 必须为非空字符串")
        if not isinstance(self.date_col, str) or not self.date_col:
            raise ValueError("date_col 必须为非空字符串")
        if not isinstance(self.metrics, list) or not self.metrics:
            raise ValueError("至少配置一个指标")
        if not all(isinstance(m, Metric) for m in self.metrics):
            raise ValueError("metrics 必须是 Metric 列表")
        if len({m.col for m in self.metrics}) != len(self.metrics):
            raise ValueError("指标列不能重复")
        if not isinstance(self.dimensions, list) or not all(
            isinstance(d, str) and d for d in self.dimensions
        ):
            raise ValueError("dimensions 必须为非空列名组成的列表")
        if len(set(self.dimensions)) != len(self.dimensions):
            raise ValueError("维度列不能重复")
        if self.period not in {"month", "week"}:
            raise ValueError("period 只支持 month、week")
        if type(self.top_n) is not int or self.top_n <= 0:
            raise ValueError("top_n 必须为正整数")

    @classmethod
    def from_yaml(cls, path):
        with Path(path).open(encoding="utf-8") as stream:
            data = yaml.safe_load(stream)
        if not isinstance(data, dict):
            raise TypeError("配置必须为 YAML 对象")
        data = dict(data)
        metrics = data.get("metrics")
        if not isinstance(metrics, list) or not all(isinstance(m, dict) for m in metrics):
            raise ValueError("metrics 必须为对象列表")
        try:
            data["metrics"] = [Metric(**m) for m in metrics]
            return cls(**data)
        except TypeError as exc:
            raise ValueError("配置字段缺失或存在未知字段") from exc
