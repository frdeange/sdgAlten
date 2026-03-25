"""Validation rule definitions for Excel cell validation."""

from dataclasses import dataclass, field


@dataclass
class ValidationRule:
    """Represents a single validation rule to apply on a column."""
    column: str
    rule_type: str  # required, data_type, range, allowed_values, unique, text_length, pattern
    params: dict = field(default_factory=dict)
    severity: str = "error"  # "error" or "warning"
    message: str = ""


# Schema: ID (int), Name (str), Email (str), Age (int),
#          Hire_Date (date), Department (str), Salary (decimal/optional)

VALIDATION_RULES: list[ValidationRule] = [
    # --- ID ---
    ValidationRule(
        column="ID", rule_type="required", severity="error",
        message="ID field is required",
    ),
    ValidationRule(
        column="ID", rule_type="data_type",
        params={"expected_type": "int"}, severity="error",
        message="ID must be an integer",
    ),
    ValidationRule(
        column="ID", rule_type="range",
        params={"min_value": 1}, severity="error",
        message="ID must be greater than 0",
    ),
    ValidationRule(
        column="ID", rule_type="unique", severity="error",
        message="ID must not be duplicated",
    ),

    # --- Name ---
    ValidationRule(
        column="Name", rule_type="required", severity="error",
        message="Name field is required",
    ),
    ValidationRule(
        column="Name", rule_type="text_length",
        params={"min_length": 2, "max_length": 100}, severity="warning",
        message="Name should be between 2 and 100 characters",
    ),

    # --- Email ---
    ValidationRule(
        column="Email", rule_type="required", severity="error",
        message="Email field is required",
    ),
    ValidationRule(
        column="Email", rule_type="pattern",
        params={"pattern": r"^[^@\s]+@[^@\s]+\.[^@\s]+$"}, severity="error",
        message="Email must be a valid format (user@domain.tld)",
    ),

    # --- Age ---
    ValidationRule(
        column="Age", rule_type="required", severity="error",
        message="Age field is required",
    ),
    ValidationRule(
        column="Age", rule_type="data_type",
        params={"expected_type": "int"}, severity="error",
        message="Age must be an integer",
    ),
    ValidationRule(
        column="Age", rule_type="range",
        params={"min_value": 18, "max_value": 99}, severity="error",
        message="Age must be between 18 and 99",
    ),

    # --- Hire_Date ---
    ValidationRule(
        column="Hire_Date", rule_type="required", severity="error",
        message="Hire_Date field is required",
    ),
    ValidationRule(
        column="Hire_Date", rule_type="data_type",
        params={"expected_type": "date"}, severity="error",
        message="Hire_Date must be a valid date",
    ),

    # --- Department ---
    ValidationRule(
        column="Department", rule_type="required", severity="error",
        message="Department field is required",
    ),
    ValidationRule(
        column="Department", rule_type="allowed_values",
        params={"values": ["IT", "HR", "Sales", "Marketing", "Finance", "Operations"]},
        severity="error",
        message="Department must be one of: IT, HR, Sales, Marketing, Finance, Operations",
    ),

    # --- Salary (optional) ---
    ValidationRule(
        column="Salary", rule_type="data_type",
        params={"expected_type": "float"}, severity="error",
        message="Salary must be a number",
    ),
    ValidationRule(
        column="Salary", rule_type="range",
        params={"min_value": 15000, "max_value": 500000}, severity="error",
        message="Salary must be between 15,000 and 500,000",
    ),
]
