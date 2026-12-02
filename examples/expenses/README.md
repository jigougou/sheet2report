# 费用报销

`data.csv` 每行一笔报销，列为：报销日期、部门、费用类型、金额、报销人工号。
覆盖 2026-05 至 2026-10；部门和费用全部虚构，报销人只使用 E001 等工号。
同一工号可多次报销，报销日期包含时间以保留独立交易。

报表看每月报销总额、笔数及环比，最新月按金额比较部门、费用类型。
笔数按非空报销人工号计行数，不统计独立报销人数。

在项目根目录运行：

```bash
python -m sheet2report run examples/expenses/data.csv -c examples/expenses/config.yaml -o out/expenses
```

重新生成相同数据（固定日期范围，默认 seed=42）：

```bash
python -c "from sheet2report.sample import make_expense_sample; make_expense_sample('examples/expenses/data.csv', seed=42)"
```
