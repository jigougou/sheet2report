"""Exercise the real multipart upload and downloadable report archive."""

import asyncio
from io import BytesIO
from zipfile import ZipFile

import httpx

from sheet2report import web


CSV = "日期,门店,品类,销售额,销量\n2026-10-01,中心店,饮品,200,10\n2026-10-08,中心店,饮品,240,12\n"


def request(method, path, **kwargs):
    async def tick():
        # 当前受限沙箱无法可靠唤醒跨线程 selector；定时器让真实线程任务继续执行。
        while True:
            await asyncio.sleep(0.01)

    async def invoke():
        heartbeat = asyncio.create_task(tick())
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=web.app),
                                         base_url="http://test") as client:
                return await asyncio.wait_for(client.request(method, path, **kwargs), timeout=30)
        finally:
            heartbeat.cancel()
            await asyncio.gather(heartbeat, return_exceptions=True)

    return asyncio.run(invoke())


def test_upload_returns_self_contained_report_zip():
    assert request("GET", "/").status_code == 200
    response = request("POST", "/generate", data={"config": "week"},
                       files={"file": ("../../sales.csv", CSV.encode("utf-8"), "text/csv")})
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/zip"
    with ZipFile(BytesIO(response.content)) as archive:
        names = archive.namelist()
        assert {"report.docx", "report.md", "report.html", "summary.txt", "facts.json"} <= set(names)
        assert any(name.startswith("charts/") and name.endswith(".png") for name in names)
        assert all(not name.startswith("/") and ".." not in name for name in names)
        html = archive.read("report.html").decode("utf-8")
        assert "门店销售周报" in html and "data:image/png;base64," in html
        assert len(archive.read("summary.txt").decode("utf-8")) <= 300


def test_upload_rejects_bad_type_config_empty_and_invalid_workbook():
    for filename, content, config, expected in [
        ("test.exe", b"bad", "month", 400),
        ("test.csv", CSV.encode(), "../../elsewhere", 400),
        ("test.csv", b"", "month", 400),
        ("test.xlsx", b"not an excel", "month", 400),
        ("test.csv", b"other\n1", "month", 400),
    ]:
        response = request("POST", "/generate", data={"config": config},
                           files={"file": (filename, content)})
        assert response.status_code == expected, response.text


def test_upload_rejects_oversize_body_and_file(monkeypatch):
    monkeypatch.setattr(web, "MAX_UPLOAD", 128)
    for content in (b"x" * 129, b"x" * (128 + 65537)):
        response = request("POST", "/generate", files={"file": ("data.csv", content)})
        assert response.status_code == 413
