"""Local FastAPI upload form; fixed configurations and temporary workspaces."""

from dataclasses import replace
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from typing import Annotated
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, Response
from starlette.concurrency import run_in_threadpool

from .cli import run_report
from .config import ReportConfig

MAX_UPLOAD = 20 * 1024 * 1024
CONFIG = Path(__file__).resolve().parents[1] / "examples" / "config.yaml"
RENDER_LOCK = Lock()  # matplotlib 的全局字体设置不能并发修改。


class BodyLimitMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        chunks, size = [], 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            size += len(chunk)
            if size > MAX_UPLOAD + 64 * 1024:
                return await Response("请求过大，文件不能超过 20MB", status_code=413)(scope, receive, send)
            chunks.append(chunk)
            if not message.get("more_body", False):
                break
        body = b"".join(chunks)
        chunks.clear()
        delivered = False

        async def replay():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, replay, send)


app = FastAPI(title="表格进、报表出")
app.add_middleware(BodyLimitMiddleware)

PAGE = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>表格进、报表出</title>
<style>body{font:17px/1.8 system-ui;max-width:640px;margin:40px auto;padding:20px;color:#234}
label{display:block;margin:20px 0}button{padding:12px 24px;background:#326a82;color:white;border:0}
select,input{max-width:100%;font:inherit}</style><h1>表格进、报表出</h1>
<p>上传销售表，下载 Word、Markdown、HTML 报表、图表与群消息摘要。</p>
<p>需包含：日期、门店、品类、销售额、销量。仅支持 xlsx/xls/csv，文件不超过 20MB。</p>
<form action="/generate" method="post" enctype="multipart/form-data">
<label>销售表格 <input type="file" name="file" accept=".xlsx,.xls,.csv" required></label>
<label>报表配置 <select name="config"><option value="month">门店销售月报</option>
<option value="week">门店销售周报</option></select></label><button>生成并下载 ZIP</button></form>
<p>使用本地统计模板解读；不调用外部模型。处理完成后删除临时文件。</p></html>"""


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE


def _generate(data, suffix, period):
    # pandas 会按内容识别 Excel；改扩展名不能跳过压缩容器检查。
    if data.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
        suffix = ".xlsx"
    with TemporaryDirectory(prefix="sheet2report-") as directory:
        root = Path(directory)
        source = root / ("upload" + suffix)
        source.write_bytes(data)
        if suffix == ".xlsx":
            try:
                with ZipFile(source) as archive:
                    if sum(item.file_size for item in archive.infolist()) > 100 * 1024 * 1024:
                        raise ValueError("Excel 解压后超过 100MB，请拆分表格")
            except BadZipFile as exc:
                raise ValueError("文件不是有效的 xlsx 工作簿") from exc
        cfg = ReportConfig.from_yaml(CONFIG)
        if period == "week":
            cfg = replace(cfg, period="week", title="门店销售周报")
        output = root / "result"
        with RENDER_LOCK:
            run_report(source, cfg, output)
        buffer = BytesIO()
        with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
            for path in sorted(output.rglob("*")):
                if path.is_file():
                    archive.write(path, arcname=path.relative_to(output).as_posix())
        return buffer.getvalue()


@app.post("/generate")
async def generate(file: Annotated[UploadFile, File()], config: Annotated[str, Form()] = "month"):
    try:
        if config not in {"month", "week"}:
            raise HTTPException(400, "未知报表配置")
        suffix = Path(file.filename or "").suffix.lower()
        if suffix not in {".xlsx", ".xls", ".csv"}:
            raise HTTPException(400, "仅支持 xlsx/xls/csv")
        data = await file.read(MAX_UPLOAD + 1)
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "文件不能超过 20MB")
        if not data:
            raise HTTPException(400, "文件为空")
        try:
            result = await run_in_threadpool(_generate, data, suffix, config)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        except Exception as exc:
            raise HTTPException(400, "表格处理失败，请检查格式和必需列") from exc
        return Response(result, media_type="application/zip",
                        headers={"Content-Disposition": 'attachment; filename="sheet2report.zip"'})
    finally:
        await file.close()
