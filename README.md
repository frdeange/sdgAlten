# Excel Validation PoC — Fabric User Data Function

Excel validation running natively within **Microsoft Fabric** as a **User Data Function (UDF)**, with fallback to Azure Function App.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  Option A: Fabric User Data Function (recommended)          │
│                                                             │
│  Client/Pipeline ──POST──▶ Fabric UDF (excelValidation)    │
│                                ├── Validate Excel           │
│                                └── Return marked .xlsx      │
│                                                             │
│  OneLake variant:                                           │
│  Pipeline ──POST──▶ Fabric UDF (excelValidationOneLake)    │
│                        ├── Read from OneLake                │
│                        ├── Validate                         │
│                        └── Write result to OneLake          │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│  Option B: Azure Function App (legacy)                      │
│                                                             │
│  Fabric Pipeline ──▶ Blob Storage ──▶ Azure Function ──▶ …│
│  Client ──POST──▶ HTTP Trigger ──▶ Validated Excel          │
└─────────────────────────────────────────────────────────────┘
```

## Quick Start — Fabric UDF

1. **Open in DevContainer** — VS Code will build the environment automatically
2. **Generate sample data**:
   ```bash
   cd user_data_function && python -m tests.generate_sample
   ```
3. **Run tests** (logic tests run locally without Fabric):
   ```bash
   cd user_data_function && pytest tests/ -v
   ```
4. **Deploy to Fabric** — Copy the contents of `user_data_function/` into your
   Fabric User Data Function `excelValidation` via the Fabric portal or API.

## Quick Start — Azure Function App (legacy)

1. **Generate sample data**:
   ```bash
   cd function_app && python -m tests.generate_sample
   ```
2. **Run tests**:
   ```bash
   cd function_app && pytest tests/ -v
   ```
3. **Start locally** (requires Azurite):
   ```bash
   azurite --silent --location /tmp/azurite
   cd function_app && func start
   ```
4. **Test HTTP trigger**:
   ```bash
   curl -X POST http://localhost:7071/api/validate-excel \
     --data-binary @tests/sample_data/test_input.xlsx \
     -H "Content-Type: application/octet-stream" \
     -o output_validated.xlsx -v
   ```

## Project Structure

```
user_data_function/              # ← Fabric User Data Function (recommended)
├── main.py                      # Entry point — Fabric UDF with HTTP routes
├── requirements.txt             # Dependencies (no azure-functions SDK needed)
├── validators/
│   ├── rules.py                 # Validation rule definitions
│   └── engine.py                # Engine: applies rules on workbook
├── excel/
│   └── processor.py             # Load, mark and serialize Excel
├── onelake/
│   └── __init__.py              # OneLake client (Fabric-native auth)
└── tests/
    ├── generate_sample.py       # Generate sample Excel with errors
    ├── test_rules.py            # Unit tests for rules + engine
    ├── test_processor.py        # Processor + end-to-end tests
    └── sample_data/             # Generated test files

function_app/                    # ← Azure Function App (legacy)
├── function_app.py              # Entry point — HTTP + Blob triggers
├── host.json                    # Azure Functions host config
├── local.settings.json          # Local settings (Azurite)
├── validators/ excel/ onelake/  # Same business logic
└── tests/                       # Same tests

infra/
└── deploy.sh                    # Azure CLI deployment script (Function App)
```

## Validation Rules

| Column | Rules | Severity |
|--------|-------|----------|
| ID | required, integer, > 0, unique | error |
| Name | required, 2-100 chars | error / warning |
| Email | required, email pattern | error |
| Age | required, integer, 18-99 | error |
| Hire_Date | required, date type | error |
| Department | required, whitelist | error |
| Salary | numeric, 15k-500k (optional) | error |

## Error Marking

- **Red background** (`#FFCCCC`) — errors
- **Yellow background** (`#FFFFCC`) — warnings
- **Cell comments** — describe which rule(s) failed
- **Validation_Summary sheet** — aggregated error/warning counts

## HTTP Response

- `200 OK` — validated Excel in body
- Header `X-Validation-Summary` — JSON with counts
- `400 Bad Request` — invalid or missing file

## Deploy to Azure

```bash
chmod +x infra/deploy.sh
./infra/deploy.sh
```

Override defaults with environment variables:
```bash
RESOURCE_GROUP=my-rg STORAGE_ACCOUNT=mystaccount ./infra/deploy.sh
```

## Fabric Integration

Two options for Fabric to invoke the function:

1. **Blob Trigger**: Pipeline uploads Excel to `input-excels/`, function auto-processes, result appears in `output-excels/`
2. **HTTP (Web Activity)**: Pipeline sends POST with Excel body, receives validated Excel in response

See [PLAN.md](PLAN.md) for detailed architecture diagrams.
