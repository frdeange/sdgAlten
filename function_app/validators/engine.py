"""Validation engine — applies rules on an openpyxl workbook."""

import re
from dataclasses import dataclass
from datetime import date, datetime

from openpyxl import Workbook

from .rules import ValidationRule


@dataclass
class ValidationResult:
    """Represents a single validation failure."""
    row: int
    column: str
    col_index: int
    severity: str
    message: str
    cell_value: object = None


def _check_required(value: object, _params: dict) -> bool:
    """Return True if the value is present (not None/empty)."""
    if value is None:
        return False
    if isinstance(value, str) and value.strip() == "":
        return False
    return True


def _check_data_type(value: object, params: dict) -> bool:
    """Return True if value matches the expected type."""
    expected = params.get("expected_type", "str")
    if value is None:
        return True  # emptiness is handled by the 'required' rule

    if expected == "int":
        return isinstance(value, (int,)) and not isinstance(value, bool)
    if expected == "float":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "date":
        return isinstance(value, (date, datetime))
    if expected == "str":
        return isinstance(value, str)
    return True


def _check_range(value: object, params: dict) -> bool:
    """Return True if numeric value is within [min_value, max_value]."""
    if value is None:
        return True
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return True  # type mismatch handled by data_type rule

    min_val = params.get("min_value")
    max_val = params.get("max_value")
    if min_val is not None and value < min_val:
        return False
    if max_val is not None and value > max_val:
        return False
    return True


def _check_allowed_values(value: object, params: dict) -> bool:
    """Return True if value is in the allowed list (case-insensitive)."""
    if value is None:
        return True
    allowed = [v.lower() for v in params.get("values", [])]
    return str(value).strip().lower() in allowed


def _check_text_length(value: object, params: dict) -> bool:
    """Return True if text length is within bounds."""
    if value is None:
        return True
    text = str(value)
    min_len = params.get("min_length", 0)
    max_len = params.get("max_length", float("inf"))
    return min_len <= len(text) <= max_len


def _check_pattern(value: object, params: dict) -> bool:
    """Return True if value matches the regex pattern."""
    if value is None:
        return True
    pattern = params.get("pattern", "")
    return bool(re.match(pattern, str(value)))


# Map rule_type → checker function
_RULE_CHECKERS = {
    "required": _check_required,
    "data_type": _check_data_type,
    "range": _check_range,
    "allowed_values": _check_allowed_values,
    "text_length": _check_text_length,
    "pattern": _check_pattern,
    # "unique" is handled separately via pre-scan
}


def _find_duplicates(ws, col_index: int, max_row: int) -> set[int]:
    """Return set of row numbers that have duplicate values in the given column."""
    seen: dict[object, list[int]] = {}
    for row in range(2, max_row + 1):
        val = ws.cell(row=row, column=col_index).value
        if val is None:
            continue
        key = val if not isinstance(val, str) else val.strip().lower()
        seen.setdefault(key, []).append(row)

    duplicate_rows: set[int] = set()
    for rows in seen.values():
        if len(rows) > 1:
            duplicate_rows.update(rows)
    return duplicate_rows


def validate_workbook(
    wb: Workbook,
    rules: list[ValidationRule],
) -> list[ValidationResult]:
    """Apply all validation rules on the active worksheet and return failures."""
    ws = wb.active
    if ws.max_row is None or ws.max_row < 2:
        return []

    # 1. Build header map: column_name → col_index (1-based)
    header_map: dict[str, int] = {}
    for col in range(1, (ws.max_column or 0) + 1):
        cell_val = ws.cell(row=1, column=col).value
        if cell_val is not None:
            header_map[str(cell_val).strip()] = col

    # 2. Pre-scan for unique rules
    unique_duplicates: dict[str, set[int]] = {}
    for rule in rules:
        if rule.rule_type == "unique" and rule.column in header_map:
            col_idx = header_map[rule.column]
            unique_duplicates[rule.column] = _find_duplicates(ws, col_idx, ws.max_row)

    # 3. Iterate rows and apply rules
    results: list[ValidationResult] = []

    for row in range(2, ws.max_row + 1):
        for rule in rules:
            if rule.column not in header_map:
                continue
            col_idx = header_map[rule.column]
            value = ws.cell(row=row, column=col_idx).value

            failed = False

            if rule.rule_type == "unique":
                if rule.column in unique_duplicates and row in unique_duplicates[rule.column]:
                    failed = True
            else:
                checker = _RULE_CHECKERS.get(rule.rule_type)
                if checker and not checker(value, rule.params):
                    failed = True

            if failed:
                results.append(ValidationResult(
                    row=row,
                    column=rule.column,
                    col_index=col_idx,
                    severity=rule.severity,
                    message=rule.message,
                    cell_value=value,
                ))

    return results
