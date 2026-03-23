// ──────────────────────────────────────────────────────────────────────
// Excel Validator PoC — Azure Infrastructure (Bicep)
//
// Deploys: Storage Account, Log Analytics, Application Insights,
//          User Assigned Managed Identity, App Service Plan, Function App,
//          Blob containers (input-excels, output-excels).
//
// Usage:
//   az deployment group create \
//     --resource-group <RG> \
//     --template-file main.bicep \
//     --parameters main.bicepparam
// ──────────────────────────────────────────────────────────────────────

// ── Parameters ───────────────────────────────────────────────────────

@description('Base name prefix for all resources (e.g. "sdgalten")')
param baseName string = 'sdgalten'

@description('Azure region for all resources')
param location string = resourceGroup().location

@description('Unique suffix to avoid name collisions. Defaults to a hash of the resource group ID.')
param suffix string = uniqueString(resourceGroup().id)

@description('SKU for the App Service Plan')
@allowed(['EP1', 'EP2', 'EP3', 'Y1'])
param planSku string = 'EP1'

@description('Python version for the Function App')
param pythonVersion string = '3.13'

@description('Set to true to use existing resources instead of creating new ones')
param useExistingResources bool = false

@description('Name of existing Storage Account (only used when useExistingResources=true)')
param existingStorageAccountName string = ''

@description('Name of existing Function App (only used when useExistingResources=true)')
param existingFunctionAppName string = ''

// ── Variables ────────────────────────────────────────────────────────

// Storage account names: max 24 chars, lowercase alphanumeric only
var storageAccountName = useExistingResources && !empty(existingStorageAccountName)
  ? existingStorageAccountName
  : toLower(take('${baseName}stg${suffix}', 24))

var logAnalyticsName = '${baseName}-log-${suffix}'
var appInsightsName = '${baseName}-ai-${suffix}'
var managedIdentityName = '${baseName}-func-uami-${suffix}'
var planName = '${baseName}-plan-${suffix}'
var functionAppName = useExistingResources && !empty(existingFunctionAppName)
  ? existingFunctionAppName
  : '${baseName}-func-${suffix}'

var inputContainer = 'input-excels'
var outputContainer = 'output-excels'

// ── Storage Account ──────────────────────────────────────────────────

resource storageAccount 'Microsoft.Storage/storageAccounts@2023-05-01' = if (!useExistingResources) {
  name: storageAccountName
  location: location
  sku: { name: 'Standard_LRS' }
  kind: 'StorageV2'
  properties: {
    minimumTlsVersion: 'TLS1_2'
    supportsHttpsTrafficOnly: true
    allowBlobPublicAccess: false
  }
}

resource existingStorage 'Microsoft.Storage/storageAccounts@2023-05-01' existing = if (useExistingResources) {
  name: storageAccountName
}

var storageRef = useExistingResources ? existingStorage : storageAccount

resource blobService 'Microsoft.Storage/storageAccounts/blobServices@2023-05-01' = if (!useExistingResources) {
  parent: storageAccount
  name: 'default'
}

resource inputBlobContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = if (!useExistingResources) {
  parent: blobService
  name: inputContainer
  properties: { publicAccess: 'None' }
}

resource outputBlobContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = if (!useExistingResources) {
  parent: blobService
  name: outputContainer
  properties: { publicAccess: 'None' }
}

// ── Log Analytics Workspace ──────────────────────────────────────────

resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2023-09-01' = if (!useExistingResources) {
  name: logAnalyticsName
  location: location
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
  }
}

// ── Application Insights ─────────────────────────────────────────────

resource appInsights 'Microsoft.Insights/components@2020-02-02' = if (!useExistingResources) {
  name: appInsightsName
  location: location
  kind: 'web'
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: logAnalytics.id
  }
}

// ── User Assigned Managed Identity ───────────────────────────────────

resource managedIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = if (!useExistingResources) {
  name: managedIdentityName
  location: location
}

// ── App Service Plan ─────────────────────────────────────────────────

resource appServicePlan 'Microsoft.Web/serverfarms@2023-12-01' = if (!useExistingResources) {
  name: planName
  location: location
  kind: 'linux'
  sku: { name: planSku }
  properties: {
    reserved: true // Required for Linux
  }
}

// ── Function App ─────────────────────────────────────────────────────

var storageConnectionString = 'DefaultEndpointsProtocol=https;AccountName=${storageRef.name};AccountKey=${storageRef.listKeys().keys[0].value};EndpointSuffix=core.windows.net'

resource functionApp 'Microsoft.Web/sites@2023-12-01' = if (!useExistingResources) {
  name: functionAppName
  location: location
  kind: 'functionapp,linux'
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${managedIdentity.id}': {}
    }
  }
  properties: {
    serverFarmId: appServicePlan.id
    httpsOnly: true
    siteConfig: {
      pythonVersion: pythonVersion
      linuxFxVersion: 'Python|${pythonVersion}'
      appSettings: [
        { name: 'AzureWebJobsStorage'; value: storageConnectionString }
        { name: 'FUNCTIONS_WORKER_RUNTIME'; value: 'python' }
        { name: 'FUNCTIONS_EXTENSION_VERSION'; value: '~4' }
        { name: 'APPINSIGHTS_INSTRUMENTATIONKEY'; value: appInsights.properties.InstrumentationKey }
        { name: 'APPLICATIONINSIGHTS_CONNECTION_STRING'; value: appInsights.properties.ConnectionString }
        { name: 'INPUT_CONTAINER'; value: inputContainer }
        { name: 'OUTPUT_CONTAINER'; value: outputContainer }
      ]
    }
  }
}

// ── Outputs ──────────────────────────────────────────────────────────

output storageAccountName string = storageRef.name
output functionAppName string = useExistingResources
  ? existingFunctionAppName
  : functionApp.name
output functionAppUrl string = useExistingResources
  ? 'https://${existingFunctionAppName}.azurewebsites.net'
  : 'https://${functionApp.properties.defaultHostName}'
output resourceGroupName string = resourceGroup().name
