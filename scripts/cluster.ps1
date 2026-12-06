#requires -Version 7.0
[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [ValidateSet("Up", "Start", "Stop", "Status")]
    [string]$Action = "Status"
)

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
$environmentFile = Join-Path $projectRoot ".env"
$nodeImageDirectory = Join-Path $projectRoot "infrastructure/k3d"
$toolsDirectory = Join-Path $projectRoot ".tools"
$env:PATH = "$toolsDirectory;$env:PATH"
$settings = @{}

if (-not (Test-Path -LiteralPath $environmentFile)) {
    throw "Missing root .env file. Copy .env.example and define the k3d settings first."
}

foreach ($line in Get-Content -LiteralPath $environmentFile) {
    if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$') {
        $value = $Matches[2].Trim()
        if ($value.Length -ge 2 -and $value[0] -eq $value[-1] -and $value[0] -in @("'", '"')) {
            $value = $value.Substring(1, $value.Length - 2)
        }
        $settings[$Matches[1]] = $value
    }
}

function Get-RequiredSetting([string]$Name) {
    if (-not $settings.ContainsKey($Name) -or [string]::IsNullOrWhiteSpace([string]$settings[$Name])) {
        throw "Set $Name in the project .env first."
    }
    return [string]$settings[$Name]
}

function Invoke-CommandChecked([string]$Command, [string[]]$Arguments) {
    & $Command @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed ($LASTEXITCODE): $Command $($Arguments -join ' ')"
    }
}

function Ensure-K3d {
    $version = Get-RequiredSetting "PLATFORM_K3D_VERSION"
    if ($version -notmatch '^\d+\.\d+\.\d+$') {
        throw "PLATFORM_K3D_VERSION must be a pinned semantic version."
    }

    $executable = Join-Path $toolsDirectory "k3d.exe"
    if (Test-Path -LiteralPath $executable) {
        $versionOutput = & $executable version 2>$null | Out-String
        if ($LASTEXITCODE -eq 0 -and $versionOutput -match "k3d version v?$([regex]::Escape($version))") {
            return
        }
    }

    New-Item -ItemType Directory -Path $toolsDirectory -Force | Out-Null
    $downloadPath = Join-Path $toolsDirectory ".k3d-$version.download"
    $releaseUrl = "https://github.com/k3d-io/k3d/releases/download/v$version"
    try {
        $checksums = Invoke-RestMethod -Uri "$releaseUrl/checksums.txt"
        $checksumMatch = [regex]::Match(
            [string]$checksums,
            '(?m)^([a-fA-F0-9]{64})\s+_dist/k3d-windows-amd64\.exe\s*$'
        )
        if (-not $checksumMatch.Success) {
            throw "The k3d release does not provide a Windows AMD64 checksum."
        }

        Invoke-WebRequest -Uri "$releaseUrl/k3d-windows-amd64.exe" -OutFile $downloadPath
        $actualChecksum = (Get-FileHash -LiteralPath $downloadPath -Algorithm SHA256).Hash
        if ($actualChecksum -ine $checksumMatch.Groups[1].Value) {
            throw "The downloaded k3d binary checksum does not match the official release checksum."
        }
        Move-Item -LiteralPath $downloadPath -Destination $executable -Force
    } finally {
        Remove-Item -LiteralPath $downloadPath -Force -ErrorAction SilentlyContinue
    }

    $versionOutput = & $executable version 2>$null | Out-String
    if ($LASTEXITCODE -ne 0 -or $versionOutput -notmatch "k3d version v?$([regex]::Escape($version))") {
        throw "The installed local k3d executable does not report configured version $version."
    }
}

function Assert-Commands([string[]]$Names) {
    foreach ($name in $Names) {
        if (-not (Get-Command $name -ErrorAction SilentlyContinue)) {
            throw "Required command '$name' is not installed or not available on PATH. No cluster changes were made."
        }
    }
}

function Assert-DockerEngine {
    $null = & docker info --format '{{.ServerVersion}}'
    if ($LASTEXITCODE -ne 0) { throw "Docker Engine is unavailable. No cluster changes were made." }
}

function Assert-ClusterImage([string]$Name) {
    $image = Get-RequiredSetting "PLATFORM_KUBERNETES_GPU_NODE_IMAGE"
    $expectedImageId = & docker image inspect --format '{{.Id}}' $image
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace(($expectedImageId | Out-String).Trim())) {
        throw "Configured GPU node image '$image' is unavailable locally. Run scripts/cluster.ps1 Up to build it."
    }

    $node = "k3d-$Name-server-0"
    $actualImageId = & docker inspect --format '{{.Image}}' $node
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace(($actualImageId | Out-String).Trim())) {
        throw "Cannot verify the k3d server node image. Recreate only this k3d cluster with scripts/cluster.ps1 Up; the Docker Desktop cluster is not affected."
    }
    if (($actualImageId | Out-String).Trim() -cne ($expectedImageId | Out-String).Trim()) {
        throw "k3d cluster '$Name' uses a different node image. Recreate only this k3d cluster with 'k3d cluster delete $Name', then run scripts/cluster.ps1 Up. The Docker Desktop cluster is not affected."
    }
}

function Get-Cluster([string]$Name) {
    $json = & k3d cluster list -o json
    if ($LASTEXITCODE -ne 0) { throw "Could not inspect k3d clusters." }
    return @($json | ConvertFrom-Json) | Where-Object { $_.name -ceq $Name }
}

function Build-NodeImage {
    $buildArguments = @(
        "build", "--file", (Join-Path $nodeImageDirectory "Dockerfile"),
        "--build-arg", "K3S_TAG=$(Get-RequiredSetting 'PLATFORM_KUBERNETES_GPU_NODE_K3S_TAG')",
        "--build-arg", "CUDA_IMAGE=$(Get-RequiredSetting 'PLATFORM_KUBERNETES_GPU_NODE_CUDA_IMAGE')",
        "--build-arg", "NVIDIA_CONTAINER_TOOLKIT_VERSION=$(Get-RequiredSetting 'PLATFORM_KUBERNETES_GPU_NODE_NVIDIA_CONTAINER_TOOLKIT_VERSION')",
        "--tag", (Get-RequiredSetting "PLATFORM_KUBERNETES_GPU_NODE_IMAGE"),
        $nodeImageDirectory
    )
    Invoke-CommandChecked "docker" $buildArguments
}

$clusterName = Get-RequiredSetting "PLATFORM_KUBERNETES_CLUSTER_NAME"
if ($clusterName -notmatch '^[a-z0-9]([a-z0-9-]*[a-z0-9])?$' -or $clusterName.Length -gt 63) {
    throw "PLATFORM_KUBERNETES_CLUSTER_NAME must be a lowercase Kubernetes-compatible name."
}
$expectedContext = "k3d-$clusterName"
if ((Get-RequiredSetting "PLATFORM_KUBERNETES_CONTEXT") -cne $expectedContext) {
    throw "PLATFORM_KUBERNETES_CONTEXT must be '$expectedContext' for the configured k3d cluster."
}

Ensure-K3d

switch ($Action) {
    "Up" {
        Assert-Commands @("k3d", "docker", "kubectl")
        Assert-DockerEngine
        if (-not (Get-Cluster $clusterName)) {
            $ingressPort = Get-RequiredSetting "PLATFORM_KUBERNETES_INGRESS_NODE_PORT"
            if ($ingressPort -notmatch '^\d+$' -or [int]$ingressPort -lt 30000 -or [int]$ingressPort -gt 32767) {
                throw "PLATFORM_KUBERNETES_INGRESS_NODE_PORT must be a Kubernetes NodePort (30000-32767)."
            }
            Build-NodeImage
            Invoke-CommandChecked "k3d" @(
                "cluster", "create", $clusterName,
                "--image", (Get-RequiredSetting "PLATFORM_KUBERNETES_GPU_NODE_IMAGE"),
                "--gpus", "all",
                "--port", "${ingressPort}:${ingressPort}@server:0",
                "--kubeconfig-update-default=false"
            )
            Invoke-CommandChecked "k3d" @("kubeconfig", "merge", $clusterName, "--kubeconfig-merge-default", "--kubeconfig-switch-context=false")
        } else {
            Assert-ClusterImage $clusterName
            Invoke-CommandChecked "k3d" @("cluster", "start", $clusterName)
        }
    }
    "Start" {
        Assert-Commands @("k3d", "docker", "kubectl")
        Assert-DockerEngine
        if (-not (Get-Cluster $clusterName)) { throw "k3d cluster '$clusterName' does not exist; use Up to create it." }
        Assert-ClusterImage $clusterName
        Invoke-CommandChecked "k3d" @("cluster", "start", $clusterName)
    }
    "Stop" {
        Assert-Commands @("k3d", "docker")
        Assert-DockerEngine
        if (-not (Get-Cluster $clusterName)) { throw "k3d cluster '$clusterName' does not exist." }
        Invoke-CommandChecked "k3d" @("cluster", "stop", $clusterName)
    }
    "Status" {
        Assert-Commands @("k3d")
        $cluster = Get-Cluster $clusterName
        if (-not $cluster) {
            Write-Output "k3d cluster '$clusterName' is not created."
        } else {
            $cluster | ConvertTo-Json -Depth 10
        }
    }
}
