"""Unit tests for formatted Word (.docx) and PDF (.pdf) unit test report exports."""

from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
import zipfile
import zlib

from agent.report_exporter import build_docx_report, build_pdf_report
from agent.ui_server import parse_pytest_results


def _sample_report() -> tuple[dict, dict, str]:
    stdout = """============================= test session starts ==============================
_delta_tests/test_delta_abc1234.py::test_discount_valid PASSED            [ 50%]
_delta_tests/test_delta_abc1234.py::test_discount_negative FAILED         [100%]

=================================== FAILURES ===================================
____________________________ test_discount_negative ____________________________
E   AssertionError: expected ValueError

=============================== warnings summary ===============================
DeprecationWarning: sample warning
=================== 1 failed, 1 passed, 1 warning in 0.25s ===================
"""
    report = {
        "run_id": "run_20261211T000000Z_abc1234",
        "timestamp": "2026-12-11T00:00:00+00:00",
        "commit_sha": "abc1234567890abcdef1234567890abcdef1234",
        "short_sha": "abc1234",
        "commit_message": "feat: add discount calculation",
        "status": "failed",
        "duration_seconds": 3.45,
        "target_files": ["pricing.py"],
        "rationale": "Verifies normal and negative boundary conditions.",
        "generated_test_path": "runs/generated_tests/test_delta_abc1234.py",
        "attempts": 2,
        "repair_attempted": True,
        "sandbox_exit_code": 1,
        "source_type": "github",
        "source_label": "github.com/acme/pricing",
        "repo_url": "https://github.com/acme/pricing",
        "stdout": stdout,
        "stderr": "",
    }
    parsed = parse_pytest_results(stdout)
    code = "def test_discount_valid():\n    assert 90 == 90\n\ndef test_discount_negative():\n    assert False\n"
    return report, parsed, code


def test_build_docx_report_valid_ooxml_with_aligned_tables() -> None:
    report, parsed, code = _sample_report()
    raw = build_docx_report(report, parsed, code, include_code=True)

    with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
        names = set(zf.namelist())
        assert {"[Content_Types].xml", "_rels/.rels", "word/styles.xml", "word/document.xml"} <= names
        doc_xml = zf.read("word/document.xml").decode("utf-8")

    root = ET.fromstring(doc_xml)
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    tables = root.findall(".//w:tbl", ns)
    assert len(tables) >= 4
    for tbl in tables:
        grid_cols = [int(c.attrib["{http://schemas.openxmlformats.org/wordprocessingml/2006/main}w"]) for c in tbl.findall("./w:tblGrid/w:gridCol", ns)]
        assert sum(grid_cols) == 10080

    assert "DELTA TEST AI" in doc_xml
    assert "test_discount_valid" in doc_xml
    assert "test_discount_negative" in doc_xml
    assert "AssertionError: expected ValueError" in doc_xml
    assert "def test_discount_valid():" in doc_xml


def test_build_pdf_report_valid_multipage_structure_and_content() -> None:
    report, parsed, code = _sample_report()
    long_code = "\n".join(f"def test_case_{i}():\n    assert {i} == {i}" for i in range(60))
    raw = build_pdf_report(report, parsed, long_code, include_code=True)

    assert raw.startswith(b"%PDF-1.4")
    assert raw.strip().endswith(b"%%EOF")
    assert b"xref" in raw

    streams = re.findall(rb"stream\n(.*?)\nendstream", raw, re.DOTALL)
    assert len(streams) >= 2  # multi-page pagination triggered by long code appendix
    decompressed = "\n".join(zlib.decompress(s).decode("latin-1") for s in streams)

    assert "DELTA TEST AI" in decompressed
    assert "test_discount_valid" in decompressed
    assert "test_discount_negative" in decompressed
    assert "Page 1 of " in decompressed
    assert "AssertionError: expected ValueError" in decompressed
