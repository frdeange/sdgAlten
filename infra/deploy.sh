#!/bin/bash
set -euo pipefail

# ── Configuration (override with environment variables) ─────────────
RESOURCE_GROUP="${RESOURCE_GROUP:-rg-excel-validator-poc}"
LOCATION="${LOCATION:-westeurope}"
STORAGE_ACCOUNT="${STORAGE_ACCOUNT:-stexcelvalidatorpoc}"
FUNCTION_APP="${FUNCTION_APP:-func-excel-validator-poc}"
PLAN_NAME="${PLAN_NAME:-plan-excel-validator-poc}"

echo "=== Deploying Excel Validator PoC ==="
echo "Resource Group : $RESOURCE_GROUP"
echo "Location       : $LOCATION"
echo "Storage Account: $STORAGE_ACCOUNT"
echo "Function App   : $FUNCTION_APP"
echo ""

# 1. Resource Group
echo ">> Creating Resource Group..."
az group create --name "$RESOURCE_GROUP" --location "$LOCATION" -o none

# 2. Storage Account
echo ">> Creating Storage Account..."
az storage account create \
  --name "$STORAGE_ACCOUNT" \
  --location "$LOCATION" \
  --resource-group "$RESOURCE_GROUP" \
  --sku Standard_LRS \
  --min-tls-version TLS1_2 \
  -o none

# 3. Blob containers
echo ">> Creating blob containers..."
CONN_STR=$(az storage account show-connection-string \
  -n "$STORAGE_ACCOUNT" -g "$RESOURCE_GROUP" \
  --query connectionString -o tsv)

az storage container create -n input-excels  --connection-string "$CONN_STR" -o none
az storage container create -n output-excels --connection-string "$CONN_STR" -o none

# 4. App Service Plan (Premium for low cold start)
echo ">> Creating App Service Plan (EP1)..."
az functionapp plan create \
  --name "$PLAN_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --location "$LOCATION" \
  --sku EP1 \
  --is-linux true \
  -o none

# 5. Function App
echo ">> Creating Function App..."
az functionapp create \
  --name "$FUNCTION_APP" \
  --storage-account "$STORAGE_ACCOUNT" \
  --resource-group "$RESOURCE_GROUP" \
  --plan "$PLAN_NAME" \
  --runtime python \
  --runtime-version 3.13 \
  --functions-version 4 \
  --os-type Linux \
  -o none

# 6. App settings
echo ">> Configuring app settings..."
az functionapp config appsettings set \
  --name "$FUNCTION_APP" \
  --resource-group "$RESOURCE_GROUP" \
  --settings INPUT_CONTAINER=input-excels OUTPUT_CONTAINER=output-excels \
  -o none

# 7. Deploy
echo ">> Deploying function code..."
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR/../function_app"
func azure functionapp publish "$FUNCTION_APP"

echo ""
echo "=== Deployment complete ==="
echo "HTTP endpoint: https://${FUNCTION_APP}.azurewebsites.net/api/validate-excel"
echo ""
echo "To test:"
echo "  curl -X POST https://${FUNCTION_APP}.azurewebsites.net/api/validate-excel?code=<FUNCTION_KEY> \\"
echo "    --data-binary @test_input.xlsx \\"
echo "    -H 'Content-Type: application/octet-stream' \\"
echo "    -o output_validated.xlsx -v"
