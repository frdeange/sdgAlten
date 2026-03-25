#!/bin/bash
set -euo pipefail

# ══════════════════════════════════════════════════════════════════════
# deploy.sh — Deploy ONLY the Function App code (no infrastructure)
#
# Use this when the Azure resources already exist and you just want to
# publish a new version of the code.
#
# Usage:
#   ./infra/deploy.sh                                    # defaults
#   FUNCTION_APP=my-func ./infra/deploy.sh               # override
#
# For full infrastructure + code deployment, use deploy-infra.sh instead.
# ══════════════════════════════════════════════════════════════════════

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# ── Configuration (override with environment variables) ─────────────
RESOURCE_GROUP="${RESOURCE_GROUP:-RG-SDGAlten}"
FUNCTION_APP="${FUNCTION_APP:-sdgalten-excelFunction}"

echo "=== Excel Validator PoC — Code Deployment ==="
echo "Resource Group : $RESOURCE_GROUP"
echo "Function App   : $FUNCTION_APP"
echo ""

# 1. Verify the Function App exists
echo ">> Verifying Function App exists..."
if ! az functionapp show --name "$FUNCTION_APP" --resource-group "$RESOURCE_GROUP" -o none 2>/dev/null; then
  echo "ERROR: Function App '$FUNCTION_APP' not found in '$RESOURCE_GROUP'."
  echo "Run ./infra/deploy-infra.sh first to create the infrastructure."
  exit 1
fi

# 2. Deploy function code
echo ">> Publishing function code..."
cd "$SCRIPT_DIR/../function_app"
func azure functionapp publish "$FUNCTION_APP"

FUNC_URL="https://${FUNCTION_APP}.azurewebsites.net"

echo ""
echo "=== Deployment complete ==="
echo "HTTP endpoint: ${FUNC_URL}/api/validate-excel"
echo ""
echo "To test:"
echo "  FUNC_KEY=\$(az functionapp function keys list \\"
echo "    --name $FUNCTION_APP --resource-group $RESOURCE_GROUP \\"
echo "    --function-name validate_excel_http --query default -o tsv)"
echo ""
echo "  curl -X POST '${FUNC_URL}/api/validate-excel?code='\$FUNC_KEY \\"
echo "    --data-binary @test_input.xlsx \\"
echo "    -H 'Content-Type: application/octet-stream' \\"
echo "    -o output_validated.xlsx -v"
