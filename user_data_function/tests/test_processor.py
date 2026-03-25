"""Tests for the Excel processor — load, mark, save, summary."""

import pytest
from datetime import date
from io import BytesIO

from openpyxl import Workbook, load_workbook as openpyxl_load
from openpyxl.styles import PatternFill

from excel.processor import (
    load_workbook,
    mark_errors,
    save_workbook,
    build_summary,
    ERROR_FILL,
    WARNING_FILL,
)
from validators.engine import ValidationResult, validate_workbook
from validators.rules import VALIDATION_RULES


def _wb_to_bytes(wb: Workbook) -> bytes:
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.read()


def _make_simple_wb() -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.append(["ID", "Name"])
    ws.append([1, "Alice"])
    ws.append([2, "Bob"])
    return wb


# ── Load / Save ─────────────────────────────────────────────────────

class TestExcelProcessor:
    def test_load_workbook_from_bytes(self):
        original = _make_simple_wb()
        data = _wb_to_bytes(original)
        loaded = load_workbook(data)
        assert loaded.active.cell(row=2, column=1).value == 1

    def test_save_workbook_to_bytes(self):
        wb = _make_simple_wb()
        data = save_workbook(wb)
        assert isinstance(data, bytes)
        assert len(data) > 0
        reloaded = openpyxl_load(BytesIO(data))
        assert reloaded.active.cell(row=2, column=2).value == "Alice"


# ── Marking ─────────────────────────────────────────────────────────

    def test_mark_error_applies_red_fill(self):
        wb = _make_simple_wb()
        results = [ValidationResult(row=2, column="ID", col_index=1, severity="error", message="bad")]
        mark_errors(wb, results)
        cell = wb.active.cell(row=2, column=1)
        assert cell.fill.start_color.rgb == ERROR_FILL.start_color.rgb

    def test_mark_warning_applies_yellow_fill(self):
        wb = _make_simple_wb()
        results = [ValidationResult(row=2, column="Name", col_index=2, severity="warning", message="warn")]
        mark_errors(wb, results)
        cell = wb.active.cell(row=2, column=2)
        assert cell.fill.start_color.rgb == WARNING_FILL.start_color.rgb

    def test_mark_error_adds_comment(self):
        wb = _make_simple_wb()
        results = [ValidationResult(row=2, column="ID", col_index=1, severity="error", message="bad value")]
        mark_errors(wb, results)
        cell = wb.active.cell(row=2, column=1)
        assert cell.comment is not None
        assert "[ERROR] bad value" in cell.comment.text

    def test_multiple_errors_same_cell_concatenate_comments(self):
        wb = _make_simple_wb()
        results = [
            ValidationResult(row=2, column="ID", col_index=1, severity="error", message="first error"),
            ValidationResult(row=2, column="ID", col_index=1, severity="warning", message="second warning"),
        ]
        mark_errors(wb, results)
        cell = wb.active.cell(row=2, column=1)
        assert "[ERROR] first error" in cell.comment.text
        assert "[WARNING] second warning" in cell.comment.text

    def test_summary_sheet_created(self):
        wb = _make_simple_wb()
        results = [ValidationResult(row=2, column="ID", col_index=1, severity="error", message="bad")]
        mark_errors(wb, results)
        assert "Validation_Summary" in wb.sheetnames


# ── Build Summary ───────────────────────────────────────────────────

class TestBuildSummary:
    def test_empty_results(self):
        s = build_summary([])
        assert s["total_errors"] == 0
        assert s["total_warnings"] == 0

    def test_counts_correctly(self):
        results = [
            ValidationResult(row=2, column="ID", col_index=1, severity="error", message="required"),
            ValidationResult(row=3, column="ID", col_index=1, severity="error", message="required"),
            ValidationResult(row=2, column="Name", col_index=2, severity="warning", message="length"),
        ]
        s = build_summary(results)
        assert s["total_errors"] == 2
        assert s["total_warnings"] == 1
        assert s["by_column"]["ID"] == 2
        assert s["by_column"]["Name"] == 1


# ── End-to-End ──────────────────────────────────────────────────────

class TestEndToEnd:
    def test_full_pipeline_with_sample_excel(self):
        """Load sample Excel, validate, mark and verify results survive round-trip."""
        from tests.generate_sample import generate_sample
        import tempfile, os

        with tempfile.TemporaryDirectory() as tmp:
            path = generate_sample(os.path.join(tmp, "test.xlsx"))
            with open(path, "rb") as f:
                data = f.read()

        wb = load_workbook(data)
        results = validate_workbook(wb, VALIDATION_RULES)
        mark_errors(wb, results)
        output = save_workbook(wb)

        # Verify we got results
        assert len(results) > 0
        summary = build_summary(results)
        assert summary["total_errors"] > 0

        # Verify output is valid Excel
        reloaded = openpyxl_load(BytesIO(output))
        assert "Validation_Summary" in reloaded.sheetnames

        # Verify marked cells maintained
        ws = reloaded.active
        # Row 22 (ID=None) should have a comment on col 1
        id_cell = ws.cell(row=22, column=1)
        assert id_cell.comment is not None
