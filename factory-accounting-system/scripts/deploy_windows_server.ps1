param(
  [string]$ProjectRoot = "C:\factory-app\app",
  [string]$FrontendTargetDir = "C:\factory-app\frontend-dist",
  [string]$FastApiServiceName = "FactoryFastAPI",
  [string]$NginxServiceName = "Nginx"
)

$ErrorActionPreference = "Stop"

$PackageRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Installer = Join-Path $PSScriptRoot "install_cloud_update.ps1"
if (
  (Test-Path -LiteralPath $Installer) -and
  (Test-Path -LiteralPath (Join-Path $PackageRoot "backend\app\main.py")) -and
  (Test-Path -LiteralPath (Join-Path $PackageRoot "frontend\dist\index.html")) -and
  ($PackageRoot.TrimEnd("\").ToLowerInvariant() -ne ([System.IO.Path]::GetFullPath($ProjectRoot)).TrimEnd("\").ToLowerInvariant())
) {
  & $Installer `
    -ProjectRoot $ProjectRoot `
    -FrontendTargetDir $FrontendTargetDir `
    -FastApiServiceName $FastApiServiceName `
    -NginxServiceName $NginxServiceName
  if (-not $?) {
    exit 1
  }
  exit 0
}

Set-Location $ProjectRoot

$python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$pip = Join-Path $ProjectRoot ".venv\Scripts\pip.exe"
$distDir = Join-Path $ProjectRoot "frontend\dist"

if (-not (Test-Path -LiteralPath $pip)) {
  throw "pip.exe not found at $pip. Please confirm ProjectRoot is correct."
}

& $pip install -r (Join-Path $ProjectRoot "requirements.txt")

if (-not (Test-Path -LiteralPath $distDir)) {
  throw "Prebuilt frontend dist not found at $distDir. Use the update package named with-dist."
}

New-Item -ItemType Directory -Force -Path $FrontendTargetDir | Out-Null
Get-ChildItem -LiteralPath $FrontendTargetDir -Force | Remove-Item -Recurse -Force
Copy-Item -Path (Join-Path $distDir "*") -Destination $FrontendTargetDir -Recurse -Force
Write-Output "Frontend published to $FrontendTargetDir"

$nssm = Get-Command nssm.exe -ErrorAction SilentlyContinue
if ($nssm) {
  & $nssm.Source restart $FastApiServiceName
  Write-Output "$FastApiServiceName restarted."

  $nginxService = Get-CimInstance Win32_Service | Where-Object { $_.Name -eq $NginxServiceName }
  if ($nginxService) {
    & $nssm.Source restart $NginxServiceName
    Write-Output "$NginxServiceName restarted."
    exit 0
  }
}

$nginxService = Get-CimInstance Win32_Service | Where-Object { $_.Name -like "*nginx*" -or $_.PathName -like "*nginx*" } | Select-Object -First 1
if ($nginxService -and $nginxService.PathName) {
  $nginxExe = ($nginxService.PathName -replace '^"', '') -replace '".*$', ''
  if (Test-Path -LiteralPath $nginxExe) {
    & $nginxExe -s reload
    Write-Output "Nginx reloaded via $nginxExe"
    exit 0
  }
}

$commonNginxPaths = @(
  "C:\nginx\nginx.exe",
  "C:\nginx-1.31.1\nginx.exe",
  "C:\Program Files\nginx\nginx.exe"
)

foreach ($path in $commonNginxPaths) {
  if (Test-Path -LiteralPath $path) {
    & $path -s reload
    Write-Output "Nginx reloaded via $path"
    exit 0
  }
}

Write-Warning "Could not find Nginx automatically. FastAPI/frontend updated; restart or reload Nginx manually."
