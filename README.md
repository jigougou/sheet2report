# 表格进、报表出 sheet2report

把 Excel/CSV 自动清洗、统计并生成 Word、Markdown、HTML 报表和群消息摘要，默认无需模型或密钥。

## 适用场景

- 门店经营复盘：查看销售趋势、环比和门店 / 品类排名。
- 运营数据汇报：用随仓库提供的订单、费用报销、客服工单样例生成报告。
- 客户交付演示：通过 YAML 适配列名和统计口径，一次输出多种格式。

## 效果截图

> 运行下方命令后可得到 `report.docx`、`report.html`、趋势图与可逐项核对的 `facts.json`。
> 截图待补；可直接打开生成的 HTML 查看实际效果，无需图片服务器。

<!-- 截图待补：docs/screenshot-report.png，截示例 Word 报告首页，含标题、指标表和销售趋势图。
![Word 报告首页](docs/screenshot-report.png)
-->
<!-- 截图待补：docs/screenshot-mobile.png，截手机宽度下的示例 HTML 报告，含趋势与门店排名。
![手机 HTML 报告](docs/screenshot-mobile.png)
-->

## 快速开始（3 条命令）

在 clone 后的仓库根目录执行，需 Python 3.10+；以下适用于 Linux/macOS。
首次安装需要网络，依赖就绪后可离线生成报表：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m sheet2report run examples/sales_sample.xlsx -c examples/config.yaml -o out/demo
```

打开 `out/demo/report.html` 查看报告，或打开 `out/demo/report.docx` 查看 Word。
Windows PowerShell 将上述 Python 路径换为 `.venv\Scripts\python.exe`，建环境使用 `py -m venv .venv`。
图表中文推荐安装 Noto Sans CJK 字体；Linux 可使用 `fonts-noto-cjk` 系统包，缺失时会告警并可能显示方块。

## 功能列表

- Excel/CSV 读取、去重和无效数据清洗；按月 / ISO 周统计 sum、mean、count。
- 趋势与排名图、环比、经营解读；输出 Word、Markdown、自包含 HTML、300 字以内摘要与事实 JSON。
- 四套虚构场景样例、可选模型解读与数字校验、本地 Web 上传并下载 ZIP。

本项目采用 [Apache License 2.0](LICENSE) 开源，作者：及狗狗。

## 详细说明

给小商家和公司用的销售报表演示：Excel/CSV → 清洗 → 统计 → 图表 → 经营解读。
输出 Word、Markdown、自包含 HTML 和不超过 300 字的群消息摘要，适合月度经营复盘。
仓库示例是虚构的连锁零售销售数据，不包含真实客户信息。

运行后直接打开 `out/demo/report.html` 可查看实际效果；无需图片服务器或外部资源。

## 一条命令跑通

要求 Python 3.10+，先安装 `requirements.txt` 中的依赖：

```bash
python -m pip install -r requirements.txt
python -m sheet2report run examples/sales_sample.xlsx -c examples/config.yaml -o out/demo
```

后续命令假定已激活虚拟环境：Linux/macOS 用 `source .venv/bin/activate`，
Windows PowerShell 用 `.venv\Scripts\Activate.ps1`。
默认不调用大模型，无需密钥、无需网络。

输出包含：`report.docx`、`report.md`、`report.html`、`summary.txt`、
`charts/*.png` 和用于逐项核对数字的 `facts.json`。
Markdown 的图片使用相对路径，分享时需连同 `charts/` 目录一起拷贝。

重新生成可复现的示例：

```bash
python -m sheet2report sample examples/sales_sample.xlsx
```

## 更多场景

以下四套数据全部虚构，已随仓库提供。在项目根目录运行，每套一条命令即可出报表：

| 场景 | 这张表长什么样 | 报表里看什么 | 命令 |
| --- | --- | --- | --- |
| 门店销售 | 日期、门店、品类、商品、渠道、销量、单价、销售额 | 月度销售额、销量及门店/品类排名 | `python -m sheet2report run examples/sales_sample.xlsx -c examples/config.yaml -o out/sales` |
| [电商订单](examples/orders/README.md) | 一行一单，含文字订单号、店铺、商品、实付与退款 | 周度实付、订单数、退款及店铺/类目/渠道排名 | `python -m sheet2report run examples/orders/data.csv -c examples/orders/config.yaml -o out/orders` |
| [费用报销](examples/expenses/README.md) | 一行一笔，含部门、费用类型、金额、工号 | 月度金额、笔数及部门/费用类型排名 | `python -m sheet2report run examples/expenses/data.csv -c examples/expenses/config.yaml -o out/expenses` |
| [客服工单](examples/tickets/README.md) | 一行一单，含渠道、问题分类、处理时长、解决状态、满意度 | 周度工单数、平均时长、平均满意度及渠道/问题分类排名 | `python -m sheet2report run examples/tickets/data.csv -c examples/tickets/config.yaml -o out/tickets` |

三个新场景目录中的 README 说明完整列名、统计口径和数据重建命令。
生成函数使用固定日期范围，数据只由 seed 决定，不依赖运行日期；支持 CSV 或 xlsx。
换客户表时，按下面的说明调整配置即可，无需修改统计代码。

## 换成客户自己的表

复制 `examples/config.yaml`，将 `date_col`、`metrics[].col` 和 `dimensions` 改成客户的实际列名。
标题、指标展示名 `label`、单位 `unit` 均可修改。支持任意多个数值指标：
`agg` 可选 `sum`、`mean`、`count`；`count` 统计清洗后该列的非空行数，
支持文字订单号、工号和日期，不做唯一值计数；该列缺失值不计数，也不单独导致删行。
`period` 可选 `month` 或 `week`，周使用 ISO 周年与周次，例如 `2026-W01`。
`top_n` 控制最新期按主指标（配置中的首个指标）排名的数量。

```bash
python -m sheet2report run 客户销售.csv -c 客户配置.yaml -o out/客户月报
```

CSV 自动尝试 UTF-8 BOM 和 GBK。Excel 默认读取首个工作表；Python 接口
`load_table(path, sheet="工作表名")` 支持指定工作表。
旧版二进制 `.xls` 读取依赖可选的 `xlrd`，本任务环境未提供；缺少时会提示另存为 `.xlsx` 或 `.csv`。

先删除完全重复行，再丢弃无效日期及 sum/mean 指标的无效数值行（包括无穷值），
最后去全空行，不填补或猜测数据。count 指标不做数值转换。
清洗按行计数：多个指标同时出错只计一行；先因日期失败删除的行不再计入坏数值。
`facts.json` 保留清洗计数；整表没有有效数据时明确失败，不生成空结论。
完全相同的交易行会被视为重复；客户存在合法同值交易时应增加交易 ID 列。

统计保留两位小数，环比和占比保留一位；环比基于未舍入汇总值计算。
没有紧邻的上一期或上一期为零时，环比为 `null`，报告显示“无可比数据”。
维度图与排名都基于最新期主指标。主指标为 `mean` 时占比显示“—”，
需要贡献口径时请将首个指标设置为 `sum` 或 `count`。

## 接大模型

模型开关：`--llm fake|deepseek|qwen|openai`；`fake` 为离线演示客户端。

```bash
python -m sheet2report run examples/sales_sample.xlsx -c examples/config.yaml -o out/fake --llm fake
# 在运行环境设置 DEEPSEEK_API_KEY 后：
python -m sheet2report run examples/sales_sample.xlsx -c examples/config.yaml -o out/ai --llm deepseek
```

DeepSeek、通义千问和 OpenAI 分别读取 `DEEPSEEK_API_KEY`、`DASHSCOPE_API_KEY`、
`OPENAI_API_KEY`，通过 HTTPS OpenAI 兼容接口调用。密钥不写入文件或日志。
启用模型会向对应服务发送聚合事实（包含门店、品类名称），不发送原始交易表。
网络调用失败自动回退本地模板；缺少密钥则在启动时明确提示。

## “数字不瞎编”的机制

统计由 pandas 计算，模型只负责写解读。每次返回后，程序提取正文数字，去掉千分位，
只接受能对应到事实中数值或其零、一、两位小数舍入值的数字。
“万”单位对应事实除以一万后保留一或两位小数。日期、周次和绝对值不超过十的整数跳过。
有可疑数字就把原文数字反馈给模型，最多重写一次；再次失败则使用只引用事实的模板。

这保证的是数字可追溯，不验证模型是否把数字放在正确指标上，也不证明因果判断。
日期与小整数是规则明确的豁免项。正式对客交付前仍需核对业务口径与解读。
群消息摘要始终使用本地统计模板。

## Web 演示

应用入口为 `sheet2report.web:app`，运行依赖已包含 uvicorn：

```bash
uvicorn sheet2report.web:app --host 127.0.0.1 --port 8000
```

浏览器打开 `http://127.0.0.1:8000`，上传文件并选择月报或周报，直接下载 ZIP。
<!-- 截图待补：docs/screenshot-upload.png，截选择虚构销售样例后的上传页面，不显示本地目录或真实文件名。 -->
仅接收 `.xlsx/.xls/.csv`、最大 20 MiB；xlsx 解压数据最大 100 MiB。
Web 使用内置示例列配置与本地模板；客户定制列配置可修改 `examples/config.yaml`。
每次请求独立临时目录，文件名由服务生成，完成即清理，不保留上传文件。
这是本地演示入口；公网服务应在部署层配置鉴权、并发与资源限制。

## 验证

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m ruff check .
```

CI 在 push / pull_request 时使用 Ubuntu、Python 3.10 和 3.12 安装开发依赖并运行以上检查。
`ruff.toml` 对不可改动验收文件中的 subprocess 调用，以及已有 Web 测试导入块的空行
分别保留精确规则例外；测试仍全部执行。
