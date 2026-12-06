[CmdletBinding()]
param(
    [switch]$ReplacePortProxy
)

$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$environmentFile = Join-Path $projectRoot ".env"
if (-not (Test-Path -LiteralPath $environmentFile)) {
    throw "Missing root .env file. Copy .env.example and define the local ingress settings first."
}
$settings = @{}
foreach ($line in Get-Content -LiteralPath $environmentFile) {
    if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$') {
        $value = $Matches[2].Trim()
        if ($value.Length -ge 2 -and $value[0] -eq $value[-1] -and $value[0] -in @("'", '"')) {
            $value = $value.Substring(1, $value.Length - 2)
        }
        $settings[$Matches[1]] = $value
    }
}
if (-not $settings.ContainsKey("PLATFORM_LOCAL_HOSTNAME")) {
    throw "Set PLATFORM_LOCAL_HOSTNAME in the project .env first."
}
$hostname = [string]$settings["PLATFORM_LOCAL_HOSTNAME"]
if ([System.Uri]::CheckHostName($hostname) -ne [System.UriHostNameType]::Dns) {
    throw "PLATFORM_LOCAL_HOSTNAME must be a DNS hostname."
}
if (-not $settings.ContainsKey("PLATFORM_KUBERNETES_INGRESS_NODE_PORT")) {
    throw "Set PLATFORM_KUBERNETES_INGRESS_NODE_PORT in the project .env first."
}
$ingressPort = [string]$settings["PLATFORM_KUBERNETES_INGRESS_NODE_PORT"]
$port = 0
if (-not [int]::TryParse($ingressPort, [ref]$port) -or $port -lt 30000 -or $port -gt 32767) {
    throw "PLATFORM_KUBERNETES_INGRESS_NODE_PORT must be a Kubernetes NodePort (30000-32767)."
}

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Run this script from an elevated PowerShell; editing the Windows hosts file requires administrator rights."
}

$hostsFile = Join-Path $env:SystemRoot "System32\drivers\etc\hosts"
$escapedHostname = [regex]::Escape($hostname)
$existing = Select-String -LiteralPath $hostsFile -Pattern "^\s*\S+\s+$escapedHostname(?:\s|$)"
if ($existing -and $existing.Line -notmatch "^\s*127\.0\.0\.1\s+$escapedHostname(?:\s|$)") {
    throw "$hostname already maps to a different address in the Windows hosts file."
}
$proxyKey = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey(
    "SYSTEM\CurrentControlSet\Services\PortProxy\v4tov4\tcp"
)
$listener = "127.0.0.1/80"
$target = if ($null -eq $proxyKey) { $null } else { $proxyKey.GetValue($listener) }
if ($null -ne $proxyKey) { $proxyKey.Dispose() }
$desiredTarget = "127.0.0.1/$ingressPort"
if ($target -and $target -ne $desiredTarget -and -not $ReplacePortProxy) {
    throw "127.0.0.1:80 already forwards to '$target'. Rerun with -ReplacePortProxy to point it at the configured Ingress NodePort."
}
if ($target -ne $desiredTarget) {
    $ipHelper = Get-Service iphlpsvc
}
if (-not $target) {
    $listenerInUse = Get-NetTCPConnection -State Listen -LocalPort 80 -ErrorAction SilentlyContinue
    if ($listenerInUse) {
        throw "Port 80 is already in use; the local hostname proxy was not changed."
    }
}

if (-not $existing) {
    $content = [System.IO.File]::ReadAllText($hostsFile)
    $prefix = if ($content.EndsWith("`n")) { "" } else { "`r`n" }
    [System.IO.File]::AppendAllText(
        $hostsFile,
        "${prefix}127.0.0.1`t$hostname`r`n",
        [System.Text.Encoding]::ASCII
    )
}

if ($target -ne $desiredTarget) {
    if ($ipHelper.Status -ne "Running") { Start-Service iphlpsvc }
    if ($target) {
        netsh interface portproxy delete v4tov4 listenaddress=127.0.0.1 listenport=80 protocol=tcp | Out-Null
        if ($LASTEXITCODE -ne 0) {
            throw "Could not replace the existing local port 80 forwarding rule."
        }
    }
    netsh interface portproxy add v4tov4 listenaddress=127.0.0.1 listenport=80 connectaddress=127.0.0.1 connectport=$ingressPort protocol=tcp | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "Could not forward local port 80 to ingress port $ingressPort."
    }
}

ipconfig /flushdns | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw "Could not flush the Windows DNS cache."
}
Write-Output "Local address: http://${hostname} (Kubernetes Ingress NodePort $ingressPort)"
