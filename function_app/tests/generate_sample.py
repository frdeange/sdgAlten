#!/usr/bin/env python3
"""Generate a sample Excel file with valid and intentionally invalid rows."""

import sys
from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook


def generate_sample(output_path: str | Path | None = None) -> Path:
    """Create test_input.xlsx with ~20 valid rows and ~11 rows with errors."""
    if output_path is None:
        output_path = Path(__file__).parent / "sample_data" / "test_input.xlsx"
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    ws = wb.active
    ws.title = "Employees"

    headers = ["ID", "Name", "Email", "Age", "Hire_Date", "Department", "Salary"]
    ws.append(headers)

    # --- 20 valid rows ---
    valid_rows = [
        [1,  "Alice Johnson",   "alice@example.com",   30, date(2020, 1, 15),  "IT",        60000],
        [2,  "Bob Smith",       "bob@example.com",     45, date(2018, 3, 22),  "HR",        75000],
        [3,  "Carol Williams",  "carol@example.com",   28, date(2021, 7, 1),   "Sales",     50000],
        [4,  "David Brown",     "david@example.com",   35, date(2019, 11, 10), "Marketing", 65000],
        [5,  "Eva Davis",       "eva@example.com",     52, date(2015, 5, 20),  "Finance",   90000],
        [6,  "Frank Miller",    "frank@example.com",   41, date(2017, 8, 3),   "Operations",70000],
        [7,  "Grace Wilson",    "grace@example.com",   29, date(2022, 2, 14),  "IT",        55000],
        [8,  "Henry Moore",     "henry@example.com",   38, date(2016, 12, 5),  "HR",        72000],
        [9,  "Ivy Taylor",      "ivy@example.com",     33, date(2020, 6, 18),  "Sales",     48000],
        [10, "Jack Anderson",   "jack@example.com",    47, date(2014, 9, 25),  "Marketing", 82000],
        [11, "Karen Thomas",    "karen@example.com",   26, date(2023, 1, 8),   "Finance",   58000],
        [12, "Leo Jackson",     "leo@example.com",     55, date(2013, 4, 30),  "Operations",95000],
        [13, "Mia White",       "mia@example.com",     31, date(2019, 10, 12), "IT",        62000],
        [14, "Nathan Harris",   "nathan@example.com",  44, date(2016, 7, 21),  "HR",        77000],
        [15, "Olivia Martin",   "olivia@example.com",  36, date(2018, 2, 28),  "Sales",     53000],
        [16, "Paul Garcia",     "paul@example.com",    50, date(2012, 11, 15), "Marketing", 88000],
        [17, "Quinn Martinez",  "quinn@example.com",   27, date(2022, 8, 7),   "Finance",   46000],
        [18, "Rachel Robinson", "rachel@example.com",  39, date(2017, 3, 19),  "Operations",71000],
        [19, "Sam Clark",       "sam@example.com",     42, date(2015, 6, 11),  "IT",        68000],
        [20, "Tina Lewis",      "tina@example.com",    34, date(2020, 9, 4),   "HR",        63000],
    ]
    for row in valid_rows:
        ws.append(row)

    # --- Rows with intentional errors (rows 22-32 in the sheet) ---
    error_rows = [
        # Row 22: ID = None → required fails
        [None,  "No ID Person",  "noid@example.com",    25, date(2021, 1, 1), "IT",        40000],
        # Row 23: ID = "abc" → data_type fails
        ["abc", "Bad ID Type",   "badid@example.com",   30, date(2020, 5, 5), "HR",        50000],
        # Row 24: ID = 1 (duplicate) → unique fails
        [1,     "Duplicate ID",  "dup@example.com",     28, date(2022, 3, 3), "Sales",     45000],
        # Row 25: Name = "" → required fails
        [21,    "",              "noname@example.com",   35, date(2019, 7, 7), "Marketing", 60000],
        # Row 26: Name = "A" (1 char) → text_length warning
        [22,    "A",             "short@example.com",    40, date(2018, 9, 9), "Finance",   70000],
        # Row 27: Email invalid → pattern fails
        [23,    "Bad Email",     "noAtSign.com",         32, date(2020, 2, 2), "Operations",55000],
        # Row 28: Age = 150 → range fails
        [24,    "Old Person",    "old@example.com",     150, date(2017, 4, 4), "IT",        80000],
        # Row 29: Age = -5 → range fails
        [25,    "Young Person",  "young@example.com",    -5, date(2021, 6, 6), "HR",        35000],
        # Row 30: Hire_Date = text → data_type fails
        [26,    "Bad Date",      "baddate@example.com",  29, "not-a-date",     "Sales",     42000],
        # Row 31: Department = "Kitchen" → allowed_values fails
        [27,    "Wrong Dept",    "dept@example.com",     37, date(2019, 8, 8), "Kitchen",   65000],
        # Row 32: Salary = 999999 → range fails
        [28,    "Rich Person",   "rich@example.com",     45, date(2016, 10, 10),"Finance",  999999],
    ]
    for row in error_rows:
        ws.append(row)

    wb.save(output_path)
    print(f"Sample Excel generated: {output_path}")
    return output_path


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else None
    generate_sample(out)
