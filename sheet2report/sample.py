"""Seeded fictional sales for a small retail chain."""

import random
from pathlib import Path

import pandas as pd


def make_sample(path, months=6, seed=42):
    if type(months) is not int or months <= 0:
        raise ValueError("months 必须为正整数")
    rng = random.Random(seed)
    stores = [("城南店", 0.85), ("中心店", 1.3), ("城北店", 1.0), ("社区店", 0.7)]
    products = {
        "饮品": [("冷萃咖啡", 18), ("柠檬茶", 12)],
        "烘焙": [("牛角包", 9), ("吐司", 16)],
        "零食": [("坚果", 25), ("饼干", 15)],
        "日用": [("纸巾", 12), ("洗手液", 22)],
        "生鲜": [("苹果", 10), ("牛奶", 8)],
    }
    start = pd.Timestamp("2026-05-01")
    end = start + pd.DateOffset(months=months)
    rows = []
    for day in pd.date_range(start, end, inclusive="left"):
        for store, factor in stores:
            for _ in range(rng.randint(3, 6)):
                category = rng.choice(list(products))
                product, price = rng.choice(products[category])
                summer = 1.5 if category == "饮品" and day.month in {6, 7, 8} else 1
                weekend = 1.2 if day.day_of_week >= 5 else 1
                trend = 1 + ((day.year - 2026) * 12 + day.month - 5) * 0.03
                quantity = max(1, round(rng.randint(1, 12) * factor * summer * weekend * trend))
                rows.append([day, store, category, product, rng.choice(["线上", "线下"]),
                             quantity, price, round(quantity * price, 2)])
    df = pd.DataFrame(rows, columns=["日期", "门店", "品类", "商品", "渠道", "销量", "单价", "销售额"])
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() == ".csv":
        df.to_csv(path, index=False, encoding="utf-8-sig")
    elif path.suffix.lower() == ".xlsx":
        df.to_excel(path, index=False)
    else:
        raise ValueError("示例输出格式仅支持 .xlsx 或 .csv")
    return path


def _write_sample(rows, columns, path):
    df = pd.DataFrame(rows, columns=columns)
    path = Path(path)
    if path.suffix.lower() not in {".csv", ".xlsx"}:
        raise ValueError("示例输出格式仅支持 .xlsx 或 .csv")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() == ".csv":
        df.to_csv(path, index=False, encoding="utf-8-sig")
    else:
        df.to_excel(path, index=False)
    return path


def make_orders_sample(path, seed=42):
    """One row per fictional order, spanning eight complete ISO weeks."""
    rng = random.Random(seed)
    products = {
        "家居": [("收纳盒", 39.9), ("台灯", 89.0)],
        "文具": [("笔记本", 19.9), ("彩笔套装", 29.9)],
        "运动": [("跳绳", 25.0), ("瑜伽垫", 69.0)],
    }
    rows = []
    for day in pd.date_range("2025-12-15", periods=56):
        for _ in range(rng.randint(8, 18)):
            category = rng.choice(list(products))
            product, price = rng.choice(products[category])
            quantity = rng.randint(1, 5)
            paid = round(quantity * price * rng.choice([0.9, 0.95, 1]), 2)
            refund = round(paid * rng.choice([0.5, 1]), 2) if rng.random() < 0.12 else 0.0
            rows.append([
                day + pd.Timedelta(minutes=rng.randrange(1440)), f"O{len(rows) + 1:06d}",
                rng.choice(["示例一店", "示例二店", "示例三店"]), product, category,
                quantity, paid, refund, rng.choice(["商城", "直播", "小程序"]),
            ])
    return _write_sample(rows, ["下单时间", "订单号", "店铺", "商品", "类目", "数量",
                                "实付金额", "退款金额", "渠道"], path)


def make_expense_sample(path, seed=42):
    """Fictional expense claims over six months; employees use anonymous IDs."""
    rng = random.Random(seed)
    rows = []
    for day in pd.date_range("2026-05-01", "2026-10-31"):
        for _ in range(rng.randint(1, 4)):
            expense_type = rng.choice(["差旅", "办公用品", "交通", "培训"])
            ceiling = {"差旅": 250000, "办公用品": 50000, "交通": 20000, "培训": 150000}
            rows.append([
                day + pd.Timedelta(minutes=rng.randrange(1440)),
                rng.choice(["研发部", "运营部", "销售部", "行政部"]), expense_type,
                rng.randint(1000, ceiling[expense_type]) / 100, f"E{rng.randint(1, 30):03d}",
            ])
    return _write_sample(rows, ["报销日期", "部门", "费用类型", "金额", "报销人工号"], path)


def make_tickets_sample(path, seed=42):
    """Fictional tickets with durations and ratings over eight complete weeks."""
    rng = random.Random(seed)
    rows = []
    for day in pd.date_range("2025-12-15", periods=56):
        # Distinct timestamps retain separate tickets during exact-row deduplication.
        minutes = sorted(rng.sample(range(1440), rng.randint(10, 22)))
        for minute in minutes:
            resolved = rng.random() < 0.85
            rows.append([
                day + pd.Timedelta(minutes=minute), rng.choice(["在线客服", "电话", "邮件"]),
                rng.choice(["物流咨询", "退换货", "使用咨询", "账户问题"]),
                round(rng.uniform(2, 90), 2), "是" if resolved else "否",
                rng.choice([3, 4, 4, 5, 5] if resolved else [1, 2, 3]),
            ])
    return _write_sample(rows, ["创建时间", "渠道", "问题分类", "处理时长分钟", "是否解决",
                                "满意度1到5"], path)
