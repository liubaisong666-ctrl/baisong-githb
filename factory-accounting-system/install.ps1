param(
  [string]$ProjectRoot = "C:\factory-app\app",
  [string]$FrontendTargetDir = "C:\factory-app\frontend-dist",
  [string]$FastApiServiceName = "FactoryFastAPI",
  [string]$NginxServiceName = "Nginx",
  [int]$ApiPort = 8000,
  [string]$HealthUrl = "http://127.0.0.1:8000/api/health",
  [string]$TimeUrl = "http://127.0.0.1:8000/api/time"
)

$ErrorActionPreference = "Stop"

$installer = Join-Path $PSScriptRoot "scripts\install_cloud_update.ps1"
if (-not (Test-Path -LiteralPath $installer)) {
  throw "Missing installer: $installer. Please extract the full zip package before running install.ps1."
}

& $installer `
  -ProjectRoot $ProjectRoot `
  -FrontendTargetDir $FrontendTargetDir `
  -FastApiServiceName $FastApiServiceName `
  -NginxServiceName $NginxServiceName `
  -ApiPort $ApiPort `
  -HealthUrl $HealthUrl `
  -TimeUrl $TimeUrl
