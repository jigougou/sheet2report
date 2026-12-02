# 电商订单

`data.csv` 每行一笔订单，一单一个商品，订单号唯一。列为：下单时间、订单号、店铺、
商品、类目、数量、实付金额、退款金额、渠道。店铺和商品全部虚构。
覆盖 2025-12-15 至 2026-02-08 的八个完整 ISO 周，可查看跨年周次。

报表看每周实付总额、订单数、退款总额及环比，最新周按实付金额比较店铺、类目、渠道。
退款归入该订单的下单周；实付未扣退款，订单数按非空订单号计行数，不做去重计数。
客户的订单明细若一单多行，需先汇总到订单粒度才能采用这一口径。

在项目根目录运行：

```bash
python -m sheet2report run examples/orders/data.csv -c examples/orders/config.yaml -o out/orders
```

重新生成相同数据（固定日期范围，默认 seed=42）：

```bash
python -c "from sheet2report.sample import make_orders_sample; make_orders_sample('examples/orders/data.csv', seed=42)"
```
