using 'main.bicep'

// ── Default values for SDG Alten PoC ──────────────────────────────
// Adjust these to your environment.

param baseName = 'sdgalten'
param location = 'spaincentral'

// Leave empty to auto-generate a unique suffix from the resource group ID.
// Set a fixed value (e.g. 'poc01') for predictable resource names.
param suffix = ''

param planSku = 'EP1'
param pythonVersion = '3.13'

// ── Existing resources mode ───────────────────────────────────────
// Set to true if you already created the resources manually and only
// want Bicep to manage the deployment.
param useExistingResources = false
param existingStorageAccountName = 'sdgaltenstg'
param existingFunctionAppName = 'sdgalten-afunction'
