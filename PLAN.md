# Implementation Plan: PoC Azure Function — Excel Validation

> **Hybrid architecture**: Fabric orchestrates + Azure Functions executes  
> **Created**: 2026-03-23  
> **Status**: Pending implementation

---

## 1. Context and Problem

### Partner's current situation

The partner has a use case in **Microsoft Fabric**:

1. Receive an Excel file
2. Apply quality/validation rules cell by cell
3. Return the same Excel with erroneous cells marked (color + comment)

**Problem**: The cold start of Spark/Python in Fabric (~30s to several minutes even with Starter Pools) consumes most of the time budget of a 90-second SLA, before executing a single line of business logic.

### Architectural decision

We adopt **Option B: Hybrid Architecture (Fabric + Azure Functions)**:

- **Fabric** → orchestrator and central data store (OneLake, governance, pipelines, analytics)
- **Azure Functions** → low-latency compute for Excel validation logic
  - Cold start: ~1-3s on Premium plan (warm), ~0s on Dedicated
  - Python with openpyxl processes moderate-sized Excels in seconds
  - SLA achievable in <30s end-to-end

### Design decisions (agreed upon)

| Decision | Value |
|----------|-------|
| Quality rules | Generic examples (nulls, types, ranges, duplicates, format) |
| Excel structure | Fixed (known columns) |
| Error marking | Background color (red/yellow) + Cell comment |
| Triggers | HTTP (direct testing) + Blob (Fabric integration) |
| Scope | Functional locally (DevContainer) + scripts for Azure deployment |

---

## 2. Solution Architecture

### Flow diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                        MICROSOFT FABRIC                             │
│                                                                     │
│  ┌──────────┐    ┌──────────────┐    ┌─────────────────────────┐   │
│  │ Pipeline  │───▶│ Upload Excel │───▶│ Blob Storage / OneLake  │   │
│  │ (trigger) │    │ to container │    │  container: input-excels│   │
│  └──────────┘    └──────────────┘    └────────────┬────────────┘   │
│                                                    │                │
│                                                    │ Blob Event     │
│                                                    ▼                │
│                                      ┌─────────────────────────┐   │
│                                      │    AZURE FUNCTION        │   │
│                                      │  (Python + openpyxl)     │   │
│                                      │                          │   │
│                                      │  1. Download Excel       │   │
│                                      │  2. Apply rules          │   │
│                                      │  3. Mark cells           │   │
│                                      │  4. Upload result        │   │
│                                      └────────────┬────────────┘   │
│                                                    │                │
│                                                    ▼                │
│                                      ┌─────────────────────────┐   │
│                                      │ Blob Storage / OneLake   │   │
│                                      │ container: output-excels │   │
│                                      └────────────┬────────────┘   │
│                                                    │                │
│  ┌──────────────┐    ┌──────────────┐              │               │
│  │  Reporting   │◀───│  Lakehouse   │◀─────────────┘               │
│  │  (Power BI)  │    │  (analytics) │                              │
│  └──────────────┘    └──────────────┘                              │
└─────────────────────────────────────────────────────────────────────┘
```

### HTTP flow (for direct testing)

```
Client / Postman / curl
        │
        │  POST /api/validate-excel
        │  Body: Excel file (bytes)
        ▼
┌─────────────────────────┐
│    AZURE FUNCTION        │
│  HTTP Trigger            │
│                          │
│  1. Read Excel from body │
│  2. Apply rules          │
│  3. Mark cells           │
│  4. Return Excel         │
└─────────────────────────┘
        │
        │  Response: Modified Excel
        │  Header: X-Validation-Summary (JSON)
        ▼
    Client receives marked Excel
```

---

## 3. Project Structure

```
sdgAlten/
├── .devcontainer/
│   └── devcontainer.json              # DevContainer config
├── function_app/
│   ├── function_app.py                # Entry point — HTTP + Blob trigger registration
│   ├── host.json                      # Azure Functions host config
│   ├── local.settings.json            # Local settings (Azurite, runtime)
│   ├── validators/
│   │   ├── __init__.py
│   │   ├── rules.py                   # Validation rule definitions
│   │   └── engine.py                  # Engine: applies rules on the workbook
│   ├── excel/
│   │   ├── __init__.py
│   │   └── processor.py              # Load, mark and serialize Excel (openpyxl)
│   └── tests/
│       ├── __init__.py
│       ├── test_rules.py             # Unit tests for each rule
│       ├── test_processor.py         # Excel processor tests
│       ├── generate_sample.py        # Script to generate sample Excel
│       └── sample_data/
│           └── (test_input.xlsx)     # Generated by generate_sample.py
├── infra/
│   └── deploy.sh                     # Azure deployment script (CLI)
├── requirements.txt                   # Python dependencies
├── conversation.md                    # Original AI conversation
├── PLAN.md                           # This file
└── README.md                         # Project documentation
```

---

## 4. Implementation Phases

### Phase 1: DevContainer — Environment Setup

**Goal**: Have a complete development environment with all necessary tools when opening the DevContainer.

#### Step 1.1: Update `.devcontainer/devcontainer.json`

**Changes needed**:

- Add `customizations.vscode.extensions` section with:
  - `ms-python.python` — IntelliSense, debugging, virtualenvs
  - `ms-azuretools.vscode-azurefunctions` — create, test and deploy Azure Functions
  - `Azurite.azurite` — local Blob/Queue/Table Storage emulator (needed for blob trigger without Azure)
  - `ms-python.debugpy` — Python debugging
- Add `forwardPorts`:
  - `7071` — default Azure Functions local runtime port
  - `10000` — Azurite Blob Service
  - `10001` — Azurite Queue Service
  - `10002` — Azurite Table Service
- Keep existing features (azure-cli, azure-functions-core-tools)

**Expected result**: When opening the DevContainer, VS Code will have all extensions installed and ports mapped.

#### Step 1.2: Populate `requirements.txt`

Required dependencies:

```
# Azure Functions SDK (Python v2 programming model)
azure-functions>=1.21.0

# Excel manipulation with formatting (colors, comments, styles)
openpyxl>=3.1.0

# Azure Blob Storage interaction
azure-storage-blob>=12.19.0

# Azure authentication (DefaultAzureCredential)
azure-identity>=1.15.0

# Testing
pytest>=8.0.0
```

**Note**: pandas is NOT used for this PoC. openpyxl works directly with the workbook to preserve cell formatting. pandas reads tabular data but loses cell formats.

#### Phase 1 Verification

```bash
# Inside the DevContainer:
python --version        # Python 3.13.x
az --version            # Azure CLI 2.x
func --version          # Azure Functions Core Tools 4.x
pip list | grep openpyxl  # openpyxl installed
```

---

### Phase 2: Azure Functions Project Structure

**Goal**: Create the project file structure with the correct configuration for the Python v2 programming model.

#### Step 2.1: `function_app/host.json`

```json
{
  "version": "2.0",
  "logging": {
    "applicationInsights": {
      "samplingSettings": {
        "isEnabled": true,
        "excludedTypes": "Request"
      }
    }
  },
  "extensionBundle": {
    "id": "Microsoft.Azure.Functions.ExtensionBundle",
    "version": "[4.*, 5.0.0)"
  }
}
```

**Why extensionBundle v4**: Required for blob trigger with the Python v2 model. Includes Storage binding extensions without explicit installation.

#### Step 2.2: `function_app/local.settings.json`

```json
{
  "IsEncrypted": false,
  "Values": {
    "AzureWebJobsStorage": "UseDevelopmentStorage=true",
    "FUNCTIONS_WORKER_RUNTIME": "python",
    "INPUT_CONTAINER": "input-excels",
    "OUTPUT_CONTAINER": "output-excels"
  }
}
```

**`UseDevelopmentStorage=true`**: Points to Azurite (local emulator). In production, replace with the actual Storage Account connection string.

#### Step 2.3: Python Modules

Create empty `__init__.py` files for `validators/`, `excel/` and `tests/` so they are importable as Python packages.

#### Phase 2 Verification

```bash
cd function_app && func start
# Should start without errors and display registered endpoints
```

---

### Phase 3: Validation Logic

**Goal**: Implement a generic and extensible validation engine that applies rules on an openpyxl workbook.

#### Step 3.1: Rule definitions — `validators/rules.py`

**Sample Excel data schema**:

| Column | Type | Required | Constraints |
|--------|------|----------|-------------|
| `ID` | integer | Yes | Unique, > 0 |
| `Name` | text | Yes | 2-100 characters |
| `Email` | text | Yes | Contains `@` and `.` |
| `Age` | integer | Yes | 18-99 |
| `Hire_Date` | date | Yes | Valid format, not in the future |
| `Department` | text | Yes | Must be in list: [IT, HR, Sales, Marketing, Finance, Operations] |
| `Salary` | decimal | No | If present, 15000-500000 |

**Rule types to implement**:

1. **`required`** — Cell cannot be empty/null
   - Severity: ERROR
   - Parameters: none
   - Example: `ID` cannot be null

2. **`data_type`** — Value must be of the expected type
   - Severity: ERROR
   - Parameters: `expected_type` (int, float, str, date)
   - Example: `Age` must be numeric

3. **`range`** — Numeric value must be within a range
   - Severity: ERROR or WARNING depending on configuration
   - Parameters: `min_value`, `max_value` (optional, at least one)
   - Example: `Age` between 18 and 99

4. **`allowed_values`** — Value must be in a whitelist
   - Severity: ERROR
   - Parameters: `values` (list of allowed values, case-insensitive)
   - Example: `Department` ∈ [IT, HR, Sales, ...]

5. **`unique`** — No duplicates allowed in the column
   - Severity: ERROR
   - Parameters: none
   - Example: `ID` must be unique

6. **`text_length`** — Text length must be within a range
   - Severity: WARNING
   - Parameters: `min_length`, `max_length`
   - Example: `Name` between 2 and 100 characters

7. **`pattern`** — Value must match a pattern (simplified regex or custom check)
   - Severity: ERROR
   - Parameters: `pattern` (regex string)
   - Example: `Email` must contain `@` and at least one `.` after it

**Rule structure** (dict/dataclass):

```python
@dataclass
class ValidationRule:
    column: str              # Target column name
    rule_type: str           # "required", "data_type", "range", etc.
    params: dict             # Type-specific parameters
    severity: str            # "error" or "warning"
    message: str             # Descriptive message for the cell comment
```

**Rules configuration as a list** (in code, but designed so that in production it can come from a Fabric Lakehouse table):

```python
VALIDATION_RULES = [
    ValidationRule(column="ID", rule_type="required", params={}, severity="error",
                   message="ID field is required"),
    ValidationRule(column="ID", rule_type="data_type", params={"expected_type": "int"}, severity="error",
                   message="ID must be an integer"),
    ValidationRule(column="ID", rule_type="unique", params={}, severity="error",
                   message="ID must not be duplicated"),
    # ... etc. for each column
]
```

#### Step 3.2: Validation engine — `validators/engine.py`

**Responsibilities**:

1. Receive an openpyxl `Workbook` and a list of `ValidationRule`
2. Identify the header row (first row) and map column names to indices
3. Iterate through each data row (from row 2 onwards)
4. For each cell, execute all applicable rules for that column
5. For `unique` rules, perform a pre-scan pass to detect duplicates
6. Return a list of `ValidationResult`

**Result structure**:

```python
@dataclass
class ValidationResult:
    row: int                 # Row number (1-indexed, as in openpyxl)
    column: str              # Column name
    col_index: int           # Column index (1-indexed)
    severity: str            # "error" or "warning"
    message: str             # Descriptive message
    cell_value: any          # Current cell value (for context)
```

**Algorithm**:

```
1. Read headers from row 1 → dict[column_name → col_index]
2. Pre-scan for "unique" rules:
   - For each column with a unique rule: collect all values and detect duplicates
   - Store set of (row, col) duplicates
3. For each row from row=2 to max_row:
   3.1. For each rule in VALIDATION_RULES:
        - Look up col_index from header matching rule.column
        - Read cell.value
        - Execute the rule_type logic:
          - required: value is None or empty string
          - data_type: isinstance check or conversion attempt
          - range: numeric comparison (only if value is numeric)
          - allowed_values: value.lower() in [v.lower() for v in allowed]
          - unique: (row, col) in duplicates_set
          - text_length: len(str(value)) check
          - pattern: re.match(pattern, str(value))
        - If fails: create ValidationResult and append to list
4. Return list of ValidationResult
```

#### Step 3.3: Excel processor — `excel/processor.py`

**Responsibilities**:

1. **`load_workbook(data: bytes) -> Workbook`**: load an Excel from bytes in memory
2. **`mark_errors(wb: Workbook, results: list[ValidationResult]) -> Workbook`**: apply visual formatting
3. **`save_workbook(wb: Workbook) -> bytes`**: serialize the modified workbook to bytes

**Marking details**:

```python
# Colors
ERROR_FILL = PatternFill(start_color="FFCCCC", end_color="FFCCCC", fill_type="solid")   # Light red
WARNING_FILL = PatternFill(start_color="FFFFCC", end_color="FFFFCC", fill_type="solid")  # Light yellow

# For each ValidationResult:
cell = ws.cell(row=result.row, column=result.col_index)

# 1. Apply background color
if result.severity == "error":
    cell.fill = ERROR_FILL
else:
    cell.fill = WARNING_FILL

# 2. Add comment
#    If comment already exists (from another rule), concatenate
existing = cell.comment.text if cell.comment else ""
new_comment = f"[{result.severity.upper()}] {result.message}"
if existing:
    new_comment = f"{existing}\n{new_comment}"
cell.comment = Comment(new_comment, "Automatic Validator")
```

**Additional detail**: A summary sheet named "Validation_Summary" is added to the workbook with:
- Total errors
- Total warnings
- Breakdown by column
- Breakdown by rule type

#### Phase 3 Verification

```bash
cd function_app && python -c "
from validators.rules import VALIDATION_RULES
from validators.engine import validate_workbook
from excel.processor import load_workbook, mark_errors, save_workbook
print(f'Rules loaded: {len(VALIDATION_RULES)}')
"
```

---

### Phase 4: Azure Function — Triggers

**Goal**: Expose validation logic through two triggers: HTTP (testing) and Blob (production with Fabric).

#### Step 4.1: HTTP Trigger — `validate_excel_http`

**File**: `function_app/function_app.py`

```python
import azure.functions as func
import logging

app = func.FunctionApp()

@app.function_name(name="validate_excel_http")
@app.route(route="validate-excel", methods=["POST"], auth_level=func.AuthLevel.FUNCTION)
def validate_excel_http(req: func.HttpRequest) -> func.HttpResponse:
    """
    Receives an Excel file as the request body.
    Returns the validated and marked Excel.
    """
    # 1. Read body (Excel bytes)
    # 2. load_workbook(body)
    # 3. validate_workbook(wb, VALIDATION_RULES)
    # 4. mark_errors(wb, results)
    # 5. save_workbook(wb)
    # 6. Return as HttpResponse with Excel content-type
    #    + X-Validation-Summary header with JSON summary
```

**Request**:
- Method: `POST`
- URL: `http://localhost:7071/api/validate-excel`
- Body: Excel file as raw bytes (Content-Type: `application/octet-stream`)
- Or: multipart/form-data with `file` field

**Response**:
- Status: `200 OK`
- Body: Modified Excel (bytes)
- Content-Type: `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`
- Header `X-Validation-Summary`: JSON with summary:
  ```json
  {
    "total_errors": 8,
    "total_warnings": 3,
    "by_column": {"ID": 2, "Age": 3, ...},
    "by_rule": {"required": 2, "range": 3, ...}
  }
  ```
- Status `400` if no file is sent or the format is invalid

#### Step 4.2: Blob Trigger — `validate_excel_blob`

**File**: `function_app/function_app.py` (same file, same `app`)

```python
@app.function_name(name="validate_excel_blob")
@app.blob_trigger(arg_name="inputblob",
                  path="input-excels/{name}",
                  connection="AzureWebJobsStorage")
@app.blob_output(arg_name="outputblob",
                 path="output-excels/{name}",
                 connection="AzureWebJobsStorage")
def validate_excel_blob(inputblob: func.InputStream, outputblob: func.Out[bytes]):
    """
    Triggers when an Excel is uploaded to 'input-excels/'.
    Processes and uploads result to 'output-excels/' with the same name.
    """
    # 1. Read inputblob.read() → bytes
    # 2. load_workbook(data)
    # 3. validate_workbook(wb, VALIDATION_RULES)
    # 4. mark_errors(wb, results)
    # 5. save_workbook(wb) → bytes
    # 6. outputblob.set(result_bytes)
    # 7. Log validation summary
```

**Flow with Fabric**:
1. A Fabric pipeline runs a "Copy Data" or "Web" activity that uploads the Excel to `input-excels/` in the Storage Account
2. The Azure Function triggers automatically
3. The validated Excel appears in `output-excels/`
4. Fabric can poll or use Event Grid to detect the output file

#### Phase 4 Verification

```bash
# Terminal 1: Start Azurite
azurite --silent --location /tmp/azurite

# Terminal 2: Create containers and start the function
az storage container create -n input-excels --connection-string "UseDevelopmentStorage=true"
az storage container create -n output-excels --connection-string "UseDevelopmentStorage=true"
cd function_app && func start

# Terminal 3: Test HTTP trigger
curl -X POST http://localhost:7071/api/validate-excel \
  --data-binary @tests/sample_data/test_input.xlsx \
  -H "Content-Type: application/octet-stream" \
  -o output_validated.xlsx -v

# Test Blob trigger
az storage blob upload -f tests/sample_data/test_input.xlsx \
  -c input-excels -n test_input.xlsx \
  --connection-string "UseDevelopmentStorage=true"
# Wait ~5s and verify output:
az storage blob list -c output-excels --connection-string "UseDevelopmentStorage=true" -o table
```

---

### Phase 5: Tests and Sample Excel

**Goal**: Have representative test data and unit tests that validate the logic without needing to start the Function.

#### Step 5.1: Generator script — `tests/generate_sample.py`

Generates an Excel (`test_input.xlsx`) with the following rows:

**Valid rows (~20 rows)**: Correct data for all columns.

**Rows with intentional errors (~10 rows)**:

| Row | Intentional error | Failing rule |
|-----|-------------------|--------------|
| 22 | ID = None | required |
| 23 | ID = "abc" | data_type |
| 24 | ID duplicated (#1) | unique |
| 25 | Name = "" | required |
| 26 | Name = "A" (1 char) | text_length |
| 27 | Email = "noAtSign.com" | pattern |
| 28 | Age = 150 | range |
| 29 | Age = -5 | range |
| 30 | Hire_Date = "not-a-date" | data_type |
| 31 | Department = "Kitchen" | allowed_values |
| 32 | Salary = 999999 | range |

#### Step 5.2: Unit tests — `tests/test_rules.py`

Parametrized tests (pytest) for each rule type:

```python
class TestRequiredRule:
    def test_none_value_fails(self): ...
    def test_empty_string_fails(self): ...
    def test_valid_value_passes(self): ...

class TestDataTypeRule:
    def test_int_with_string_fails(self): ...
    def test_int_with_int_passes(self): ...
    def test_float_with_float_passes(self): ...
    def test_date_with_invalid_fails(self): ...

class TestRangeRule:
    def test_below_min_fails(self): ...
    def test_above_max_fails(self): ...
    def test_within_range_passes(self): ...
    def test_boundary_values_pass(self): ...

class TestAllowedValuesRule:
    def test_valid_value_passes(self): ...
    def test_invalid_value_fails(self): ...
    def test_case_insensitive(self): ...

class TestUniqueRule:
    def test_duplicate_detected(self): ...
    def test_unique_values_pass(self): ...

class TestTextLengthRule:
    def test_too_short_fails(self): ...
    def test_too_long_fails(self): ...
    def test_exact_boundary_passes(self): ...

class TestPatternRule:
    def test_email_with_at_passes(self): ...
    def test_email_without_at_fails(self): ...
```

#### Step 5.3: Processor tests — `tests/test_processor.py`

```python
class TestExcelProcessor:
    def test_load_workbook_from_bytes(self): ...
    def test_save_workbook_to_bytes(self): ...
    def test_mark_error_applies_red_fill(self): ...
    def test_mark_warning_applies_yellow_fill(self): ...
    def test_mark_error_adds_comment(self): ...
    def test_multiple_errors_same_cell_concatenate_comments(self): ...
    def test_summary_sheet_created(self): ...

class TestEndToEnd:
    def test_full_pipeline_with_sample_excel(self):
        """Load sample Excel, validate, mark and verify results."""
        ...
```

#### Phase 5 Verification

```bash
cd function_app && pytest tests/ -v --tb=short
# All tests should pass
```

---

### Phase 6: Azure Deployment

**Goal**: Scripts to create Azure infrastructure and deploy the Function.

#### Step 6.1: Infrastructure script — `infra/deploy.sh`

```bash
#!/bin/bash
# Variables (configurable)
RESOURCE_GROUP="rg-excel-validator-poc"
LOCATION="westeurope"
STORAGE_ACCOUNT="stexcelvalidatorpoc"    # must be globally unique
FUNCTION_APP="func-excel-validator-poc"
PLAN_NAME="plan-excel-validator-poc"

# 1. Create Resource Group
az group create --name $RESOURCE_GROUP --location $LOCATION

# 2. Create Storage Account
az storage account create --name $STORAGE_ACCOUNT --location $LOCATION \
  --resource-group $RESOURCE_GROUP --sku Standard_LRS

# 3. Create blob containers
CONN_STR=$(az storage account show-connection-string -n $STORAGE_ACCOUNT -g $RESOURCE_GROUP --query connectionString -o tsv)
az storage container create -n input-excels --connection-string "$CONN_STR"
az storage container create -n output-excels --connection-string "$CONN_STR"

# 4. Create Function App (Premium plan for minimal cold start)
az functionapp plan create --name $PLAN_NAME --resource-group $RESOURCE_GROUP \
  --location $LOCATION --sku EP1 --is-linux true

az functionapp create --name $FUNCTION_APP --storage-account $STORAGE_ACCOUNT \
  --resource-group $RESOURCE_GROUP --plan $PLAN_NAME \
  --runtime python --runtime-version 3.13 \
  --functions-version 4 --os-type Linux

# 5. Configure app settings
az functionapp config appsettings set --name $FUNCTION_APP \
  --resource-group $RESOURCE_GROUP \
  --settings INPUT_CONTAINER=input-excels OUTPUT_CONTAINER=output-excels

# 6. Deploy
cd function_app && func azure functionapp publish $FUNCTION_APP
```

#### Step 6.2: Fabric integration diagram

```
┌─────────────────────────────────┐
│        FABRIC PIPELINE          │
│                                 │
│  1. Data source → Excel         │
│  2. Copy Activity → upload to   │
│     Blob: input-excels/{name}   │
│  3. Wait / Until Activity →     │
│     poll output-excels/{name}   │
│  4. Copy Activity → download    │
│     validated Excel             │
│  5. Lakehouse → store results   │
│  6. Power BI → reporting        │
└─────────────────────────────────┘
         │                ▲
         │ upload         │ result
         ▼                │
┌─────────────────────────────────┐
│      AZURE STORAGE ACCOUNT      │
│  input-excels/ ──▶ output-excels│
│         │                       │
│    Blob Trigger                 │
│         ▼                       │
│  ┌──────────────────────┐       │
│  │   AZURE FUNCTION     │       │
│  │   Python + openpyxl  │       │
│  └──────────────────────┘       │
└─────────────────────────────────┘
```

**Fabric integration — Web Activity option**:

Alternative to blob trigger: the Fabric pipeline can call the Function's HTTP endpoint directly:

1. Pipeline uses "Web Activity" with POST method
2. URL: `https://func-excel-validator-poc.azurewebsites.net/api/validate-excel?code=<function_key>`
3. Body: Excel as binary
4. Response: Validated Excel

This option is more direct but requires handling the body size limit (configurable up to 100MB on Functions Premium).

#### Phase 6 Verification

```bash
# Verify deployment
func azure functionapp list-functions func-excel-validator-poc

# Test HTTP endpoint on Azure
curl -X POST https://func-excel-validator-poc.azurewebsites.net/api/validate-excel?code=<key> \
  --data-binary @test_input.xlsx \
  -H "Content-Type: application/octet-stream" \
  -o output_azure.xlsx -v

# Test Blob trigger on Azure
az storage blob upload -f test_input.xlsx \
  -c input-excels -n test_azure.xlsx \
  --account-name stexcelvalidatorpoc
# Verify output
az storage blob list -c output-excels --account-name stexcelvalidatorpoc -o table
```

---

## 5. Files to Create/Modify — Summary

| # | File | Action | Phase |
|---|------|--------|-------|
| 1 | `.devcontainer/devcontainer.json` | **Modify** — extensions, ports | 1 |
| 2 | `requirements.txt` | **Modify** — Python dependencies | 1 |
| 3 | `function_app/host.json` | **Create** | 2 |
| 4 | `function_app/local.settings.json` | **Create** | 2 |
| 5 | `function_app/function_app.py` | **Create** — HTTP + Blob triggers | 2, 4 |
| 6 | `function_app/validators/__init__.py` | **Create** | 3 |
| 7 | `function_app/validators/rules.py` | **Create** — validation rules | 3 |
| 8 | `function_app/validators/engine.py` | **Create** — validation engine | 3 |
| 9 | `function_app/excel/__init__.py` | **Create** | 3 |
| 10 | `function_app/excel/processor.py` | **Create** — openpyxl processor | 3 |
| 11 | `function_app/tests/__init__.py` | **Create** | 5 |
| 12 | `function_app/tests/generate_sample.py` | **Create** — generate sample Excel | 5 |
| 13 | `function_app/tests/test_rules.py` | **Create** — rule tests | 5 |
| 14 | `function_app/tests/test_processor.py` | **Create** — processor tests | 5 |
| 15 | `infra/deploy.sh` | **Create** — deployment script | 6 |
| 16 | `README.md` | **Create** — full documentation | 6 |

---

## 6. Out of Scope (explicitly excluded)

- No Fabric Pipeline configuration (only documentation on how to integrate)
- No partner-specific quality rules (generic examples used)
- No advanced authentication (Managed Identity, API keys — prepared but simple)
- No CI/CD pipeline (GitHub Actions, Azure DevOps — manual scripts only)
- No production monitoring/alerts (Application Insights enabled by default)
- No multi-sheet Excel handling (only active sheet is processed)
- No password-protected Excels

---

## 7. Execution Order

```
Phase 1 ──▶ Phase 2 ──▶ Phase 3 ──▶ Phase 4 ──▶ Phase 5 ──▶ Phase 6
  │            │            │            │            │            │
  │  DevCont   │  Project   │ Validation │  Triggers  │   Tests    │  Deploy
  │  ainer     │  structure │   logic    │  HTTP+Blob │  + sample  │  Azure
  ▼            ▼            ▼            ▼            ▼            ▼
Verify     func start   import OK    curl test    pytest     curl Azure
env        no error                  responds     all pass   responds
```

> **Note**: Phases 3, 4 and 5 can be implemented incrementally: first a simple rule + HTTP trigger + one test, then gradually add complexity.
