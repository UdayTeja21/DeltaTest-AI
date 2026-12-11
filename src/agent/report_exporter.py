"""Formatted, aligned Word (.docx) and PDF (.pdf) unit test report exporters."""

from __future__ import annotations

import io
import json
import re
import zipfile
import zlib
from datetime import datetime, timezone
from typing import Any
from xml.sax.saxutils import escape as xml_escape

_INVALID_XML_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

_STATUS_COLORS_HEX = {
    "passed": "15803D",
    "failed": "B91C1C",
    "error": "BE123C",
    "skipped": "B45309",
    "xfail": "6D28D9",
    "xpass": "0369A1",
}

_STATUS_COLORS_RGB = {
    "passed": (0.08, 0.50, 0.24),
    "failed": (0.73, 0.11, 0.11),
    "error": (0.75, 0.07, 0.24),
    "skipped": (0.71, 0.33, 0.04),
    "xfail": (0.43, 0.16, 0.85),
    "xpass": (0.01, 0.41, 0.63),
}


def _clean_xml_text(value: Any) -> str:
    text = "" if value is None else str(value)
    return _INVALID_XML_CHARS_RE.sub("", text)


def _prettify_test_name(name: str) -> str:
    cleaned = name.strip()
    if cleaned.startswith("test_"):
        cleaned = cleaned[5:]
    return cleaned.replace("_", " ").strip()


def _format_utc(ts: str) -> str:
    if not ts:
        return "-"
    return ts.replace("T", " ")[:19] + " UTC"


# ---------------------------------------------------------------------------
# Word (.docx) OOXML Generator (pure stdlib)
# ---------------------------------------------------------------------------

_CONTENT_TYPES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>
"""

_ROOT_RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>
"""

_STYLES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:docDefaults>
    <w:rPrDefault>
      <w:rPr>
        <w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>
        <w:sz w:val="20"/>
        <w:szCs w:val="20"/>
        <w:color w:val="1E293B"/>
      </w:rPr>
    </w:rPrDefault>
    <w:pPrDefault>
      <w:pPr>
        <w:spacing w:after="80" w:line="260" w:lineRule="auto"/>
      </w:pPr>
    </w:pPrDefault>
  </w:docDefaults>
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
    <w:name w:val="Normal"/>
  </w:style>
</w:styles>
"""


def _w_run(
    text: str,
    *,
    bold: bool = False,
    italic: bool = False,
    size_half_pt: int = 20,
    color: str = "1E293B",
    font: str = "Calibri",
) -> str:
    safe = xml_escape(_clean_xml_text(text))
    b_xml = "<w:b/>" if bold else ""
    i_xml = "<w:i/>" if italic else ""
    return (
        f'<w:r><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:cs="{font}"/>'
        f'{b_xml}{i_xml}<w:color w:val="{color}"/><w:sz w:val="{size_half_pt}"/><w:szCs w:val="{size_half_pt}"/>'
        f'</w:rPr><w:t xml:space="preserve">{safe}</w:t></w:r>'
    )


def _w_para(
    runs: list[str],
    *,
    align: str = "left",
    before: int = 0,
    after: int = 80,
    line: int = 260,
    shading: str | None = None,
    bottom_border: str | None = None,
    keep_next: bool = False,
) -> str:
    shd = f'<w:shd w:val="clear" w:color="auto" w:fill="{shading}"/>' if shading else ""
    bdr = (
        f'<w:pBdr><w:bottom w:val="single" w:sz="8" w:space="4" w:color="{bottom_border}"/></w:pBdr>'
        if bottom_border
        else ""
    )
    kn = "<w:keepNext/>" if keep_next else ""
    return (
        f'<w:p><w:pPr>{kn}{bdr}{shd}<w:spacing w:before="{before}" w:after="{after}" w:line="{line}" w:lineRule="auto"/>'
        f'<w:jc w:val="{align}"/></w:pPr>{"".join(runs)}</w:p>'
    )


def _w_cell(
    paragraphs: list[str],
    *,
    width_twips: int,
    shading: str | None = None,
    v_align: str = "center",
    pad_top: int = 90,
    pad_bottom: int = 90,
    pad_left: int = 130,
    pad_right: int = 130,
    border_color: str = "CBD5E1",
) -> str:
    shd = f'<w:shd w:val="clear" w:color="auto" w:fill="{shading}"/>' if shading else ""
    borders = (
        f'<w:tcBorders>'
        f'<w:top w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'<w:left w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'<w:right w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f"</w:tcBorders>"
    )
    margins = (
        f'<w:tcMar><w:top w:w="{pad_top}" w:type="dxa"/>'
        f'<w:bottom w:w="{pad_bottom}" w:type="dxa"/>'
        f'<w:left w:w="{pad_left}" w:type="dxa"/>'
        f'<w:right w:w="{pad_right}" w:type="dxa"/></w:tcMar>'
    )
    return (
        f'<w:tc><w:tcPr><w:tcW w:w="{width_twips}" w:type="dxa"/>'
        f'{borders}{shd}{margins}<w:vAlign w:val="{v_align}"/></w:tcPr>'
        f'{"".join(paragraphs)}</w:tc>'
    )


def _w_table(
    col_widths: list[int],
    rows_xml: list[str],
    *,
    border_color: str = "CBD5E1",
) -> str:
    total_w = sum(col_widths)
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in col_widths)
    return (
        f'<w:tbl><w:tblPr>'
        f'<w:tblW w:w="{total_w}" w:type="dxa"/>'
        f'<w:tblLayout w:type="fixed"/>'
        f'<w:tblBorders>'
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>'
        f'<w:left w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>'
        f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>'
        f'<w:right w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'</w:tblBorders></w:tblPr>'
        f'<w:tblGrid>{grid}</w:tblGrid>'
        f'{"".join(rows_xml)}</w:tbl>'
    )


def _w_section_heading(title: str) -> str:
    return _w_para(
        [_w_run(title, bold=True, size_half_pt=24, color="0F172A")],
        before=220,
        after=100,
        bottom_border="3B82F6",
        keep_next=True,
    )


def _w_code_box(lines: list[str], *, bg: str = "F8FAFC", border: str = "CBD5E1", text_color: str = "0F172A") -> str:
    paras = [
        _w_para(
            [_w_run(line if line else " ", size_half_pt=17, color=text_color, font="Consolas")],
            after=20,
            line=220,
        )
        for line in lines
    ]
    cell = _w_cell(
        paras or [_w_para([_w_run("(empty)", size_half_pt=17, color="64748B")])],
        width_twips=10080,
        shading=bg,
        border_color=border,
        pad_top=100,
        pad_bottom=100,
        pad_left=140,
        pad_right=140,
    )
    return _w_table([10080], [f"<w:tr>{cell}</w:tr>"], border_color=border)


def build_docx_report(
    report: dict[str, Any],
    parsed_tests: dict[str, Any],
    generated_code: str = "",
    *,
    include_code: bool = True,
) -> bytes:
    """Build a professionally formatted, aligned Word (.docx) unit test report."""
    status = str(report.get("status", "unknown")).lower()
    status_color = _STATUS_COLORS_HEX.get(status, "334155")
    short_sha = str(report.get("short_sha", "commit"))
    counts = parsed_tests.get("counts", {})
    total_tests = int(parsed_tests.get("total", 0))
    passed_tests = int(counts.get("passed", 0))
    pass_rate = parsed_tests.get("pass_rate", 0.0)
    attempts = int(report.get("attempts", 0))
    repaired = bool(report.get("repair_attempted", False))
    duration = report.get("duration_seconds", 0.0)
    source_label = report.get("source_label") or "Local Repository"
    repo_url = report.get("repo_url") or ""

    parts: list[str] = []

    # 1. Header Banner (10080 twips)
    banner_paras = [
        _w_para(
            [
                _w_run("DELTA TEST AI", bold=True, size_half_pt=28, color="FFFFFF"),
                _w_run("   |   Unit Test Execution Report", size_half_pt=22, color="CBD5E1"),
            ],
            after=40,
        ),
        _w_para(
            [
                _w_run(
                    f"Commit {short_sha}  •  Source: {source_label}  •  Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
                    size_half_pt=18,
                    color="94A3B8",
                )
            ],
            after=0,
        ),
    ]
    banner_cell = _w_cell(
        banner_paras,
        width_twips=10080,
        shading="0F172A",
        border_color="0F172A",
        pad_top=160,
        pad_bottom=160,
        pad_left=180,
        pad_right=180,
    )
    parts.append(_w_table([10080], [f"<w:tr>{banner_cell}</w:tr>"], border_color="0F172A"))
    parts.append(_w_para([], after=60))

    # 2. Executive KPI Summary Strip (5 equal columns = 10080 twips)
    kpi_widths = [2016, 2016, 2016, 2016, 2016]
    kpi_labels = ["OVERALL STATUS", "PASS RATE", "TESTS PASSED", "ATTEMPTS / REPAIR", "DURATION"]
    kpi_vals = [
        (status.upper(), status_color),
        (f"{pass_rate}%" if total_tests > 0 else "N/A", "0F172A"),
        (f"{passed_tests} / {total_tests}" if total_tests > 0 else "0 / 0", "15803D" if passed_tests == total_tests and total_tests > 0 else "0F172A"),
        (f"{attempts} ({'Repaired 1/1' if repaired else '0/1 repair'})", "6D28D9" if repaired else "0F172A"),
        (f"{duration}s", "0F172A"),
    ]
    kpi_row_1 = "".join(
        _w_cell(
            [_w_para([_w_run(lbl, bold=True, size_half_pt=16, color="64748B")], align="center", after=0)],
            width_twips=w,
            shading="F1F5F9",
            pad_top=70,
            pad_bottom=60,
        )
        for lbl, w in zip(kpi_labels, kpi_widths)
    )
    kpi_row_2 = "".join(
        _w_cell(
            [_w_para([_w_run(val, bold=True, size_half_pt=22, color=col)], align="center", after=0)],
            width_twips=w,
            shading="FFFFFF",
            pad_top=90,
            pad_bottom=90,
        )
        for (val, col), w in zip(kpi_vals, kpi_widths)
    )
    parts.append(_w_table(kpi_widths, [f"<w:tr><w:cantSplit/>{kpi_row_1}</w:tr>", f"<w:tr><w:cantSplit/>{kpi_row_2}</w:tr>"]))

    # 3. Commit & Run Metadata Table (2600 + 7480 = 10080 twips)
    parts.append(_w_section_heading("1. Commit & Execution Metadata"))
    meta_rows_data = [
        ("Run ID", str(report.get("run_id", "-"))),
        ("Commit SHA", str(report.get("commit_sha", "-"))),
        ("Commit Message", str(report.get("commit_message", "") or "(no commit message)")),
        ("Repository Source", f"{source_label}" + (f" ({repo_url})" if repo_url else "")),
        ("Run Timestamp", _format_utc(str(report.get("timestamp", "")))),
        ("Target Files", ", ".join(report.get("target_files") or []) or "-"),
        ("Failure Category", str(report.get("failure_category") or "none")),
        ("Code Coverage", f"{(report.get('coverage_report') or {}).get('line_coverage_pct', 0)}% ({(report.get('coverage_report') or {}).get('covered_lines', 0)}/{(report.get('coverage_report') or {}).get('num_statements', 0)} lines)" if (report.get("coverage_report") or {}).get("measured") else "Not measured"),
        ("Dependencies", f"{(report.get('dependency_report') or {}).get('package_manager', 'none')} ({(report.get('dependency_report') or {}).get('status', 'none')})"),
        ("Generated Suite", str(report.get("generated_test_path") or "-")),
        ("Sandbox Exit Code", str(report.get("sandbox_exit_code") if report.get("sandbox_exit_code") is not None else "-")),
    ]
    if report.get("rationale"):
        meta_rows_data.append(("Test Rationale", str(report["rationale"])))
    if report.get("skip_reason"):
        meta_rows_data.append(("Skip Reason", str(report["skip_reason"])))
    if report.get("error"):
        meta_rows_data.append(("Error Detail", str(report["error"])))

    meta_rows_xml: list[str] = []
    for k, v in meta_rows_data:
        c1 = _w_cell(
            [_w_para([_w_run(k, bold=True, size_half_pt=18, color="334155")], after=0)],
            width_twips=2600,
            shading="F8FAFC",
        )
        c2 = _w_cell(
            [_w_para([_w_run(v, size_half_pt=18, color="0F172A")], after=0)],
            width_twips=7480,
            shading="FFFFFF",
        )
        meta_rows_xml.append(f"<w:tr><w:cantSplit/>{c1}{c2}</w:tr>")
    parts.append(_w_table([2600, 7480], meta_rows_xml))

    # 4. Unit Test Cases Table (720 + 1440 + 5120 + 2800 = 10080 twips)
    parts.append(_w_section_heading("2. Unit Test Case Results"))
    cases = parsed_tests.get("cases", [])
    if cases:
        case_widths = [720, 1440, 5120, 2800]
        hdr_cells = [
            _w_cell([_w_para([_w_run("#", bold=True, size_half_pt=18, color="FFFFFF")], align="center", after=0)], width_twips=720, shading="1E293B"),
            _w_cell([_w_para([_w_run("Status", bold=True, size_half_pt=18, color="FFFFFF")], align="center", after=0)], width_twips=1440, shading="1E293B"),
            _w_cell([_w_para([_w_run("Test Case", bold=True, size_half_pt=18, color="FFFFFF")], align="left", after=0)], width_twips=5120, shading="1E293B"),
            _w_cell([_w_para([_w_run("Suite File & Progress", bold=True, size_half_pt=18, color="FFFFFF")], align="right", after=0)], width_twips=2800, shading="1E293B"),
        ]
        case_rows_xml = [f'<w:tr><w:tblHeader/><w:cantSplit/>{"".join(hdr_cells)}</w:tr>']
        for idx, case in enumerate(cases, start=1):
            c_status = str(case.get("status", "unknown")).lower()
            c_col = _STATUS_COLORS_HEX.get(c_status, "334155")
            bg = "FFFFFF" if idx % 2 == 1 else "F8FAFC"
            name = str(case.get("name", ""))
            pretty = _prettify_test_name(name)
            file_info = str(case.get("file", ""))
            prog = str(case.get("progress", ""))
            right_txt = f"{file_info}  [{prog}]" if prog else file_info

            c1 = _w_cell([_w_para([_w_run(str(idx), size_half_pt=18, color="64748B")], align="center", after=0)], width_twips=720, shading=bg)
            c2 = _w_cell([_w_para([_w_run(c_status.upper(), bold=True, size_half_pt=17, color=c_col)], align="center", after=0)], width_twips=1440, shading=bg)
            c3 = _w_cell(
                [
                    _w_para([_w_run(name, bold=True, size_half_pt=18, color="0F172A", font="Consolas")], after=20),
                    _w_para([_w_run(pretty, size_half_pt=17, color="64748B")], after=0),
                ],
                width_twips=5120,
                shading=bg,
            )
            c4 = _w_cell([_w_para([_w_run(right_txt, size_half_pt=17, color="475569", font="Consolas")], align="right", after=0)], width_twips=2800, shading=bg)
            case_rows_xml.append(f"<w:tr><w:cantSplit/>{c1}{c2}{c3}{c4}</w:tr>")
        parts.append(_w_table(case_widths, case_rows_xml))
    else:
        msg = report.get("skip_reason") or report.get("error") or "No pytest unit test cases were executed for this run."
        parts.append(_w_para([_w_run(str(msg), italic=True, size_half_pt=19, color="475569")]))

    # 5. Failures & Warnings
    failures_block = str(parsed_tests.get("failures_block") or "").strip()
    if failures_block:
        parts.append(_w_section_heading("3. Failure & Traceback Details"))
        parts.append(_w_code_box(failures_block.splitlines()[:120], bg="FEF2F2", border="FECACA", text_color="991B1B"))

    warnings_block = str(parsed_tests.get("warnings_block") or "").strip()
    if warnings_block:
        sec_num = "4" if failures_block else "3"
        parts.append(_w_section_heading(f"{sec_num}. Pytest Warnings Summary"))
        parts.append(_w_code_box(warnings_block.splitlines()[:80], bg="FFFBEB", border="FDE68A", text_color="92400E"))

    # 6. Generated Test Suite Code
    if include_code and generated_code.strip():
        next_num = 3 + (1 if failures_block else 0) + (1 if warnings_block else 0)
        parts.append(_w_section_heading(f"{next_num}. Generated Pytest Suite"))
        numbered = [f"{i:4d} | {ln}" for i, ln in enumerate(generated_code.splitlines(), start=1)]
        parts.append(_w_code_box(numbered, bg="F8FAFC", border="CBD5E1", text_color="0F172A"))

    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'<w:body>{"".join(parts)}'
        '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/>'
        '<w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080" w:header="720" w:footer="720" w:gutter="0"/>'
        "</w:sectPr></w:body></w:document>"
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", _CONTENT_TYPES_XML)
        zf.writestr("_rels/.rels", _ROOT_RELS_XML)
        zf.writestr("word/styles.xml", _STYLES_XML)
        zf.writestr("word/document.xml", document_xml.encode("utf-8"))
    return buf.getvalue()


# ---------------------------------------------------------------------------
# PDF 1.4 Generator (pure stdlib, fixed column alignment & multi-page)
# ---------------------------------------------------------------------------

_PDF_TRANS = str.maketrans(
    {
        "\u2014": "-",
        "\u2013": "-",
        "\u2022": "*",
        "\u00b7": "|",
        "\u2192": "->",
        "\u0394": "Delta",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2026": "...",
    }
)


def _pdf_safe(text: Any) -> str:
    s = ("" if text is None else str(text)).translate(_PDF_TRANS)
    return s.encode("latin-1", errors="replace").decode("latin-1")


def _pdf_esc(text: str) -> str:
    return (
        _pdf_safe(text)
        .replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
    )


def _approx_text_width(text: str, font_key: str, size: float) -> float:
    if font_key == "F3":
        return len(text) * size * 0.60
    # Conservative Helvetica / Helvetica-Bold average width factors
    total = 0.0
    factor = 0.56 if font_key == "F2" else 0.52
    for ch in text:
        if ch in "ilIj.,:;!|'\" ":
            total += size * 0.28
        elif ch in "MW@#%&":
            total += size * 0.78
        elif ch.isupper():
            total += size * 0.66
        else:
            total += size * factor
    return total


def _wrap_text(text: str, max_width: float, font_key: str, size: float) -> list[str]:
    clean = _pdf_safe(text).replace("\r\n", "\n").replace("\r", "\n")
    out: list[str] = []
    for raw_line in clean.split("\n"):
        if not raw_line:
            out.append("")
            continue
        words = raw_line.split(" ")
        current = ""
        for word in words:
            candidate = word if not current else f"{current} {word}"
            if _approx_text_width(candidate, font_key, size) <= max_width:
                current = candidate
            else:
                if current:
                    out.append(current)
                    current = ""
                # Hard-wrap long unbroken tokens (SHAs, file paths)
                if _approx_text_width(word, font_key, size) > max_width:
                    chunk = ""
                    for ch in word:
                        if _approx_text_width(chunk + ch, font_key, size) <= max_width:
                            chunk += ch
                        else:
                            if chunk:
                                out.append(chunk)
                            chunk = ch
                    current = chunk
                else:
                    current = word
        if current or not words:
            out.append(current)
    return out or [""]


class _PdfCanvas:
    """Simple multi-page PDF 1.4 layout engine with exact coordinates and alignment."""

    PAGE_W = 612.0
    PAGE_H = 792.0
    MARGIN_L = 42.0
    MARGIN_R = 42.0
    TOP_Y = 746.0
    BOTTOM_Y = 52.0
    CONTENT_W = PAGE_W - MARGIN_L - MARGIN_R  # 528.0 pt

    def __init__(self, header_title: str) -> None:
        self.header_title = header_title
        self.pages: list[list[str]] = [[]]
        self.y = self.TOP_Y

    @property
    def _cmds(self) -> list[str]:
        return self.pages[-1]

    def new_page(self) -> None:
        self.pages.append([])
        self.y = self.TOP_Y
        self.draw_text(
            self.MARGIN_L,
            self.PAGE_H - 28.0,
            self.header_title,
            font="F1",
            size=8.0,
            rgb=(0.45, 0.52, 0.62),
        )
        self.draw_line(self.MARGIN_L, self.PAGE_H - 33.0, self.PAGE_W - self.MARGIN_R, self.PAGE_H - 33.0, rgb=(0.82, 0.86, 0.91))

    def ensure_space(self, needed_height: float) -> bool:
        if self.y - needed_height < self.BOTTOM_Y:
            self.new_page()
            return True
        return False

    def draw_rect(
        self,
        x: float,
        y_bottom: float,
        w: float,
        h: float,
        *,
        fill_rgb: tuple[float, float, float] | None = None,
        stroke_rgb: tuple[float, float, float] | None = None,
        line_width: float = 0.6,
    ) -> None:
        parts = []
        if fill_rgb is not None:
            parts.append(f"{fill_rgb[0]:.3f} {fill_rgb[1]:.3f} {fill_rgb[2]:.3f} rg")
        if stroke_rgb is not None:
            parts.append(f"{line_width:.2f} w {stroke_rgb[0]:.3f} {stroke_rgb[1]:.3f} {stroke_rgb[2]:.3f} RG")
        op = "B" if (fill_rgb and stroke_rgb) else ("f" if fill_rgb else "S")
        parts.append(f"{x:.2f} {y_bottom:.2f} {w:.2f} {h:.2f} re {op}")
        self._cmds.append(" ".join(parts))

    def draw_line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        *,
        rgb: tuple[float, float, float] = (0.80, 0.84, 0.88),
        width: float = 0.6,
    ) -> None:
        self._cmds.append(
            f"{width:.2f} w {rgb[0]:.3f} {rgb[1]:.3f} {rgb[2]:.3f} RG {x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S"
        )

    def draw_text(
        self,
        x: float,
        y_baseline: float,
        text: str,
        *,
        font: str = "F1",
        size: float = 9.5,
        rgb: tuple[float, float, float] = (0.06, 0.09, 0.16),
    ) -> None:
        self._cmds.append(
            f"BT /{font} {size:.2f} Tf {rgb[0]:.3f} {rgb[1]:.3f} {rgb[2]:.3f} rg "
            f"1 0 0 1 {x:.2f} {y_baseline:.2f} Tm ({_pdf_esc(text)}) Tj ET"
        )

    def draw_text_aligned(
        self,
        x_left: float,
        col_width: float,
        y_baseline: float,
        text: str,
        *,
        align: str = "left",
        pad_x: float = 6.0,
        font: str = "F1",
        size: float = 9.0,
        rgb: tuple[float, float, float] = (0.06, 0.09, 0.16),
    ) -> None:
        tw = _approx_text_width(text, font, size)
        if align == "center":
            tx = x_left + max(pad_x, (col_width - tw) / 2.0)
        elif align == "right":
            tx = x_left + max(pad_x, col_width - pad_x - tw)
        else:
            tx = x_left + pad_x
        self.draw_text(tx, y_baseline, text, font=font, size=size, rgb=rgb)

    def section_heading(self, title: str) -> None:
        self.y -= 10.0
        self.ensure_space(28.0)
        self.draw_text(self.MARGIN_L, self.y, title, font="F2", size=11.5, rgb=(0.06, 0.09, 0.16))
        self.y -= 5.0
        self.draw_line(self.MARGIN_L, self.y, self.MARGIN_L + self.CONTENT_W, self.y, rgb=(0.23, 0.51, 0.96), width=1.2)
        self.y -= 12.0

    def to_pdf_bytes(self) -> bytes:
        total_pages = len(self.pages)
        for idx, page_cmds in enumerate(self.pages, start=1):
            footer_txt = f"Delta Test AI  |  Page {idx} of {total_pages}"
            page_cmds.append(
                f"0.60 w 0.82 0.86 0.91 RG {self.MARGIN_L:.2f} 38.00 m {self.PAGE_W - self.MARGIN_R:.2f} 38.00 l S"
            )
            page_cmds.append(
                f"BT /F1 8.00 Tf 0.45 0.52 0.62 rg 1 0 0 1 {self.MARGIN_L:.2f} 26.00 Tm ({_pdf_esc(footer_txt)}) Tj ET"
            )

        # Build PDF object list:
        # 1: Catalog, 2: Pages, 3: F1 Helvetica, 4: F2 Helvetica-Bold, 5: F3 Courier
        # Then for each page: Page obj + Content stream obj
        objects: list[bytes] = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"",  # placeholder for /Pages
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>",
        ]

        page_obj_ids: list[int] = []
        for page_cmds in self.pages:
            stream_bytes = "\n".join(page_cmds).encode("latin-1", errors="replace")
            compressed = zlib.compress(stream_bytes)
            page_id = len(objects) + 1
            content_id = len(objects) + 2
            page_obj_ids.append(page_id)
            objects.append(
                (
                    f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {int(self.PAGE_W)} {int(self.PAGE_H)}] "
                    f"/Resources << /Font << /F1 3 0 R /F2 4 0 R /F3 5 0 R >> >> "
                    f"/Contents {content_id} 0 R >>"
                ).encode("ascii")
            )
            objects.append(
                f"<< /Length {len(compressed)} /Filter /FlateDecode >>\nstream\n".encode("ascii")
                + compressed
                + b"\nendstream"
            )

        kids_ref = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
        objects[1] = f"<< /Type /Pages /Kids [ {kids_ref} ] /Count {len(page_obj_ids)} >>".encode("ascii")

        out = io.BytesIO()
        out.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets: list[int] = [0]
        for idx, obj in enumerate(objects, start=1):
            offsets.append(out.tell())
            out.write(f"{idx} 0 obj\n".encode("ascii"))
            out.write(obj)
            out.write(b"\nendobj\n")

        xref_pos = out.tell()
        out.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
        out.write(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            out.write(f"{off:010d} 00000 n \n".encode("ascii"))
        out.write(
            (
                f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
                f"startxref\n{xref_pos}\n%%EOF\n"
            ).encode("ascii")
        )
        return out.getvalue()


def build_pdf_report(
    report: dict[str, Any],
    parsed_tests: dict[str, Any],
    generated_code: str = "",
    *,
    include_code: bool = True,
) -> bytes:
    """Build a professionally formatted, aligned PDF unit test report."""
    status = str(report.get("status", "unknown")).lower()
    exec_status = str(report.get("execution_status") or status.upper())
    failure_cat = str(report.get("failure_category") or "none")
    status_rgb = _STATUS_COLORS_RGB.get(status, (0.20, 0.25, 0.33))
    if exec_status in {"BLOCKED", "TIMED_OUT", "INFRA_ERROR"}:
        status_rgb = (0.71, 0.33, 0.04) if exec_status == "BLOCKED" else (0.75, 0.07, 0.24)
    short_sha = str(report.get("short_sha", "commit"))
    counts = parsed_tests.get("counts", {})
    total_tests = int(parsed_tests.get("total", 0))
    tests_generated = int(report.get("tests_generated_count") or parsed_tests.get("tests_generated") or total_tests)
    tests_collected = int(parsed_tests.get("tests_collected") or total_tests)
    tests_executed = int(parsed_tests.get("tests_executed") or (int(counts.get("passed", 0)) + int(counts.get("failed", 0)) + int(counts.get("skipped", 0))))
    collection_errors = int(parsed_tests.get("collection_errors") or 0)
    passed_tests = int(counts.get("passed", 0))
    pass_rate = parsed_tests.get("pass_rate", 0.0)
    attempts = int(report.get("attempts", 0))
    repaired = bool(report.get("repair_attempted", False))
    duration = report.get("duration_seconds", 0.0)
    source_label = str(report.get("source_label") or "Local Repository")
    repo_url = str(report.get("repo_url") or "")

    pdf = _PdfCanvas(f"Delta Test AI - Unit Test Report ({short_sha})")

    # 1. Header Banner
    banner_h = 54.0
    pdf.draw_rect(pdf.MARGIN_L, pdf.y - banner_h, pdf.CONTENT_W, banner_h, fill_rgb=(0.06, 0.09, 0.16))
    pdf.draw_text(
        pdf.MARGIN_L + 14.0,
        pdf.y - 22.0,
        "DELTA TEST AI  |  Unit Test Execution Report",
        font="F2",
        size=13.5,
        rgb=(1.0, 1.0, 1.0),
    )
    pdf.draw_text(
        pdf.MARGIN_L + 14.0,
        pdf.y - 39.0,
        f"Commit {short_sha}  |  Source: {source_label}  |  Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        font="F1",
        size=8.5,
        rgb=(0.64, 0.72, 0.84),
    )
    # Status Pill on top-right of banner
    pill_w = 78.0
    pill_x = pdf.MARGIN_L + pdf.CONTENT_W - pill_w - 12.0
    pdf.draw_rect(pill_x, pdf.y - 34.0, pill_w, 20.0, fill_rgb=status_rgb)
    pdf.draw_text_aligned(pill_x, pill_w, pdf.y - 27.5, exec_status, align="center", font="F2", size=8.5, rgb=(1.0, 1.0, 1.0))
    pdf.y -= banner_h + 10.0

    # 2. KPI Summary Boxes (5 x 105.6 = 528 pt)
    kpi_h = 40.0
    col_w = pdf.CONTENT_W / 5.0
    kpis = [
        ("EXECUTION STATUS", exec_status, status_rgb),
        ("PASS RATE", f"{pass_rate}%" if tests_executed > 0 else "N/A", (0.06, 0.09, 0.16)),
        ("PASSED / EXECUTED", f"{passed_tests} / {tests_executed}", (0.08, 0.50, 0.24) if passed_tests == tests_executed and tests_executed > 0 else (0.06, 0.09, 0.16)),
        ("GEN / COLLECTED", f"{tests_generated} / {tests_collected} (err:{collection_errors})", (0.43, 0.16, 0.85) if collection_errors > 0 else (0.06, 0.09, 0.16)),
        ("DURATION", f"{duration}s", (0.06, 0.09, 0.16)),
    ]
    for i, (lbl, val, col) in enumerate(kpis):
        kx = pdf.MARGIN_L + i * col_w
        pdf.draw_rect(kx, pdf.y - kpi_h, col_w, kpi_h, fill_rgb=(0.97, 0.98, 0.99), stroke_rgb=(0.80, 0.84, 0.88))
        pdf.draw_text_aligned(kx, col_w, pdf.y - 14.0, lbl, align="center", font="F2", size=7.2, rgb=(0.39, 0.45, 0.55))
        pdf.draw_text_aligned(kx, col_w, pdf.y - 30.0, val, align="center", font="F2", size=10.5, rgb=col)
    pdf.y -= kpi_h + 8.0

    # 3. Commit & Execution Metadata Table
    pdf.section_heading("1. Commit & Execution Metadata")
    meta_rows = [
        ("Run ID", str(report.get("run_id", "-"))),
        ("Commit SHA", str(report.get("commit_sha", "-"))),
        ("Commit Message", str(report.get("commit_message", "") or "(no commit message)")),
        ("Repository Source", f"{source_label}" + (f" ({repo_url})" if repo_url else "")),
        ("Run Timestamp", _format_utc(str(report.get("timestamp", "")))),
        ("Target Files", ", ".join(report.get("target_files") or []) or "-"),
        ("Failure Category", str(report.get("failure_category") or "none")),
        ("Code Coverage", f"{(report.get('coverage_report') or {}).get('line_coverage_pct', 0)}% ({(report.get('coverage_report') or {}).get('covered_lines', 0)}/{(report.get('coverage_report') or {}).get('num_statements', 0)} lines)" if (report.get("coverage_report") or {}).get("measured") else "Not measured"),
        ("Dependencies", f"{(report.get('dependency_report') or {}).get('package_manager', 'none')} ({(report.get('dependency_report') or {}).get('status', 'none')})"),
        ("Generated Suite", str(report.get("generated_test_path") or "-")),
        ("Sandbox Exit Code", str(report.get("sandbox_exit_code") if report.get("sandbox_exit_code") is not None else "-")),
    ]
    if report.get("rationale"):
        meta_rows.append(("Test Rationale", str(report["rationale"])))
    if report.get("skip_reason"):
        meta_rows.append(("Skip Reason", str(report["skip_reason"])))
    if report.get("error"):
        meta_rows.append(("Error Detail", str(report["error"])))

    label_w = 136.0
    val_w = pdf.CONTENT_W - label_w
    for k, v in meta_rows:
        wrapped = _wrap_text(v, val_w - 14.0, "F1", 8.8)
        row_h = max(20.0, len(wrapped) * 12.0 + 9.0)
        pdf.ensure_space(row_h)
        y_bot = pdf.y - row_h
        pdf.draw_rect(pdf.MARGIN_L, y_bot, label_w, row_h, fill_rgb=(0.96, 0.97, 0.99), stroke_rgb=(0.80, 0.84, 0.88))
        pdf.draw_rect(pdf.MARGIN_L + label_w, y_bot, val_w, row_h, fill_rgb=(1.0, 1.0, 1.0), stroke_rgb=(0.80, 0.84, 0.88))
        pdf.draw_text(pdf.MARGIN_L + 7.0, pdf.y - 13.5, k, font="F2", size=8.5, rgb=(0.20, 0.25, 0.33))
        for li, line in enumerate(wrapped):
            pdf.draw_text(pdf.MARGIN_L + label_w + 7.0, pdf.y - 13.5 - li * 12.0, line, font="F1", size=8.8, rgb=(0.06, 0.09, 0.16))
        pdf.y = y_bot

    # 4. Dynamic Lifecycle Stages & Module Coverage
    sec_idx = 2
    stages = report.get("lifecycle_stages") or []
    if stages:
        pdf.section_heading(f"{sec_idx}. Execution Lifecycle Stages")
        sec_idx += 1
        st_cols = [34.0, 200.0, 74.0, 62.0, 158.0]  # 528 pt
        for si, st in enumerate(stages, start=1):
            st_name = str(st.get("name", ""))
            st_stat = str(st.get("status", "")).upper()
            st_dur = f"{st.get('duration_seconds', 0)}s"
            st_det = str(st.get("detail", ""))[:40]
            st_rgb = _STATUS_COLORS_RGB.get(st_stat.lower(), (0.20, 0.25, 0.33))
            pdf.ensure_space(19.0)
            y_bot = pdf.y - 19.0
            bg = (1.0, 1.0, 1.0) if si % 2 == 1 else (0.97, 0.98, 0.99)
            cx = pdf.MARGIN_L
            for cw in st_cols:
                pdf.draw_rect(cx, y_bot, cw, 19.0, fill_rgb=bg, stroke_rgb=(0.82, 0.86, 0.90))
                cx += cw
            pdf.draw_text_aligned(pdf.MARGIN_L, st_cols[0], pdf.y - 12.5, str(st.get("step", si)), align="center", font="F1", size=8.0, rgb=(0.39, 0.45, 0.55))
            pdf.draw_text(pdf.MARGIN_L + st_cols[0] + 6.0, pdf.y - 12.5, st_name, font="F1", size=8.2, rgb=(0.06, 0.09, 0.16))
            pdf.draw_text_aligned(pdf.MARGIN_L + st_cols[0] + st_cols[1], st_cols[2], pdf.y - 12.5, st_stat, align="center", font="F2", size=7.8, rgb=st_rgb)
            pdf.draw_text_aligned(pdf.MARGIN_L + st_cols[0] + st_cols[1] + st_cols[2], st_cols[3], pdf.y - 12.5, st_dur, align="right", font="F3", size=8.0, rgb=(0.20, 0.25, 0.33))
            pdf.draw_text(pdf.MARGIN_L + st_cols[0] + st_cols[1] + st_cols[2] + st_cols[3] + 6.0, pdf.y - 12.5, st_det, font="F1", size=7.6, rgb=(0.35, 0.40, 0.50))
            pdf.y = y_bot

    cov = report.get("coverage_report") or {}
    cov_mods = cov.get("modules") or []
    if cov.get("measured") and cov_mods:
        pdf.section_heading(f"{sec_idx}. Module Code Coverage Breakdown")
        sec_idx += 1
        c_cols = [288.0, 90.0, 70.0, 80.0]  # 528 pt
        for mi, mod in enumerate(cov_mods[:15], start=1):
            m_file = str(mod.get("file", ""))[:52]
            m_stmts = f"{mod.get('covered', 0)} / {mod.get('statements', 0)}"
            m_pct = float(mod.get("percent", 0.0))
            pdf.ensure_space(19.0)
            y_bot = pdf.y - 19.0
            bg = (1.0, 1.0, 1.0) if mi % 2 == 1 else (0.97, 0.98, 0.99)
            cx = pdf.MARGIN_L
            for cw in c_cols:
                pdf.draw_rect(cx, y_bot, cw, 19.0, fill_rgb=bg, stroke_rgb=(0.82, 0.86, 0.90))
                cx += cw
            pdf.draw_text(pdf.MARGIN_L + 6.0, pdf.y - 12.5, m_file, font="F3", size=8.0, rgb=(0.06, 0.09, 0.16))
            pdf.draw_text_aligned(pdf.MARGIN_L + c_cols[0], c_cols[1], pdf.y - 12.5, m_stmts, align="center", font="F3", size=8.0, rgb=(0.20, 0.25, 0.33))
            pdf.draw_text_aligned(pdf.MARGIN_L + c_cols[0] + c_cols[1], c_cols[2], pdf.y - 12.5, f"{m_pct:.1f}%", align="right", font="F2", size=8.0, rgb=(0.08, 0.50, 0.24) if m_pct >= 80 else (0.71, 0.33, 0.04))
            bar_x = pdf.MARGIN_L + c_cols[0] + c_cols[1] + c_cols[2] + 8.0
            bar_w = c_cols[3] - 16.0
            pdf.draw_rect(bar_x, y_bot + 6.5, bar_w, 6.0, fill_rgb=(0.89, 0.91, 0.94))
            pdf.draw_rect(bar_x, y_bot + 6.5, max(1.0, bar_w * min(1.0, m_pct / 100.0)), 6.0, fill_rgb=(0.08, 0.50, 0.24) if m_pct >= 80 else (0.23, 0.51, 0.96))
            pdf.y = y_bot

    # Unit Test Case Results Table
    pdf.section_heading(f"{sec_idx}. Unit Test Case Results")
    sec_idx += 1
    cases = parsed_tests.get("cases", [])
    cols = [32.0, 70.0, 286.0, 140.0]  # sum = 528.0 pt

    def _resolve_target(case_name: str, fallback: str) -> str:
        t_files = [str(f) for f in (report.get("target_files") or []) if f]
        if not t_files:
            return fallback
        if len(t_files) == 1:
            return t_files[0]
        low = case_name.lower()
        for f in t_files:
            stem = f.rsplit("/", 1)[-1].split(".")[0].lower()
            if stem and stem in low:
                return f
        return ", ".join(t_files[:2])

    def _draw_cases_header() -> None:
        hdr_h = 22.0
        y_bot = pdf.y - hdr_h
        headers = [("#", "center"), ("STATUS", "center"), ("TEST CASE", "left"), ("TARGET SOURCE / RUN", "right")]
        cx = pdf.MARGIN_L
        for (title, align), cw in zip(headers, cols):
            pdf.draw_rect(cx, y_bot, cw, hdr_h, fill_rgb=(0.12, 0.16, 0.23), stroke_rgb=(0.12, 0.16, 0.23))
            pdf.draw_text_aligned(cx, cw, pdf.y - 14.5, title, align=align, font="F2", size=8.0, rgb=(1.0, 1.0, 1.0))
            cx += cw
        pdf.y = y_bot

    if cases:
        pdf.ensure_space(46.0)
        _draw_cases_header()
        for idx, case in enumerate(cases, start=1):
            c_status = str(case.get("status", "unknown")).lower()
            c_rgb = _STATUS_COLORS_RGB.get(c_status, (0.20, 0.25, 0.33))
            name = str(case.get("name", ""))
            pretty = _prettify_test_name(name)
            file_info = _resolve_target(name, str(case.get("file", "")))
            prog = str(case.get("progress", ""))
            right_txt = f"{file_info} [{prog}]" if prog else file_info

            name_lines = _wrap_text(name, cols[2] - 12.0, "F3", 8.2)
            pretty_lines = _wrap_text(pretty, cols[2] - 12.0, "F1", 7.8)
            right_lines = _wrap_text(right_txt, cols[3] - 12.0, "F3", 7.8)
            row_h = max(24.0, (len(name_lines) + len(pretty_lines)) * 10.5 + 9.0, len(right_lines) * 10.5 + 9.0)

            if pdf.ensure_space(row_h):
                _draw_cases_header()

            bg = (1.0, 1.0, 1.0) if idx % 2 == 1 else (0.97, 0.98, 0.99)
            y_bot = pdf.y - row_h
            cx = pdf.MARGIN_L
            for cw in cols:
                pdf.draw_rect(cx, y_bot, cw, row_h, fill_rgb=bg, stroke_rgb=(0.82, 0.86, 0.90))
                cx += cw

            x0 = pdf.MARGIN_L
            x1 = x0 + cols[0]
            x2 = x1 + cols[1]
            x3 = x2 + cols[2]

            pdf.draw_text_aligned(x0, cols[0], pdf.y - 14.0, str(idx), align="center", font="F1", size=8.5, rgb=(0.39, 0.45, 0.55))
            pdf.draw_text_aligned(x1, cols[1], pdf.y - 14.0, c_status.upper(), align="center", font="F2", size=8.0, rgb=c_rgb)

            ty = pdf.y - 12.5
            for ln in name_lines:
                pdf.draw_text(x2 + 6.0, ty, ln, font="F3", size=8.2, rgb=(0.06, 0.09, 0.16))
                ty -= 10.5
            for ln in pretty_lines:
                pdf.draw_text(x2 + 6.0, ty, ln, font="F1", size=7.8, rgb=(0.39, 0.45, 0.55))
                ty -= 10.5

            for ri, ln in enumerate(right_lines):
                pdf.draw_text_aligned(x3, cols[3], pdf.y - 13.5 - ri * 10.5, ln, align="right", font="F3", size=7.8, rgb=(0.28, 0.33, 0.41))

            pdf.y = y_bot
    else:
        msg = str(report.get("skip_reason") or report.get("error") or "No pytest unit test cases were executed for this run.")
        for ln in _wrap_text(msg, pdf.CONTENT_W, "F1", 9.0):
            pdf.ensure_space(14.0)
            pdf.draw_text(pdf.MARGIN_L, pdf.y, ln, font="F1", size=9.0, rgb=(0.35, 0.40, 0.50))
            pdf.y -= 13.0

    # Helper for monospace blocks (failures, warnings, code)
    def _draw_mono_block(raw_lines: list[str], *, bg: tuple[float, float, float], border: tuple[float, float, float], fg: tuple[float, float, float]) -> None:
        wrapped_all: list[str] = []
        for rl in raw_lines:
            wrapped_all.extend(_wrap_text(rl, pdf.CONTENT_W - 16.0, "F3", 7.8))
        line_h = 10.5
        idx = 0
        while idx < len(wrapped_all):
            avail = max(30.0, pdf.y - pdf.BOTTOM_Y - 12.0)
            max_lines = max(1, int(avail // line_h))
            chunk = wrapped_all[idx : idx + max_lines]
            box_h = len(chunk) * line_h + 12.0
            if pdf.ensure_space(box_h):
                continue
            y_bot = pdf.y - box_h
            pdf.draw_rect(pdf.MARGIN_L, y_bot, pdf.CONTENT_W, box_h, fill_rgb=bg, stroke_rgb=border)
            cy = pdf.y - 12.5
            for ln in chunk:
                pdf.draw_text(pdf.MARGIN_L + 8.0, cy, ln, font="F3", size=7.8, rgb=fg)
                cy -= line_h
            pdf.y = y_bot - 6.0
            idx += len(chunk)

    failures_block = str(parsed_tests.get("failures_block") or "").strip()
    if failures_block:
        pdf.section_heading(f"{sec_idx}. Failure & Traceback Details")
        sec_idx += 1
        _draw_mono_block(failures_block.splitlines()[:120], bg=(1.0, 0.95, 0.95), border=(0.99, 0.79, 0.79), fg=(0.60, 0.11, 0.11))

    warnings_block = str(parsed_tests.get("warnings_block") or "").strip()
    if warnings_block:
        pdf.section_heading(f"{sec_idx}. Pytest Warnings Summary")
        sec_idx += 1
        _draw_mono_block(warnings_block.splitlines()[:80], bg=(1.0, 0.98, 0.92), border=(0.99, 0.90, 0.54), fg=(0.57, 0.25, 0.05))

    if include_code and generated_code.strip():
        pdf.section_heading(f"{sec_idx}. Generated Pytest Suite")
        numbered = [f"{i:4d} | {ln}" for i, ln in enumerate(generated_code.splitlines(), start=1)]
        _draw_mono_block(numbered, bg=(0.97, 0.98, 0.99), border=(0.80, 0.84, 0.88), fg=(0.06, 0.09, 0.16))

    return pdf.to_pdf_bytes()


def build_sarif_report(
    report: dict[str, Any],
    parsed_tests: dict[str, Any],
) -> bytes:
    """Build an industry-standard SARIF v2.1.0 report covering test failures and security findings."""
    results: list[dict[str, Any]] = []
    target_files = [str(f) for f in (report.get("target_files") or []) if f]
    default_uri = target_files[0] if target_files else "repository"

    for case in parsed_tests.get("cases") or []:
        c_status = str(case.get("status", "")).lower()
        if c_status in {"failed", "error"}:
            results.append(
                {
                    "ruleId": "deltatest/unit-test-failure",
                    "level": "error",
                    "message": {
                        "text": f"Test '{case.get('name', 'unknown')}' {c_status.upper()} on commit {report.get('short_sha', '')}."
                    },
                    "locations": [{"physicalLocation": {"artifactLocation": {"uri": default_uri}}}],
                }
            )

    for finding in report.get("security_findings") or []:
        results.append(
            {
                "ruleId": "deltatest/static-security-finding",
                "level": "warning",
                "message": {"text": str(finding.get("issue") or "Security warning detected in commit diff.")},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": str(finding.get("file") or default_uri)}
                        }
                    }
                ],
            }
        )

    sarif = {
        "$schema": "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/master/Schemata/sarif-schema-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "Delta Test AI",
                        "version": "1.4.2",
                        "informationUri": "https://github.com/UdayTeja21/DeltaTest-AI",
                    }
                },
                "results": results,
            }
        ],
    }
    return json.dumps(sarif, indent=2).encode("utf-8")
