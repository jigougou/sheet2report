"""Reject disguised compressed workbooks and oversized parsed tables."""

from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd
import pytest
from test_web import CSV, request

from sheet2report import load, web


@pytest.mark.parametrize("suffix", [".xlsx", ".xls", ".csv"])
def test_zip_content_is_checked_before_report_parsing(monkeypatch, suffix):
    buffer = BytesIO()
    with (ZipFile(buffer, "w", ZIP_DEFLATED) as archive,
          archive.open("xl/worksheets/sheet1.xml", "w") as member):
        for _ in range(101):
            member.write(b"x" * (1024 * 1024))
    calls = []
    monkeypatch.setattr(web, "run_report", lambda *args: calls.append(args))
    response = request("POST", "/generate", files={"file": ("sales" + suffix, buffer.getvalue())})
    assert response.status_code == 400
    assert "100MB" in response.json()["detail"]
    assert calls == []


@pytest.mark.parametrize("suffix", [".xls", ".csv"])
def test_zip_workbook_uses_actual_format(monkeypatch, suffix):
    buffer = BytesIO()
    expected = pd.read_csv(BytesIO(CSV.encode()))
    expected.to_excel(buffer, index=False)
    tables = []

    def parse(source, cfg, output):
        tables.append(load.load_table(source))

    monkeypatch.setattr(web, "run_report", parse)
    response = request("POST", "/generate", files={"file": ("sales" + suffix, buffer.getvalue())})
    assert response.status_code == 200, response.text
    pd.testing.assert_frame_equal(tables[0], expected)


@pytest.mark.parametrize("suffix", [".csv", ".xlsx", ".xls"])
@pytest.mark.parametrize("limit, value, message", [("MAX_ROWS", 1, "行数"),
                                                 ("MAX_CELLS", 9, "单元格")])
def test_parsed_size_limits_apply_before_cleaning(monkeypatch, suffix, limit, value, message):
    monkeypatch.setattr(load, limit, value, raising=False)
    if suffix == ".csv":
        content = CSV.encode()
    else:
        buffer = BytesIO()
        pd.read_csv(BytesIO(CSV.encode())).to_excel(buffer, index=False)
        content = buffer.getvalue()
    response = request("POST", "/generate", files={"file": ("sales" + suffix, content)})
    assert response.status_code == 400
    assert message in response.json()["detail"]


def test_parsed_size_limits_allow_exact_boundary(tmp_path, monkeypatch):
    monkeypatch.setattr(load, "MAX_ROWS", 2, raising=False)
    monkeypatch.setattr(load, "MAX_CELLS", 10, raising=False)
    source = tmp_path / "sales.csv"
    source.write_text(CSV, encoding="utf-8")
    assert load.load_table(source).shape == (2, 5)


@pytest.mark.parametrize("suffix", [".xlsx", ".xls", ".csv"])
def test_invalid_zip_header_is_rejected_before_parsing(monkeypatch, suffix):
    calls = []
    monkeypatch.setattr(web, "run_report", lambda *args: calls.append(args))
    response = request("POST", "/generate", files={"file": ("sales" + suffix, b"PK\x03\x04broken")})
    assert response.status_code == 400
    assert "有效的 xlsx" in response.json()["detail"]
    assert calls == []


def test_csv_column_starting_with_pk_is_not_treated_as_zip(monkeypatch):
    tables = []

    def parse(source, cfg, output):
        tables.append(load.load_table(source))

    monkeypatch.setattr(web, "run_report", parse)
    content = b"PK,value\na,1\n"
    response = request("POST", "/generate", files={"file": ("data.csv", content)})
    assert response.status_code == 200, response.text
    assert tables[0].to_dict("list") == {"PK": ["a"], "value": [1]}
