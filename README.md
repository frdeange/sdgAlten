# Excel Validation PoC — Azure Function + Fabric

Hybrid architecture proof-of-concept: **Microsoft Fabric** orchestrates, **Azure Functions** executes low-latency Excel validation.

## Architecture

```
Fabric Pipeline ──▶ Blob Storage (input-excels/) ──▶ Azure Function ──▶ Blob Storage (output-excels/)
                                                          │
                    Client (curl/Postman) ──POST──▶ HTTP Trigger ──▶ Validated Excel response
```

## Quick Start (DevContainer)

1. **Open in DevContainer** — VS Code will build the environment automatically
2. **Generate sample data**:
   ```bash
   cd function_app && python -m tests.generate_sample
   ```
3. **Run tests**:
   ```bash
   cd function_app && pytest tests/ -v
   ```
4. **Start locally** (requires Azurite running):
   ```bash
   # Terminal 1: Start Azurite
   azurite --silent --location /tmp/azurite

   # Terminal 2: Create containers and start function
   az storage container create -n input-excels --connection-string "UseDevelopmentStorage=true"
   az storage container create -n output-excels --connection-string "UseDevelopmentStorage=true"
   cd function_app && func start
   ```
5. **Test HTTP trigger**:
   ```bash
   curl -X POST http://localhost:7071/api/validate-excel \
     --data-binary @tests/sample_data/test_input.xlsx \
     -H "Content-Type: application/octet-stream" \
     -o output_validated.xlsx -v
   ```

## Project Structure

```
function_app/
├── function_app.py            # Entry point — HTTP + Blob triggers
├── host.json                  # Azure Functions host config
├── local.settings.json        # Local settings (Azurite)
├── validators/
│   ├── rules.py               # Validation rule definitions
│   └── engine.py              # Engine: applies rules on workbook
├── excel/
│   └── processor.py           # Load, mark and serialize Excel
└── tests/
    ├── generate_sample.py     # Generate sample Excel with errors
    ├── test_rules.py          # Unit tests for rules + engine
    ├── test_processor.py      # Processor + end-to-end tests
    └── sample_data/           # Generated test files
infra/
└── deploy.sh                  # Azure CLI deployment script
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
