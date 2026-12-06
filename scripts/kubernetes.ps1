#requires -Version 7.0
[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [ValidateSet("Up", "Build", "Publish", "Start", "Stop", "Restart", "Status", "Registry", "Database")]
    [string]$Action = "Status",
    [string]$KubeContext
)

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
$manifestRoot = Join-Path $projectRoot "infrastructure/k8s"
$env:PATH = "$(Join-Path $projectRoot '.tools');$env:PATH"
$environmentFile = Join-Path $projectRoot ".env"
$script:settings = @{}
$script:context = $KubeContext
$script:images = @{}
$script:serviceChecksums = @{}
$script:mlflowSecretChecksum = ""
$script:grafanaSecretChecksum = ""
$script:rabbitMqSecretChecksum = ""
$script:imageMode = ""

$script:configKeys = @{
    identity = @(
        "PLATFORM_IDENTITY_HOST", "PLATFORM_IDENTITY_PORT", "PLATFORM_IDENTITY_DEBUG",
        "PLATFORM_IDENTITY_CORS_ORIGINS"
    )
    billing = @(
        "PLATFORM_BILLING_HOST", "PLATFORM_BILLING_PORT",
        "PLATFORM_BILLING_DEBUG", "PLATFORM_BILLING_CORS_ORIGINS"
    )
    catalog = @(
        "PLATFORM_CATALOG_HOST", "PLATFORM_CATALOG_PORT",
        "PLATFORM_CATALOG_DEBUG", "PLATFORM_CATALOG_CORS_ORIGINS",
        "PLATFORM_CATALOG_PUBLISH_DATABASE_PORT",
        "PLATFORM_CATALOG_MLFLOW_TRACKING_URI", "PLATFORM_CATALOG_MLFLOW_PUBLISH_TRACKING_URI",
        "PLATFORM_CATALOG_MLFLOW_RUNTIME_SECRET_NAME", "PLATFORM_MLFLOW_IMAGE",
        "PLATFORM_CATALOG_VLLM_IMAGE",
        "PLATFORM_CATALOG_KUBERNETES_RUNTIME_NAMESPACE",
        "PLATFORM_CATALOG_KUBERNETES_GPU_RESOURCE_NAME",
        "PLATFORM_CATALOG_KUBERNETES_GPU_RUNTIME_CLASS",
        "PLATFORM_CATALOG_KUBERNETES_GPU_DRIVER_LIBRARY_PATH"
    )
    inference = @(
        "PLATFORM_INFERENCE_HOST", "PLATFORM_INFERENCE_PORT", "PLATFORM_INFERENCE_DEBUG",
        "PLATFORM_INFERENCE_CORS_ORIGINS"
    )
    'serving' = @(
        "PLATFORM_SERVING_HOST", "PLATFORM_SERVING_PORT",
        "PLATFORM_SERVING_DEBUG"
    )
}
$script:secretKeys = @{
    identity = @("PLATFORM_IDENTITY_DATABASE_URL", "PLATFORM_IDENTITY_INTERNAL_SECRET", "PLATFORM_IDENTITY_BILLING_INTERNAL_SECRET", "PLATFORM_IDENTITY_API_KEY_HASH_SECRET", "PLATFORM_IDENTITY_JWT_SECRET", "PLATFORM_RABBITMQ_URL")
    billing = @("PLATFORM_BILLING_DATABASE_URL", "PLATFORM_BILLING_INTERNAL_SECRET", "PLATFORM_RABBITMQ_URL")
    catalog = @(
        "PLATFORM_CATALOG_DATABASE_URL", "PLATFORM_CATALOG_INTERNAL_SECRET",
        "PLATFORM_MLFLOW_ADMIN_USERNAME", "PLATFORM_MLFLOW_ADMIN_PASSWORD",
        "PLATFORM_MLFLOW_RUNTIME_USERNAME", "PLATFORM_MLFLOW_RUNTIME_PASSWORD"
    )
    inference = @("PLATFORM_INFERENCE_INTERNAL_AUTH_SECRET", "PLATFORM_RABBITMQ_URL")
    'serving' = @(
        "PLATFORM_IDENTITY_INTERNAL_SECRET", "PLATFORM_CATALOG_INTERNAL_SECRET",
        "PLATFORM_BILLING_INTERNAL_SECRET", "PLATFORM_INFERENCE_INTERNAL_AUTH_SECRET"
    )
}

function Read-Environment {
    if (-not (Test-Path -LiteralPath $environmentFile)) {
        throw "Missing root .env file. Copy .env.example and define the service settings first."
    }
    foreach ($line in Get-Content -LiteralPath $environmentFile) {
        if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$') {
            $value = $Matches[2].Trim()
            if ($value.Length -ge 2 -and $value[0] -eq $value[-1] -and $value[0] -in @("'", '"')) {
                $value = $value.Substring(1, $value.Length - 2)
            }
            $script:settings[$Matches[1]] = $value
        }
    }
    foreach ($name in @("identity", "billing", "catalog", "inference", "serving")) {
        $script:serviceChecksums[$name] = @{
            config = Get-SettingsChecksum $script:configKeys[$name]
            secret = ""
        }
    }
}

function Get-RequiredSetting([string]$Name) {
    $value = [string]$script:settings[$Name]
    if ([string]::IsNullOrWhiteSpace($value)) { throw "Root .env is missing required setting '$Name'." }
    return $value
}

function Get-RabbitMqConnection {
    $connection = [uri](Get-RequiredSetting "PLATFORM_RABBITMQ_URL")
    if (-not $connection.IsAbsoluteUri -or $connection.Scheme -cne "amqp" -or $connection.Host -cne "rabbitmq" -or $connection.Port -ne 5672) {
        throw "PLATFORM_RABBITMQ_URL must use amqp:// and address the in-cluster rabbitmq service on port 5672."
    }
    $userInfo = $connection.GetComponents([UriComponents]::UserInfo, [UriFormat]::UriEscaped)
    $credentials = $userInfo -split ":", 2
    $virtualHost = [uri]::UnescapeDataString($connection.AbsolutePath.TrimStart('/'))
    if ($credentials.Count -ne 2 -or [string]::IsNullOrWhiteSpace($credentials[0]) -or [string]::IsNullOrWhiteSpace($credentials[1]) -or [string]::IsNullOrWhiteSpace($virtualHost) -or $connection.Query -or $connection.Fragment) {
        throw "PLATFORM_RABBITMQ_URL must include a username, password, and virtual host, without query or fragment."
    }
    return @{
        Username = [uri]::UnescapeDataString($credentials[0])
        Password = [uri]::UnescapeDataString($credentials[1])
        VirtualHost = $virtualHost
    }
}

function Invoke-Checked([string]$Command, [string[]]$Arguments) {
    & $Command @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed: $Command $($Arguments -join ' ')" }
}

function Get-TextChecksum([string]$Value) {
    $sha256 = [System.Security.Cryptography.SHA256]::Create()
    try {
        $bytes = [System.Text.Encoding]::UTF8.GetBytes($Value)
        return [Convert]::ToHexString($sha256.ComputeHash($bytes)).ToLowerInvariant()
    } finally {
        $sha256.Dispose()
    }
}

function Get-SettingsChecksum([string[]]$Keys) {
    $keys = @($Keys | Sort-Object)
    $values = foreach ($key in $keys) { "$key=$([string]$script:settings[$key])" }
    return Get-TextChecksum ($values -join "`n")
}

function Get-SecretResourceVersion([string]$Name, [string]$Namespace) {
    $resourceVersion = [string](Invoke-Kubectl @(
        "get", "secret", $Name, "-n", $Namespace,
        "-o", "jsonpath={.metadata.resourceVersion}"
    ))
    if ([string]::IsNullOrWhiteSpace($resourceVersion)) {
        throw "Could not read the resource version for Secret '$Name' in namespace '$Namespace'."
    }
    return $resourceVersion.Trim()
}

function Get-FirstManifestDocument([string]$Manifest) {
    return ($Manifest -split '(?m)^---\s*$', 2)[0]
}

function Initialize-Context {
    $clusterName = Get-RequiredSetting "PLATFORM_KUBERNETES_CLUSTER_NAME"
    $expectedContext = "k3d-$clusterName"
    $configuredContext = Get-RequiredSetting "PLATFORM_KUBERNETES_CONTEXT"
    if ($configuredContext -cne $expectedContext) {
        throw "PLATFORM_KUBERNETES_CONTEXT must be '$expectedContext' for the configured k3d cluster."
    }
    if (-not [string]::IsNullOrWhiteSpace($script:context) -and $script:context -cne $expectedContext) {
        throw "The requested kube context '$($script:context)' does not match '$expectedContext'."
    }
    $script:context = $configuredContext
}

function Invoke-Kubectl([string[]]$Arguments) {
    Initialize-Context
    Invoke-Checked "kubectl" (@("--context", $script:context) + $Arguments)
}

function Invoke-Cluster([string]$ClusterAction) {
    $clusterScript = Join-Path $PSScriptRoot "cluster.ps1"
    Invoke-Checked "pwsh" @("-NoProfile", "-File", $clusterScript, $ClusterAction)
}

function Read-Images {
    $script:imageMode = Get-RequiredSetting "PLATFORM_KUBERNETES_IMAGE_MODE"
    if ($script:imageMode -notin @("local", "registry")) { throw "PLATFORM_KUBERNETES_IMAGE_MODE must be local or registry." }
    $tag = Get-RequiredSetting "PLATFORM_IMAGE_TAG"
    if ($tag -notmatch '^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$') { throw "PLATFORM_IMAGE_TAG is not a valid image tag." }
    $names = @("identity", "billing", "catalog", "inference", "serving", "web")
    $registry = if ($script:imageMode -eq "registry") { (Get-RequiredSetting "PLATFORM_IMAGE_REGISTRY").TrimEnd('/') } else { "" }
    if ($registry -match '^https?://' -or $registry -match '\s') { throw "PLATFORM_IMAGE_REGISTRY must not contain a URL scheme or whitespace." }
    foreach ($name in $names) {
        $imageName = "platform-$name"
        $script:images[$name] = if ($registry) { "$registry/${imageName}:$tag" } else { "${imageName}:$tag" }
    }
}

function Assert-TcpPort([string]$Name) {
    $value = Get-RequiredSetting $Name
    $port = 0
    if (-not [int]::TryParse($value, [ref]$port) -or $port -lt 1 -or $port -gt 65535) {
        throw "$Name must be a valid TCP port."
    }
}

function Assert-StartConfiguration {
    Initialize-Context
    Read-Images

    if ((Get-RequiredSetting "PLATFORM_KUBERNETES_GPU_ENABLED") -cne "true") {
        throw "PLATFORM_KUBERNETES_GPU_ENABLED must be true; model serving requires a GPU-enabled Kubernetes node."
    }

    foreach ($name in @("identity", "billing", "catalog", "inference", "serving")) {
        foreach ($key in $script:configKeys[$name]) {
            if ($key -eq "PLATFORM_CATALOG_KUBERNETES_GPU_DRIVER_LIBRARY_PATH") { continue }
            $null = Get-RequiredSetting $key
        }
        foreach ($key in $script:secretKeys[$name]) { $null = Get-RequiredSetting $key }
    }
    $requiredSettings = @(
        "PLATFORM_KUBERNETES_ROLLOUT_TIMEOUT_SECONDS",
        "PLATFORM_GRAFANA_ADMIN_PASSWORD", "PLATFORM_MLFLOW_FLASK_SERVER_SECRET_KEY",
        "PLATFORM_MLFLOW_ARTIFACT_STORAGE_SIZE",
        "POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD"
    )
    $requiredSettings += "PLATFORM_KUBERNETES_GPU_SHARING_REPLICAS"
    foreach ($key in $requiredSettings) { $null = Get-RequiredSetting $key }

    foreach ($name in @("IDENTITY", "BILLING", "CATALOG", "INFERENCE", "SERVING")) {
        Assert-TcpPort "PLATFORM_${name}_PORT"
    }
    $script:namespace = Get-RequiredSetting "PLATFORM_KUBERNETES_NAMESPACE"
    if ($script:namespace -notmatch '^[a-z0-9]([-a-z0-9]*[a-z0-9])?$' -or $script:namespace.Length -gt 63) {
        throw "PLATFORM_KUBERNETES_NAMESPACE must be a valid Kubernetes namespace name."
    }
    $script:runtimeNamespace = Get-RequiredSetting "PLATFORM_CATALOG_KUBERNETES_RUNTIME_NAMESPACE"
    if ($script:runtimeNamespace -notmatch '^[a-z0-9]([-a-z0-9]*[a-z0-9])?$' -or $script:runtimeNamespace.Length -gt 63) {
        throw "PLATFORM_CATALOG_KUBERNETES_RUNTIME_NAMESPACE must be a valid Kubernetes namespace name."
    }
    $runtimeSecretName = Get-RequiredSetting "PLATFORM_CATALOG_MLFLOW_RUNTIME_SECRET_NAME"
    if ($runtimeSecretName -notmatch '^[a-z0-9]([-a-z0-9]*[a-z0-9])?(\.[a-z0-9]([-a-z0-9]*[a-z0-9])?)*$' -or $runtimeSecretName.Length -gt 253) {
        throw "PLATFORM_CATALOG_MLFLOW_RUNTIME_SECRET_NAME must be a valid Kubernetes Secret name."
    }

    $sharingReplicas = 0
    if (-not [int]::TryParse((Get-RequiredSetting "PLATFORM_KUBERNETES_GPU_SHARING_REPLICAS"), [ref]$sharingReplicas) -or $sharingReplicas -lt 1) {
        throw "PLATFORM_KUBERNETES_GPU_SHARING_REPLICAS must be a positive integer."
    }
    $timeout = 0
    if (-not [int]::TryParse((Get-RequiredSetting "PLATFORM_KUBERNETES_ROLLOUT_TIMEOUT_SECONDS"), [ref]$timeout) -or $timeout -lt 1) {
        throw "PLATFORM_KUBERNETES_ROLLOUT_TIMEOUT_SECONDS must be a positive integer."
    }

    $internalSecrets = @(
        (Get-RequiredSetting "PLATFORM_IDENTITY_INTERNAL_SECRET"),
        (Get-RequiredSetting "PLATFORM_IDENTITY_BILLING_INTERNAL_SECRET"),
        (Get-RequiredSetting "PLATFORM_BILLING_INTERNAL_SECRET"),
        (Get-RequiredSetting "PLATFORM_CATALOG_INTERNAL_SECRET"),
        (Get-RequiredSetting "PLATFORM_INFERENCE_INTERNAL_AUTH_SECRET")
    )
    if (@($internalSecrets | Select-Object -Unique).Count -ne 1) {
        throw "All backend internal auth secrets must match because service clients share this bearer credential."
    }
    $null = [uri](Get-RequiredSetting "PLATFORM_CATALOG_MLFLOW_TRACKING_URI")
    $catalogDatabaseUrl = Get-RequiredSetting "PLATFORM_CATALOG_DATABASE_URL"
    if ($catalogDatabaseUrl -notmatch '^postgres(ql)?://') {
        throw "PLATFORM_CATALOG_DATABASE_URL must use a PostgreSQL connection URL."
    }
    if ($catalogDatabaseUrl -match '[?&]options=') {
        throw "PLATFORM_CATALOG_DATABASE_URL already sets PostgreSQL options; the MLflow schema search path must be configured separately."
    }
    $storageSize = Get-RequiredSetting "PLATFORM_MLFLOW_ARTIFACT_STORAGE_SIZE"
    if ($storageSize -notmatch '^\d+(Ki|Mi|Gi|Ti)$') { throw "PLATFORM_MLFLOW_ARTIFACT_STORAGE_SIZE must use a Kubernetes storage unit." }
    $rabbitMqStorageSize = Get-RequiredSetting "PLATFORM_RABBITMQ_STORAGE_SIZE"
    if ($rabbitMqStorageSize -notmatch '^\d+(Ki|Mi|Gi|Ti)$') { throw "PLATFORM_RABBITMQ_STORAGE_SIZE must use a Kubernetes storage unit." }
    $null = Get-RequiredSetting "PLATFORM_RABBITMQ_IMAGE"
    $null = Get-RabbitMqConnection

    $null = Get-RequiredSetting "PLATFORM_TRAEFIK_IMAGE"
    $nodePort = 0
    if (-not [int]::TryParse((Get-RequiredSetting "PLATFORM_KUBERNETES_INGRESS_NODE_PORT"), [ref]$nodePort) -or $nodePort -lt 30000 -or $nodePort -gt 32767) {
        throw "PLATFORM_KUBERNETES_INGRESS_NODE_PORT must be a Kubernetes NodePort (30000-32767)."
    }

    foreach ($fileName in @(
        "02-database/postgres-service.yaml", "02-database/postgres-statefulset.yaml",
        "02-database/rabbitmq-service.yaml", "02-database/rabbitmq-pvc.yaml", "02-database/rabbitmq-statefulset.yaml",
        "03-model/mlflow.yaml", "04-backend/migrations.yaml",
        "04-backend/identity.yaml", "04-backend/billing.yaml", "04-backend/catalog-runtime-rbac.yaml",
        "04-backend/catalog.yaml",
        "04-backend/inference.yaml", "04-backend/serving.yaml", "05-frontend/frontend-service.yaml",
        "05-frontend/frontend-deployment.yaml",
        "06-routing/ingress.yaml", "06-routing/traefik.yaml",
        "00-namespaces/namespaces.yaml"
    )) {
        $null = Render-Manifest (Join-Path $manifestRoot $fileName)
    }
    $null = Render-DevicePluginManifest
}

function Build-Images {
    Read-Images
    foreach ($name in @("identity", "billing", "catalog", "inference", "serving")) {
        $directory = $name.Replace("-", "_")
        Invoke-Checked "docker" @("build", "--tag", $script:images[$name], "--file", "backend/$directory/Dockerfile", ".")
    }
    Invoke-Checked "docker" @("build", "--tag", $script:images.web, "--file", "frontend/Dockerfile", ".")
    Invoke-Checked "docker" @(
        "build", "--tag", (Get-RequiredSetting "PLATFORM_CATALOG_VLLM_IMAGE"),
        "--build-arg", "VLLM_BASE_IMAGE=$(Get-RequiredSetting 'PLATFORM_CATALOG_VLLM_BASE_IMAGE')",
        "--file", "infrastructure/model-runtime/Dockerfile", "."
    )
}

function Publish-Images {
    Read-Images
    if ($script:imageMode -ne "registry") { throw "Publishing requires PLATFORM_KUBERNETES_IMAGE_MODE=registry." }
    Build-Images
    foreach ($image in $script:images.Values) { Invoke-Checked "docker" @("push", $image) }
    Invoke-Checked "docker" @("push", (Get-RequiredSetting "PLATFORM_CATALOG_VLLM_IMAGE"))
}

function Import-LocalImages {
    Read-Images
    $cluster = Get-RequiredSetting "PLATFORM_KUBERNETES_CLUSTER_NAME"
    $images = @($script:images.Values) + (Get-RequiredSetting "PLATFORM_CATALOG_VLLM_IMAGE")
    Invoke-Checked "k3d" (@("image", "import") + $images + @("--cluster", $cluster))
}

function Apply-ServiceSettings {
    foreach ($name in @("identity", "billing", "catalog", "inference", "serving")) {
        $configData = @{}
        foreach ($key in $script:configKeys[$name]) {
            if ($key -eq "PLATFORM_CATALOG_KUBERNETES_GPU_DRIVER_LIBRARY_PATH") {
                $configData[$key] = [string]$script:settings[$key]
            } else {
                $configData[$key] = Get-RequiredSetting $key
            }
        }
        $configMap = @{
            apiVersion = "v1"; kind = "ConfigMap"
            metadata = @{ name = "$name-config"; namespace = $script:namespace }
            data = $configData
        } | ConvertTo-Json -Depth 5 -Compress
        $configMap | & kubectl --context $script:context apply -f -
        if ($LASTEXITCODE -ne 0) { throw "Could not apply $name ConfigMap." }

        $secretData = @{}
        foreach ($key in $script:secretKeys[$name]) { $secretData[$key] = Get-RequiredSetting $key }
        $secret = @{
            apiVersion = "v1"; kind = "Secret"
            metadata = @{ name = "$name-secrets"; namespace = $script:namespace }
            type = "Opaque"; stringData = $secretData
        } | ConvertTo-Json -Depth 5 -Compress
        $secret | & kubectl --context $script:context apply -f -
        if ($LASTEXITCODE -ne 0) { throw "Could not apply $name Secret." }
        $secretResourceVersion = Get-SecretResourceVersion "$name-secrets" $script:namespace
        $script:serviceChecksums[$name].secret = Get-TextChecksum $secretResourceVersion
    }

    $postgresPassword = Get-RequiredSetting "POSTGRES_PASSWORD"
    $grafanaPassword = Get-RequiredSetting "PLATFORM_GRAFANA_ADMIN_PASSWORD"
    $postgresSecret = @{
        apiVersion = "v1"; kind = "Secret"
        metadata = @{ name = "platform-secrets"; namespace = $script:namespace }
        type = "Opaque"; stringData = @{ POSTGRES_PASSWORD = $postgresPassword; PLATFORM_GRAFANA_ADMIN_PASSWORD = $grafanaPassword }
    } | ConvertTo-Json -Depth 4 -Compress
    $postgresSecret | & kubectl --context $script:context apply -f -
    if ($LASTEXITCODE -ne 0) { throw "Could not apply the PostgreSQL Secret." }
    $sharedSecretResourceVersion = Get-SecretResourceVersion "platform-secrets" $script:namespace

    $rabbitMqConnection = Get-RabbitMqConnection
    $rabbitMqSecret = @{
        apiVersion = "v1"; kind = "Secret"
        metadata = @{ name = "rabbitmq-secrets"; namespace = $script:namespace }
        type = "Opaque"
        stringData = @{
            RABBITMQ_DEFAULT_USER = $rabbitMqConnection.Username
            RABBITMQ_DEFAULT_PASS = $rabbitMqConnection.Password
            RABBITMQ_DEFAULT_VHOST = $rabbitMqConnection.VirtualHost
        }
    } | ConvertTo-Json -Depth 4 -Compress
    $rabbitMqSecret | & kubectl --context $script:context apply -f -
    if ($LASTEXITCODE -ne 0) { throw "Could not apply the RabbitMQ Secret." }
    $script:rabbitMqSecretChecksum = Get-TextChecksum (Get-SecretResourceVersion "rabbitmq-secrets" $script:namespace)

    $trackingUri = [uri](Get-RequiredSetting "PLATFORM_CATALOG_MLFLOW_TRACKING_URI")
    $allowedHosts = @($trackingUri.Authority, "localhost:*", "127.0.0.1:*") -join ","
    $mlflowConfig = @{
        apiVersion = "v1"; kind = "ConfigMap"
        metadata = @{ name = "mlflow-config"; namespace = $script:namespace }
        data = @{ MLFLOW_ALLOWED_HOSTS = $allowedHosts }
    } | ConvertTo-Json -Depth 4 -Compress
    $mlflowConfig | & kubectl --context $script:context apply -f -
    if ($LASTEXITCODE -ne 0) { throw "Could not apply the MLflow ConfigMap." }

    $catalogDatabaseUrl = Get-RequiredSetting "PLATFORM_CATALOG_DATABASE_URL"
    $mlflowBackendUrl = $catalogDatabaseUrl -replace '^postgres://', 'postgresql://'
    $querySeparator = if ($mlflowBackendUrl.Contains("?")) { "&" } else { "?" }
    $mlflowBackendUrl += "${querySeparator}options=-csearch_path%3Dmlflow"
    $mlflowAdminUsername = Get-RequiredSetting "PLATFORM_MLFLOW_ADMIN_USERNAME"
    $mlflowAdminPassword = Get-RequiredSetting "PLATFORM_MLFLOW_ADMIN_PASSWORD"
    $mlflowFlaskSecret = Get-RequiredSetting "PLATFORM_MLFLOW_FLASK_SERVER_SECRET_KEY"
    $mlflowSecret = @{
        apiVersion = "v1"; kind = "Secret"
        metadata = @{ name = "mlflow-secrets"; namespace = $script:namespace }
        type = "Opaque"
        stringData = @{
            MLFLOW_BACKEND_STORE_URI = $mlflowBackendUrl
            MLFLOW_AUTH_ADMIN_USERNAME = $mlflowAdminUsername
            MLFLOW_AUTH_ADMIN_PASSWORD = $mlflowAdminPassword
            MLFLOW_FLASK_SERVER_SECRET_KEY = $mlflowFlaskSecret
        }
    } | ConvertTo-Json -Depth 4 -Compress
    $mlflowSecret | & kubectl --context $script:context apply -f -
    if ($LASTEXITCODE -ne 0) { throw "Could not apply the MLflow Secret." }
    $mlflowSecretResourceVersion = Get-SecretResourceVersion "mlflow-secrets" $script:namespace
    $script:mlflowSecretChecksum = Get-TextChecksum (
        "$($script:namespace)=$sharedSecretResourceVersion`nmlflow=$mlflowSecretResourceVersion"
    )
    $script:grafanaSecretChecksum = Get-TextChecksum $sharedSecretResourceVersion

    $readerSecretName = Get-RequiredSetting "PLATFORM_CATALOG_MLFLOW_RUNTIME_SECRET_NAME"
    $readerSecret = @{
        apiVersion = "v1"; kind = "Secret"
        metadata = @{ name = $readerSecretName; namespace = $script:runtimeNamespace }
        type = "Opaque"
        stringData = @{
            MLFLOW_TRACKING_USERNAME = Get-RequiredSetting "PLATFORM_MLFLOW_RUNTIME_USERNAME"
            MLFLOW_TRACKING_PASSWORD = Get-RequiredSetting "PLATFORM_MLFLOW_RUNTIME_PASSWORD"
        }
    } | ConvertTo-Json -Depth 4 -Compress
    $readerSecret | & kubectl --context $script:context apply -f -
    if ($LASTEXITCODE -ne 0) { throw "Could not apply the model runtime MLflow credentials." }
}

function Render-Manifest([string]$Path) {
    $manifest = Get-Content -LiteralPath $Path -Raw
    $normalizedPath = $Path.Replace('\', '/')
    $manifest = $manifest.Replace("__PLATFORM_KUBERNETES_NAMESPACE__", $script:namespace)
    $manifest = $manifest.Replace("__PLATFORM_CATALOG_KUBERNETES_RUNTIME_NAMESPACE__", $script:runtimeNamespace)
    $imagePlaceholders = @{
        identity = "IDENTITY"; billing = "BILLING"; catalog = "CATALOG"; inference = "INFERENCE"
        'serving' = "SERVING"; web = "WEB"
    }
    foreach ($name in $imagePlaceholders.Keys) {
        $manifest = $manifest.Replace("__PLATFORM_$($imagePlaceholders[$name])_IMAGE__", $script:images[$name])
    }
    foreach ($name in @("identity", "billing", "catalog", "inference", "serving")) {
        $serviceKey = if ($name -eq "serving") { "SERVING" } else { $name.ToUpperInvariant() }
        $portKey = "PLATFORM_${serviceKey}_PORT"
        if ($script:settings.ContainsKey($portKey)) { $manifest = $manifest.Replace("__${portKey}__", [string]$script:settings[$portKey]) }
    }
    if ($normalizedPath.EndsWith("06-routing/traefik.yaml")) {
        $manifest = $manifest.Replace("__PLATFORM_KUBERNETES_INGRESS_NODE_PORT__", (Get-RequiredSetting "PLATFORM_KUBERNETES_INGRESS_NODE_PORT"))
        $manifest = $manifest.Replace("__PLATFORM_TRAEFIK_IMAGE__", (Get-RequiredSetting "PLATFORM_TRAEFIK_IMAGE"))
    }
    if ($normalizedPath.EndsWith("02-database/postgres-statefulset.yaml")) {
        $manifest = $manifest.Replace("__POSTGRES_DB__", (Get-RequiredSetting "POSTGRES_DB"))
        $manifest = $manifest.Replace("__POSTGRES_USER__", (Get-RequiredSetting "POSTGRES_USER"))
    }
    if ($normalizedPath.EndsWith("02-database/rabbitmq-statefulset.yaml")) {
        $manifest = $manifest.Replace("__PLATFORM_RABBITMQ_IMAGE__", (Get-RequiredSetting "PLATFORM_RABBITMQ_IMAGE"))
        $manifest = $manifest.Replace("__PLATFORM_RABBITMQ_SECRET_CHECKSUM__", $script:rabbitMqSecretChecksum)
    }
    if ($normalizedPath.EndsWith("02-database/rabbitmq-pvc.yaml")) {
        $storageSize = Get-RequiredSetting "PLATFORM_RABBITMQ_STORAGE_SIZE"
        if ($storageSize -notmatch '^\d+(Ki|Mi|Gi|Ti)$') { throw "PLATFORM_RABBITMQ_STORAGE_SIZE must use a Kubernetes storage unit." }
        $manifest = $manifest.Replace("__PLATFORM_RABBITMQ_STORAGE_SIZE__", $storageSize)
    }
    if ($normalizedPath.EndsWith("03-model/mlflow.yaml")) {
        $storageSize = Get-RequiredSetting "PLATFORM_MLFLOW_ARTIFACT_STORAGE_SIZE"
        if ($storageSize -notmatch '^\d+(Ki|Mi|Gi|Ti)$') { throw "PLATFORM_MLFLOW_ARTIFACT_STORAGE_SIZE must use a Kubernetes storage unit." }
        $manifest = $manifest.Replace("__PLATFORM_MLFLOW_ARTIFACT_STORAGE_SIZE__", $storageSize)
        $manifest = $manifest.Replace("__PLATFORM_MLFLOW_IMAGE__", (Get-RequiredSetting "PLATFORM_MLFLOW_IMAGE"))
        $manifest = $manifest.Replace("__POSTGRES_DB__", (Get-RequiredSetting "POSTGRES_DB"))
        $manifest = $manifest.Replace("__POSTGRES_USER__", (Get-RequiredSetting "POSTGRES_USER"))
    }
    foreach ($name in @("identity", "billing", "catalog", "inference", "serving")) {
        $serviceKey = if ($name -eq "serving") { "SERVING" } else { $name.ToUpperInvariant() }
        foreach ($kind in @("config", "secret")) {
            $token = "__PLATFORM_${serviceKey}_$($kind.ToUpperInvariant())_CHECKSUM__"
            if ($manifest.Contains($token)) {
                $manifest = $manifest.Replace($token, $script:serviceChecksums[$name][$kind])
            }
        }
    }
    if ($normalizedPath.EndsWith("03-model/mlflow.yaml")) {
        $trackingUri = [uri](Get-RequiredSetting "PLATFORM_CATALOG_MLFLOW_TRACKING_URI")
        $allowedHosts = @($trackingUri.Authority, "localhost:*", "127.0.0.1:*") -join ","
        $configMaterial = "$allowedHosts`n$(Get-FirstManifestDocument $manifest)"
        $manifest = $manifest.Replace(
            "__PLATFORM_MLFLOW_CONFIG_CHECKSUM__", (Get-TextChecksum $configMaterial)
        )
        $manifest = $manifest.Replace(
            "__PLATFORM_MLFLOW_SECRET_CHECKSUM__", $script:mlflowSecretChecksum
        )
    }
    if ($normalizedPath.EndsWith("07-observability/monitoring.yaml")) {
        $manifest = $manifest.Replace(
            "__PLATFORM_MONITORING_CONFIG_CHECKSUM__",
            (Get-TextChecksum (Get-FirstManifestDocument $manifest))
        )
        $manifest = $manifest.Replace(
            "__PLATFORM_GRAFANA_SECRET_CHECKSUM__", $script:grafanaSecretChecksum
        )
    }
    if ($manifest -match '__PLATFORM_[A-Z0-9_]+__') { throw "Unrendered manifest value in '$Path'." }
    return $manifest
}

function Render-DevicePluginManifest {
    $manifest = Get-Content -LiteralPath (Join-Path $manifestRoot "01-gpu/nvidia-device-plugin.yaml") -Raw
    $manifest = $manifest.Replace(
        "__PLATFORM_KUBERNETES_GPU_DEVICE_PLUGIN_IMAGE__",
        (Get-RequiredSetting "PLATFORM_KUBERNETES_GPU_DEVICE_PLUGIN_IMAGE")
    )
    $manifest = $manifest.Replace(
        "__PLATFORM_GPU_SHARING_REPLICAS__", (Get-RequiredSetting "PLATFORM_KUBERNETES_GPU_SHARING_REPLICAS")
    )
    $manifest = $manifest.Replace(
        "__PLATFORM_CATALOG_KUBERNETES_GPU_RUNTIME_CLASS__",
        (Get-RequiredSetting "PLATFORM_CATALOG_KUBERNETES_GPU_RUNTIME_CLASS")
    )
    $manifest = $manifest.Replace(
        "__PLATFORM_CATALOG_KUBERNETES_GPU_RESOURCE_NAME__",
        (Get-RequiredSetting "PLATFORM_CATALOG_KUBERNETES_GPU_RESOURCE_NAME")
    )
    $driverPath = [string]$script:settings["PLATFORM_CATALOG_KUBERNETES_GPU_DRIVER_LIBRARY_PATH"]
    if ($driverPath) {
        $manifest = $manifest.Replace("__PLATFORM_CATALOG_KUBERNETES_GPU_DRIVER_LIBRARY_PATH__", $driverPath)
    } else {
        $manifest = [regex]::Replace($manifest, '(?m)^\s*# WSL_GPU_MOUNT_START\r?\n.*?^\s*# WSL_GPU_MOUNT_END\r?\n', '', 'Singleline')
    }
    $manifest = $manifest.Replace(
        "__PLATFORM_DEVICE_PLUGIN_CONFIG_CHECKSUM__",
        (Get-TextChecksum (Get-FirstManifestDocument $manifest))
    )
    if ($manifest -match '__PLATFORM_[A-Z0-9_]+__') { throw "Unrendered value in the NVIDIA device plugin manifest." }
    return $manifest
}

function Wait-GpuResources {
    $timeout = [int](Get-RequiredSetting "PLATFORM_KUBERNETES_ROLLOUT_TIMEOUT_SECONDS")
    Invoke-Kubectl @(
        "rollout", "status", "daemonset/platform-nvidia-device-plugin",
        "-n", "kube-system", "--timeout=${timeout}s"
    )

    $resource = Get-RequiredSetting "PLATFORM_CATALOG_KUBERNETES_GPU_RESOURCE_NAME"
    $expectedGpuCount = [int](Get-RequiredSetting "PLATFORM_KUBERNETES_GPU_SHARING_REPLICAS")
    $runtimeClass = Get-RequiredSetting "PLATFORM_CATALOG_KUBERNETES_GPU_RUNTIME_CLASS"
    $deadline = [DateTimeOffset]::UtcNow.AddSeconds($timeout)
    $gpuReady = $false
    do {
        $nodes = (Invoke-Kubectl @("get", "nodes", "-o", "json") | ConvertFrom-Json)
        $gpuTotal = 0
        foreach ($node in $nodes.items) {
            $capacity = $node.status.allocatable.PSObject.Properties[$resource]
            if ($null -ne $capacity) { $gpuTotal += [int]$capacity.Value }
        }
        $runtime = Invoke-Kubectl @(
            "get", "runtimeclass", $runtimeClass, "--ignore-not-found", "-o", "name"
        )
        $gpuReady = $gpuTotal -ge $expectedGpuCount -and [bool]$runtime
        if (-not $gpuReady -and [DateTimeOffset]::UtcNow -lt $deadline) {
            Start-Sleep -Seconds 1
        }
    } while (-not $gpuReady -and [DateTimeOffset]::UtcNow -lt $deadline)

    if (-not $gpuReady) {
        throw "GPU is mandatory, but Kubernetes did not publish at least $expectedGpuCount '$resource' resources and RuntimeClass '$runtimeClass' within ${timeout}s. Check GPU passthrough to the k3d node and the NVIDIA device plugin."
    }
    foreach ($node in $nodes.items) {
        $capacity = $node.status.allocatable.PSObject.Properties[$resource]
        $gpuCount = if ($null -eq $capacity) { "0" } else { [string]$capacity.Value }
        Write-Output "$($node.metadata.name) GPU=$gpuCount"
    }
}

function Assert-PostgresPasswordMatchesPersistentDatabase {
    $namespace = Invoke-Kubectl @("get", "namespace", $script:namespace, "--ignore-not-found", "-o", "name")
    if (-not $namespace) { return }

    $statefulSet = Invoke-Kubectl @(
        "get", "statefulset/postgres", "-n", $script:namespace, "--ignore-not-found", "-o", "name"
    )
    $claims = (Invoke-Kubectl @("get", "pvc", "-n", $script:namespace, "-o", "json") | ConvertFrom-Json)
    $hasDatabaseData = [bool]$statefulSet -or @(
        $claims.items | Where-Object { $_.metadata.name -like "data-postgres-*" }
    ).Count -gt 0
    if (-not $hasDatabaseData) { return }

    $secretJson = Invoke-Kubectl @(
        "get", "secret", "platform-secrets", "-n", $script:namespace, "--ignore-not-found", "-o", "json"
    )
    if (-not $secretJson) {
        throw "PostgreSQL data already exists but its Kubernetes Secret is missing; restore the matching credential before starting services."
    }
    $secret = $secretJson | ConvertFrom-Json
    if (-not $secret.data.POSTGRES_PASSWORD) {
        throw "PostgreSQL data already exists but its password is missing from Kubernetes Secret 'platform-secrets'."
    }
    $storedPassword = [System.Text.Encoding]::UTF8.GetString(
        [Convert]::FromBase64String($secret.data.POSTGRES_PASSWORD)
    )
    if ($storedPassword -cne (Get-RequiredSetting "POSTGRES_PASSWORD")) {
        throw "POSTGRES_PASSWORD differs from the credential for the persistent database. Rotate the PostgreSQL role password before updating this setting."
    }
}

function Apply-Manifest([string]$FileName, [string]$Namespace = $script:namespace) {
    $path = Join-Path $manifestRoot $FileName
    $rendered = Render-Manifest $path
    $rendered | & kubectl --context $script:context apply -n $Namespace -f -
    if ($LASTEXITCODE -ne 0) { throw "Could not apply manifest '$FileName'." }
}

function Apply-TraefikConfiguration {
    $manifest = Render-Manifest (Join-Path $manifestRoot "06-routing/traefik.yaml")
    $manifest | & kubectl --context $script:context apply -f -
    if ($LASTEXITCODE -ne 0) { throw "Could not apply the Traefik ingress controller." }
}

function Wait-TraefikNodePort {
    $expectedNodePort = [int](Get-RequiredSetting "PLATFORM_KUBERNETES_INGRESS_NODE_PORT")
    $timeout = Get-RequiredSetting "PLATFORM_KUBERNETES_ROLLOUT_TIMEOUT_SECONDS"
    $serviceJson = Invoke-Kubectl @(
        "get", "service/traefik", "-n", $script:namespace, "-o", "json"
    )
    $service = $serviceJson | ConvertFrom-Json
    $webPorts = @($service.spec.ports | Where-Object { $_.name -eq "web" })
    if ($webPorts.Count -ne 1 -or [int]$webPorts[0].nodePort -ne $expectedNodePort) {
        throw "Traefik Service web NodePort does not match configured port $expectedNodePort."
    }
    Invoke-Kubectl @("rollout", "status", "deployment/traefik", "-n", $script:namespace, "--timeout=${timeout}s")
}

function Remove-LegacyGatewayResources {
    Invoke-Kubectl @(
        "delete", "service/gateway", "deployment/gateway", "configmap/gateway",
        "-n", $script:namespace, "--ignore-not-found=true", "--wait=true"
    )
}

function Wait-Deployment([string]$Name) {
    $timeout = Get-RequiredSetting "PLATFORM_KUBERNETES_ROLLOUT_TIMEOUT_SECONDS"
    Invoke-Kubectl @("rollout", "status", "deployment/$Name", "-n", $script:namespace, "--timeout=${timeout}s")
}

function Wait-StatefulSet([string]$Name) {
    $timeout = Get-RequiredSetting "PLATFORM_KUBERNETES_ROLLOUT_TIMEOUT_SECONDS"
    Invoke-Kubectl @("rollout", "status", "statefulset/$Name", "-n", $script:namespace, "--timeout=${timeout}s")
}

function Remove-LegacyInferenceScheduler {
    Invoke-Kubectl @(
        "delete", "deployment/inference-scheduler", "-n", $script:namespace,
        "--ignore-not-found=true", "--wait=true"
    )
}

function Remove-LegacyInferenceQueue {
    foreach ($deployment in @("inference", "inference-worker")) {
        Invoke-Kubectl @(
            "delete", "deployment/$deployment", "-n", $script:namespace,
            "--ignore-not-found=true", "--cascade=foreground", "--wait=true"
        )
    }

    $virtualHost = (Get-RabbitMqConnection).VirtualHost
    $queueNames = Invoke-Kubectl @(
        "exec", "rabbitmq-0", "-n", $script:namespace, "--",
        "rabbitmqctl", "list_queues", "-p", $virtualHost, "--no-table-headers", "name"
    )
    if (@($queueNames | Where-Object { $_.Trim() -ceq "inference.requests" }).Count -gt 0) {
        Invoke-Kubectl @(
            "exec", "rabbitmq-0", "-n", $script:namespace, "--",
            "rabbitmqctl", "delete_queue", "inference.requests", "-p", $virtualHost
        )
    }
}

function Apply-Migrations {
    $migrationServices = @("identity", "billing", "catalog")
    $existingJobs = & kubectl --context $script:context get jobs -n $script:namespace -o name
    if ($LASTEXITCODE -ne 0) { throw "Could not inspect previous migration jobs." }
    foreach ($name in $migrationServices) {
        if ($existingJobs -contains "job.batch/$name-migration") {
            Invoke-Kubectl @("delete", "job/$name-migration", "-n", $script:namespace, "--wait=true")
        }
    }
    Apply-Manifest "04-backend/migrations.yaml"
    $timeout = Get-RequiredSetting "PLATFORM_KUBERNETES_ROLLOUT_TIMEOUT_SECONDS"
    foreach ($name in $migrationServices) {
        Invoke-Kubectl @("wait", "--for=condition=complete", "job/$name-migration", "-n", $script:namespace, "--timeout=${timeout}s")
    }
}

function Start-Platform {
    Assert-StartConfiguration
    Assert-PostgresPasswordMatchesPersistentDatabase
    $namespacesManifest = Render-Manifest (Join-Path $manifestRoot "00-namespaces/namespaces.yaml")
    $namespacesManifest | & kubectl --context $script:context apply -f -
    if ($LASTEXITCODE -ne 0) { throw "Could not apply the platform namespaces." }
    $plugin = Render-DevicePluginManifest
    $plugin | & kubectl --context $script:context apply -f -
    if ($LASTEXITCODE -ne 0) { throw "Could not apply the NVIDIA device plugin manifest." }
    Wait-GpuResources
    Apply-ServiceSettings
    Apply-Manifest "02-database/postgres-service.yaml"
    Apply-Manifest "02-database/postgres-statefulset.yaml"
    Apply-Manifest "02-database/rabbitmq-service.yaml"
    Apply-Manifest "02-database/rabbitmq-pvc.yaml"
    Apply-Manifest "02-database/rabbitmq-statefulset.yaml"
    Wait-StatefulSet "rabbitmq"
    Invoke-Kubectl @("rollout", "status", "statefulset/postgres", "-n", $script:namespace, "--timeout=$((Get-RequiredSetting 'PLATFORM_KUBERNETES_ROLLOUT_TIMEOUT_SECONDS'))s")
    Apply-Manifest "03-model/mlflow.yaml"
    Wait-Deployment "mlflow"
    Apply-Migrations
    Apply-Manifest "04-backend/identity.yaml"
    Apply-Manifest "04-backend/billing.yaml"
    Apply-Manifest "04-backend/catalog-runtime-rbac.yaml" -Namespace $script:runtimeNamespace
    Invoke-Kubectl @("delete", "deployment/catalog-model-runtime-reconciler", "-n", $script:namespace, "--ignore-not-found=true", "--wait=true")
    Apply-Manifest "04-backend/catalog.yaml"
    foreach ($deployment in @(
        "identity-publisher",
        "billing-event-consumer",
        "billing-outcome-publisher",
        "inference-publisher",
        "inference-usage-consumer"
    )) {
        Invoke-Kubectl @("delete", "deployment/$deployment", "-n", $script:namespace, "--ignore-not-found=true", "--wait=true")
    }
    Remove-LegacyInferenceScheduler
    Remove-LegacyInferenceQueue
    Apply-Manifest "04-backend/inference.yaml"
    Apply-Manifest "04-backend/serving.yaml"
    Apply-Manifest "05-frontend/frontend-service.yaml"
    Apply-Manifest "05-frontend/frontend-deployment.yaml"
    Remove-LegacyGatewayResources
    Apply-TraefikConfiguration
    Wait-TraefikNodePort
    Apply-Manifest "06-routing/ingress.yaml"
    Apply-Manifest "07-observability/monitoring.yaml"
    foreach ($name in @("identity", "billing", "catalog", "inference", "serving", "web")) { Wait-Deployment $name }
    if (Test-DebugMode) {
        Configure-LocalHostname
        Write-Output "Debug UI: http://$(Get-RequiredSetting 'PLATFORM_LOCAL_HOSTNAME')"
    }
}

function Test-DebugMode {
    foreach ($service in @("IDENTITY", "BILLING", "CATALOG", "INFERENCE", "SERVING")) {
        if ((Get-RequiredSetting "PLATFORM_${service}_DEBUG") -cne "true") {
            return $false
        }
    }
    return $true
}

function Configure-LocalHostname {
    $hostnameScript = Join-Path $PSScriptRoot "local-hostname.ps1"
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($identity)
    if ($principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        & $hostnameScript -ReplacePortProxy
        return
    }

    $arguments = "-NoProfile -File `"$hostnameScript`" -ReplacePortProxy"
    $elevatedProcess = Start-Process `
        -FilePath (Get-Process -Id $PID).Path `
        -ArgumentList $arguments `
        -Verb RunAs `
        -WindowStyle Hidden `
        -Wait `
        -PassThru
    if ($elevatedProcess.ExitCode -ne 0) {
        throw "Could not configure the local hostname. Complete the Windows administrator prompt and retry the platform start."
    }
}

function Stop-PlatformDeployments {
    foreach ($namespace in @($script:namespace, $script:runtimeNamespace)) {
        Invoke-Kubectl @("scale", "deployments", "--all", "--replicas=0", "-n", $namespace)
    }
    Invoke-Kubectl @("scale", "statefulset/rabbitmq", "--replicas=0", "-n", $script:namespace)
}

Read-Environment
$script:namespace = Get-RequiredSetting "PLATFORM_KUBERNETES_NAMESPACE"
$script:runtimeNamespace = Get-RequiredSetting "PLATFORM_CATALOG_KUBERNETES_RUNTIME_NAMESPACE"
Push-Location $projectRoot
try {
    switch ($Action) {
        "Build" { Build-Images }
        "Publish" { Publish-Images }
        "Up" {
            Assert-StartConfiguration
            Read-Images
            Invoke-Cluster "Up"
            $null = Invoke-Kubectl @("get", "nodes")
            if ($script:imageMode -eq "local") { Build-Images; Import-LocalImages } else { Publish-Images }
            Start-Platform
        }
        "Start" { Assert-StartConfiguration; Invoke-Cluster "Start"; Start-Platform }
        "Stop" {
            Initialize-Context
            Stop-PlatformDeployments
        }
        "Restart" {
            Assert-StartConfiguration
            Invoke-Cluster "Start"
            Initialize-Context
            Assert-PostgresPasswordMatchesPersistentDatabase
            Stop-PlatformDeployments
            Start-Platform
        }
        "Status" {
            Invoke-Cluster "Status"
            Initialize-Context
            Invoke-Kubectl @("get", "nodes")
            Invoke-Kubectl @("get", "pods,services,deployments,statefulsets,jobs", "-n", $script:namespace)
            Invoke-Kubectl @("get", "pods,services,deployments", "-n", $script:runtimeNamespace)
        }
        "Registry" {
            Initialize-Context
            $localPort = Get-RequiredSetting "PLATFORM_MLFLOW_LOCAL_PORT"
            if ($localPort -notmatch '^\d+$' -or [int]$localPort -lt 1 -or [int]$localPort -gt 65535) {
                throw "PLATFORM_MLFLOW_LOCAL_PORT must be a valid TCP port."
            }
            Invoke-Kubectl @("port-forward", "--address", "127.0.0.1", "service/mlflow", "${localPort}:5000", "-n", $script:namespace)
        }
        "Database" {
            Initialize-Context
            $localPort = Get-RequiredSetting "PLATFORM_CATALOG_PUBLISH_DATABASE_PORT"
            if ($localPort -notmatch '^\d+$' -or [int]$localPort -lt 1 -or [int]$localPort -gt 65535) {
                throw "PLATFORM_CATALOG_PUBLISH_DATABASE_PORT must be a valid TCP port."
            }
            Invoke-Kubectl @("port-forward", "--address", "127.0.0.1", "service/postgres", "${localPort}:5432", "-n", $script:namespace)
        }
    }
} finally {
    Pop-Location
}


