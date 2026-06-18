param(
  [string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path,
  [string]$HostAddress = "127.0.0.1",
  [int]$BackendPort = 8000,
  [int]$FrontendPort = 5173
)

$ErrorActionPreference = "Stop"

$python = "C:\Users\asus\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
$dbPath = Join-Path $ProjectRoot "data\soy_inventory.db"
$logsDir = Join-Path $ProjectRoot "data\logs"
New-Item -ItemType Directory -Force -Path $logsDir | Out-Null

if (-not (Test-Path -LiteralPath $dbPath)) {
  throw "Local database not found: $dbPath"
}

Get-NetTCPConnection -LocalPort $BackendPort, $FrontendPort -ErrorAction SilentlyContinue |
  Where-Object { $_.OwningProcess -gt 0 } |
  Select-Object -ExpandProperty OwningProcess -Unique |
  ForEach-Object {
    Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue
  }

$backendCommand = @"
`$env:DATABASE_URL='sqlite:///$($dbPath.Replace('\', '/'))'
`$env:SECRET_KEY='local-dev-secret-do-not-use-in-production'
`$env:ENVIRONMENT='development'
Set-Location '$ProjectRoot'
& '$python' -m uvicorn backend.app.main:app --host $HostAddress --port $BackendPort
"@

Start-Process powershell.exe `
  -WindowStyle Hidden `
  -WorkingDirectory $ProjectRoot `
  -RedirectStandardOutput (Join-Path $logsDir "backend-local-out.log") `
  -RedirectStandardError (Join-Path $logsDir "backend-local-error.log") `
  -ArgumentList "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", $backendCommand

Start-Sleep -Seconds 2

$frontendCommand = @"
`$env:VITE_PROXY_TARGET='http://$HostAddress`:$BackendPort'
Set-Location '$ProjectRoot\frontend'
& npm.cmd run dev -- --host $HostAddress --port $FrontendPort
"@

Start-Process powershell.exe `
  -WindowStyle Hidden `
  -WorkingDirectory (Join-Path $ProjectRoot "frontend") `
  -RedirectStandardOutput (Join-Path $logsDir "frontend-local-out.log") `
  -RedirectStandardError (Join-Path $logsDir "frontend-local-error.log") `
  -ArgumentList "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", $frontendCommand

Write-Output "Local backend:  http://$HostAddress`:$BackendPort"
Write-Output "Local frontend: http://$HostAddress`:$FrontendPort"
Write-Output "Local database: $dbPath"
