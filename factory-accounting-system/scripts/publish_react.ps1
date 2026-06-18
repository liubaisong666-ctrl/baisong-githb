param(
  [string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path,
  [string]$TargetDir = "C:\factory-app\frontend-dist"
)

$ErrorActionPreference = "Stop"

$frontendDir = Join-Path $ProjectRoot "frontend"
$distDir = Join-Path $frontendDir "dist"

Set-Location $frontendDir
$npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
if ($npm) {
  & $npm.Source ci
  & $npm.Source run build
} elseif (-not (Test-Path -LiteralPath $distDir)) {
  throw "npm.cmd not found and no prebuilt frontend\dist directory exists. Install Node.js LTS, reopen PowerShell, or deploy a package that includes frontend\dist."
} else {
  Write-Output "npm.cmd not found; publishing prebuilt frontend\dist."
}

if (-not (Test-Path -LiteralPath $distDir)) {
  throw "React build output not found: $distDir"
}

New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null
Get-ChildItem -LiteralPath $TargetDir -Force | Remove-Item -Recurse -Force
Copy-Item -Path (Join-Path $distDir "*") -Destination $TargetDir -Recurse -Force

Write-Output "React frontend published to: $TargetDir"
