#!/bin/bash
set -euo pipefail

# ══════════════════════════════════════════════════════════════════════
# deploy-infra.sh — Deploy Azure infrastructure (Bicep) + Function code
#
# Creates all resources from scratch OR uses existing ones, then
# publishes the Function App code.
#
# Usage:
#   ./infra/deploy-infra.sh                          # new infra + deploy
#   ./infra/deploy-infra.sh --existing               # use existing resources
#   RESOURCE_GROUP=my-rg ./infra/deploy-infra.sh     # override RG name
# ══════════════════════════════════════════════════════════════════════

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$SCRIPT_DIR/.."

# ── Defaults ──────────────────────────────────────────────────────────
RESOURCE_GROUP="${RESOURCE_GROUP:-RG-SDGAlten}"
LOCATION="${LOCATION:-spaincentral}"
USE_EXISTING=false

# Parse flags
for arg in "$@"; do
  case $arg in
    --existing) USE_EXISTING=true ;;
    *) echo "Unknown argument: $arg"; exit 1 ;;
  esac
done

echo "=== Excel Validator PoC — Infrastructure + Deploy ==="
echo "Resource Group     : $RESOURCE_GROUP"
echo "Location           : $LOCATION"
echo "Use existing infra : $USE_EXISTING"
echo ""

# ── 1. Ensure resource group exists ──────────────────────────────────
echo ">> Ensuring resource group '$RESOURCE_GROUP' exists..."
az group create --name "$RESOURCE_GROUP" --location "$LOCATION" -o none

# ── 2. Deploy Bicep template ─────────────────────────────────────────
echo ">> Deploying Bicep template..."
DEPLOY_OUTPUT=$(az deployment group create \
  --resource-group "$RESOURCE_GROUP" \
  --template-file "$SCRIPT_DIR/main.bicep" \
  --parameters "$SCRIPT_DIR/main.bicepparam" \
  --parameters useExistingResources="$USE_EXISTING" \
  --query 'properties.outputs' \
  -o json)

FUNCTION_APP=$(echo "$DEPLOY_OUTPUT" | python3 -c "import sys,json; print(json.load(sys.stdin)['functionAppName']['value'])")
FUNC_URL=$(echo "$DEPLOY_OUTPUT" | python3 -c "import sys,json; print(json.load(sys.stdin)['functionAppUrl']['value'])")

echo "   Function App: $FUNCTION_APP"
echo "   URL:          $FUNC_URL"
echo ""

# ── 3. Deploy function code ──────────────────────────────────────────
echo ">> Publishing function code..."
cd "$PROJECT_DIR/function_app"
func azure functionapp publish "$FUNCTION_APP"

echo ""
echo "=== Deployment complete ==="
echo "HTTP endpoint: ${FUNC_URL}/api/validate-excel"
echo ""
echo "To test:"
echo "  # Get the function key first:"
echo "  FUNC_KEY=\$(az functionapp function keys list \\"
echo "    --name $FUNCTION_APP --resource-group $RESOURCE_GROUP \\"
echo "    --function-name validate_excel_http --query default -o tsv)"
echo ""
echo "  curl -X POST '${FUNC_URL}/api/validate-excel?code='\$FUNC_KEY \\"
echo "    --data-binary @test_input.xlsx \\"
echo "    -H 'Content-Type: application/octet-stream' \\"
echo "    -o output_validated.xlsx -v"
