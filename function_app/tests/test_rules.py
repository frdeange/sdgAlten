"""Unit tests for validation rules and engine."""

import pytest
from datetime import date
from openpyxl import Workbook

from validators.engine import (
    ValidationResult,
    _check_required,
    _check_data_type,
    _check_range,
    _check_allowed_values,
    _check_text_length,
    _check_pattern,
    validate_workbook,
)
from validators.rules import ValidationRule


# ── Required ────────────────────────────────────────────────────────

class TestRequiredRule:
    def test_none_value_fails(self):
        assert _check_required(None, {}) is False

    def test_empty_string_fails(self):
        assert _check_required("", {}) is False

    def test_whitespace_only_fails(self):
        assert _check_required("   ", {}) is False

    def test_valid_value_passes(self):
        assert _check_required("hello", {}) is True

    def test_zero_passes(self):
        assert _check_required(0, {}) is True


# ── Data Type ───────────────────────────────────────────────────────

class TestDataTypeRule:
    def test_int_with_string_fails(self):
        assert _check_data_type("abc", {"expected_type": "int"}) is False

    def test_int_with_int_passes(self):
        assert _check_data_type(42, {"expected_type": "int"}) is True

    def test_int_with_float_fails(self):
        assert _check_data_type(3.14, {"expected_type": "int"}) is False

    def test_float_with_float_passes(self):
        assert _check_data_type(3.14, {"expected_type": "float"}) is True

    def test_float_with_int_passes(self):
        assert _check_data_type(42, {"expected_type": "float"}) is True

    def test_date_with_valid_date_passes(self):
        assert _check_data_type(date(2024, 1, 1), {"expected_type": "date"}) is True

    def test_date_with_string_fails(self):
        assert _check_data_type("not-a-date", {"expected_type": "date"}) is False

    def test_none_skipped(self):
        assert _check_data_type(None, {"expected_type": "int"}) is True

    def test_bool_not_int(self):
        assert _check_data_type(True, {"expected_type": "int"}) is False


# ── Range ───────────────────────────────────────────────────────────

class TestRangeRule:
    def test_below_min_fails(self):
        assert _check_range(5, {"min_value": 10}) is False

    def test_above_max_fails(self):
        assert _check_range(150, {"max_value": 99}) is False

    def test_within_range_passes(self):
        assert _check_range(50, {"min_value": 18, "max_value": 99}) is True

    def test_boundary_min_passes(self):
        assert _check_range(18, {"min_value": 18, "max_value": 99}) is True

    def test_boundary_max_passes(self):
        assert _check_range(99, {"min_value": 18, "max_value": 99}) is True

    def test_none_skipped(self):
        assert _check_range(None, {"min_value": 0}) is True

    def test_string_skipped(self):
        assert _check_range("abc", {"min_value": 0}) is True


# ── Allowed Values ──────────────────────────────────────────────────

class TestAllowedValuesRule:
    def test_valid_value_passes(self):
        assert _check_allowed_values("IT", {"values": ["IT", "HR"]}) is True

    def test_invalid_value_fails(self):
        assert _check_allowed_values("Kitchen", {"values": ["IT", "HR"]}) is False

    def test_case_insensitive(self):
        assert _check_allowed_values("it", {"values": ["IT", "HR"]}) is True

    def test_none_skipped(self):
        assert _check_allowed_values(None, {"values": ["IT"]}) is True


# ── Text Length ─────────────────────────────────────────────────────

class TestTextLengthRule:
    def test_too_short_fails(self):
        assert _check_text_length("A", {"min_length": 2}) is False

    def test_too_long_fails(self):
        assert _check_text_length("ABCDEF", {"max_length": 3}) is False

    def test_exact_boundary_passes(self):
        assert _check_text_length("AB", {"min_length": 2, "max_length": 5}) is True

    def test_none_skipped(self):
        assert _check_text_length(None, {"min_length": 1}) is True


# ── Pattern ─────────────────────────────────────────────────────────

class TestPatternRule:
    def test_email_with_at_passes(self):
        assert _check_pattern("user@example.com", {"pattern": r"^[^@\s]+@[^@\s]+\.[^@\s]+$"}) is True

    def test_email_without_at_fails(self):
        assert _check_pattern("noAtSign.com", {"pattern": r"^[^@\s]+@[^@\s]+\.[^@\s]+$"}) is False

    def test_none_skipped(self):
        assert _check_pattern(None, {"pattern": r".*"}) is True


# ── Unique (via engine) ────────────────────────────────────────────

class TestUniqueRule:
    def _make_wb(self, id_values: list) -> Workbook:
        wb = Workbook()
        ws = wb.active
        ws.append(["ID"])
        for v in id_values:
            ws.append([v])
        return wb

    def test_duplicate_detected(self):
        wb = self._make_wb([1, 2, 3, 1])
        rules = [ValidationRule(column="ID", rule_type="unique", severity="error", message="dup")]
        results = validate_workbook(wb, rules)
        dup_rows = {r.row for r in results}
        assert 2 in dup_rows  # first occurrence of 1
        assert 5 in dup_rows  # second occurrence of 1

    def test_unique_values_pass(self):
        wb = self._make_wb([1, 2, 3, 4])
        rules = [ValidationRule(column="ID", rule_type="unique", severity="error", message="dup")]
        results = validate_workbook(wb, rules)
        assert len(results) == 0


# ── Engine integration ──────────────────────────────────────────────

class TestEngineIntegration:
    def _make_wb(self) -> Workbook:
        wb = Workbook()
        ws = wb.active
        ws.append(["ID", "Name", "Email", "Age"])
        ws.append([1, "Alice", "alice@example.com", 30])   # valid
        ws.append([None, "", "bad", 150])                    # multiple errors
        return wb

    def test_finds_errors_in_bad_row(self):
        wb = self._make_wb()
        rules = [
            ValidationRule(column="ID", rule_type="required", severity="error", message="required"),
            ValidationRule(column="Name", rule_type="required", severity="error", message="required"),
            ValidationRule(column="Email", rule_type="pattern",
                           params={"pattern": r"^[^@\s]+@[^@\s]+\.[^@\s]+$"},
                           severity="error", message="bad email"),
            ValidationRule(column="Age", rule_type="range",
                           params={"min_value": 18, "max_value": 99},
                           severity="error", message="out of range"),
        ]
        results = validate_workbook(wb, rules)
        row3_results = [r for r in results if r.row == 3]
        assert len(row3_results) == 4

    def test_valid_row_no_errors(self):
        wb = self._make_wb()
        rules = [
            ValidationRule(column="ID", rule_type="required", severity="error", message="required"),
        ]
        results = validate_workbook(wb, rules)
        row2_results = [r for r in results if r.row == 2]
        assert len(row2_results) == 0
