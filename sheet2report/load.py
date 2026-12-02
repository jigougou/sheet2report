"""Load and clean tabular sales data without modifying the source."""

from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

MAX_ROWS = 100_000
MAX_CELLS = 1_000_000


@dataclass
class CleanReport:
    rows_in: int
    rows_out: int
    duplicates: int = 0
    bad_dates: int = 0
    bad_numbers: int = 0

    def to_dict(self):
        return asdict(self)


def load_table(path, sheet=None):
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".csv":
        try:
            df = pd.read_csv(path, encoding="utf-8-sig", nrows=MAX_ROWS + 1)
        except UnicodeDecodeError:
            df = pd.read_csv(path, encoding="gbk", nrows=MAX_ROWS + 1)
    elif suffix in {".xlsx", ".xls"}:
        try:
            df = pd.read_excel(path, sheet_name=0 if sheet is None else sheet, nrows=MAX_ROWS + 1)
        except ImportError as exc:
            raise ValueError("读取旧版 .xls 需要 xlrd，请另存为 .xlsx 或 .csv") from exc
    else:
        raise ValueError("仅支持 .xlsx、.xls、.csv 文件")
    if len(df) > MAX_ROWS:
        raise ValueError(f"表格行数超过 {MAX_ROWS}，请拆分表格")
    if df.size > MAX_CELLS:
        raise ValueError(f"表格单元格数超过 {MAX_CELLS}，请拆分表格")
    return df


def clean(df, cfg):
    required = {cfg.date_col, *(m.col for m in cfg.metrics), *cfg.dimensions}
    missing = required.difference(df.columns)
    if missing:
        raise ValueError("缺少数据列：" + "、".join(sorted(missing)))
    rep = CleanReport(rows_in=len(df), rows_out=0)
    out = df.drop_duplicates().copy()
    rep.duplicates = len(df) - len(out)
    out[cfg.date_col] = pd.to_datetime(out[cfg.date_col], errors="coerce", format="mixed")
    bad_dates = out[cfg.date_col].isna()
    rep.bad_dates = int(bad_dates.sum())
    out = out.loc[~bad_dates].copy()
    bad_numbers = pd.Series(False, index=out.index)
    for metric in cfg.metrics:
        if metric.agg == "count":
            continue
        values = pd.to_numeric(out[metric.col], errors="coerce")
        invalid = values.isna() | ~np.isfinite(values)
        bad_numbers |= invalid
        out[metric.col] = values
    rep.bad_numbers = int(bad_numbers.sum())
    out = out.loc[~bad_numbers].dropna(how="all").reset_index(drop=True)
    rep.rows_out = len(out)
    out.attrs["clean_report"] = rep.to_dict()
    return out, rep
