# 客服工单

`data.csv` 每行一张虚构工单，列为：创建时间、渠道、问题分类、处理时长分钟、
是否解决、满意度1到5。覆盖 2025-12-15 至 2026-02-08 的八个完整 ISO 周。
每张工单有独立创建时间；是否解决为“是/否”，满意度为 1 至 5 的整数。

报表看每周工单数、平均处理时长、平均满意度及环比，最新周按工单数比较渠道、问题分类。
均值按清洗后的工单逐行计算；未解决工单的时长表示已处理分钟数，也参与均值。
是否解决只保留在原始表中，本配置未计算解决率。

在项目根目录运行：

```bash
python -m sheet2report run examples/tickets/data.csv -c examples/tickets/config.yaml -o out/tickets
```

重新生成相同数据（固定日期范围，默认 seed=42）：

```bash
python -c "from sheet2report.sample import make_tickets_sample; make_tickets_sample('examples/tickets/data.csv', seed=42)"
```
