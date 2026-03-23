"""Excel processor — load, mark errors and serialize workbooks with openpyxl."""

from collections import Counter
from io import BytesIO

from openpyxl import Workbook, load_workbook as _load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import PatternFill

from validators.engine import ValidationResult

# Visual styles for cell marking
ERROR_FILL = PatternFill(start_color="FFCCCC", end_color="FFCCCC", fill_type="solid")
WARNING_FILL = PatternFill(start_color="FFFFCC", end_color="FFFFCC", fill_type="solid")

COMMENT_AUTHOR = "Automatic Validator"


def load_workbook(data: bytes) -> Workbook:
    """Load an Excel workbook from raw bytes."""
    return _load_workbook(filename=BytesIO(data))


def mark_errors(wb: Workbook, results: list[ValidationResult]) -> Workbook:
    """Apply visual error/warning marks on cells and add a summary sheet."""
    ws = wb.active

    for result in results:
        cell = ws.cell(row=result.row, column=result.col_index)

        # Apply fill colour
        if result.severity == "error":
            cell.fill = ERROR_FILL
        else:
            cell.fill = WARNING_FILL

        # Build comment text — concatenate if the cell already has one
        new_line = f"[{result.severity.upper()}] {result.message}"
        if cell.comment and cell.comment.text:
            new_line = f"{cell.comment.text}\n{new_line}"
        cell.comment = Comment(new_line, COMMENT_AUTHOR)

    # Add summary sheet
    _add_summary_sheet(wb, results)
    return wb


def save_workbook(wb: Workbook) -> bytes:
    """Serialize an openpyxl Workbook to bytes."""
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.read()


def build_summary(results: list[ValidationResult]) -> dict:
    """Build a JSON-serialisable summary dict from validation results."""
    by_column: Counter[str] = Counter()
    by_rule: Counter[str] = Counter()
    total_errors = 0
    total_warnings = 0

    for r in results:
        by_column[r.column] += 1
        by_rule[r.message] += 1
        if r.severity == "error":
            total_errors += 1
        else:
            total_warnings += 1

    return {
        "total_errors": total_errors,
        "total_warnings": total_warnings,
        "by_column": dict(by_column),
        "by_rule": dict(by_rule),
    }


def _add_summary_sheet(wb: Workbook, results: list[ValidationResult]) -> None:
    """Append a 'Validation_Summary' sheet with aggregated results."""
    sheet_name = "Validation_Summary"
    if sheet_name in wb.sheetnames:
        del wb[sheet_name]

    summary_ws = wb.create_sheet(title=sheet_name)
    summary = build_summary(results)

    # Header section
    summary_ws.append(["Validation Summary"])
    summary_ws.append([])
    summary_ws.append(["Total errors", summary["total_errors"]])
    summary_ws.append(["Total warnings", summary["total_warnings"]])
    summary_ws.append([])

    # By column
    summary_ws.append(["Errors by Column"])
    summary_ws.append(["Column", "Count"])
    for col_name, count in sorted(summary["by_column"].items()):
        summary_ws.append([col_name, count])
    summary_ws.append([])

    # By rule
    summary_ws.append(["Errors by Rule"])
    summary_ws.append(["Rule", "Count"])
    for rule_msg, count in sorted(summary["by_rule"].items()):
        summary_ws.append([rule_msg, count])
