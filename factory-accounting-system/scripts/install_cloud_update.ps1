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

$PackageRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$ProjectRoot = [System.IO.Path]::GetFullPath($ProjectRoot)
$FrontendTargetDir = [System.IO.Path]::GetFullPath($FrontendTargetDir)
$Stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$BackupRoot = Join-Path (Join-Path (Split-Path $ProjectRoot -Parent) "backups") "app-update-$Stamp"

function Assert-NotRootPath([string]$PathValue, [string]$Label) {
  $full = [System.IO.Path]::GetFullPath($PathValue)
  $root = [System.IO.Path]::GetPathRoot($full)
  if ($full.TrimEnd("\") -eq $root.TrimEnd("\")) {
    throw "$Label points at a drive root and will not be modified: $full"
  }
}

function Copy-ReplaceDir([string]$Source, [string]$Destination) {
  if (-not (Test-Path -LiteralPath $Source)) {
    throw "Required package directory missing: $Source"
  }
  $sourceFull = (Resolve-Path -LiteralPath $Source).Path
  $destFull = [System.IO.Path]::GetFullPath($Destination)
  if ($sourceFull.TrimEnd("\").ToLowerInvariant() -eq $destFull.TrimEnd("\").ToLowerInvariant()) {
    return
  }
  Assert-NotRootPath $destFull "Destination"
  if (Test-Path -LiteralPath $destFull) {
    Remove-Item -LiteralPath $destFull -Recurse -Force
  }
  New-Item -ItemType Directory -Force -Path (Split-Path $destFull -Parent) | Out-Null
  Copy-Item -Path $sourceFull -Destination (Split-Path $destFull -Parent) -Recurse -Force
}

function Copy-FileIfPresent([string]$RelativePath) {
  $source = Join-Path $PackageRoot $RelativePath
  if (-not (Test-Path -LiteralPath $source)) {
    return
  }
  $dest = Join-Path $ProjectRoot $RelativePath
  $sourceFull = (Resolve-Path -LiteralPath $source).Path
  $destFull = [System.IO.Path]::GetFullPath($dest)
  if ($sourceFull.TrimEnd("\").ToLowerInvariant() -eq $destFull.TrimEnd("\").ToLowerInvariant()) {
    return
  }
  New-Item -ItemType Directory -Force -Path (Split-Path $destFull -Parent) | Out-Null
  Copy-Item -LiteralPath $sourceFull -Destination $destFull -Force
}

function Stop-ProcessTree([int]$ProcessId) {
  $children = Get-CimInstance Win32_Process -Filter "ParentProcessId=$ProcessId" -ErrorAction SilentlyContinue
  foreach ($child in $children) {
    Stop-ProcessTree -ProcessId ([int]$child.ProcessId)
  }
  Stop-Process -Id $ProcessId -Force -ErrorAction SilentlyContinue
}

function Clear-FastApiPort() {
  $listeners = Get-NetTCPConnection -LocalPort $ApiPort -State Listen -ErrorAction SilentlyContinue
  if (-not $listeners) {
    return
  }
  $projectPattern = [regex]::Escape($ProjectRoot)
  foreach ($processId in ($listeners | Select-Object -ExpandProperty OwningProcess -Unique)) {
    $process = Get-CimInstance Win32_Process -Filter "ProcessId=$processId" -ErrorAction SilentlyContinue
    if (-not $process) {
      continue
    }
    $commandLine = [string]$process.CommandLine
    $processName = [string]$process.Name
    $looksLikeFastApi = $commandLine -match $projectPattern -or $commandLine -match "uvicorn|backend\.app\.main|run_fastapi_production" -or $processName -match "python|uvicorn|powershell"
    if (-not $looksLikeFastApi) {
      Write-Warning "Port $ApiPort is used by PID $processId ($processName), but it does not look like this FastAPI app. Skipping forced stop."
      continue
    }
    Write-Output "Stopping stale FastAPI process on port ${ApiPort}: PID $processId $processName"
    Stop-ProcessTree -ProcessId ([int]$processId)
  }
}

function Stop-AppService() {
  $service = Get-CimInstance Win32_Service | Where-Object { $_.Name -eq $FastApiServiceName } | Select-Object -First 1
  if (-not $service) {
    Write-Warning "FastAPI service not found: $FastApiServiceName. Files will still be updated."
    return
  }
  $nssm = Get-Command nssm.exe -ErrorAction SilentlyContinue
  if ($nssm) {
    & $nssm.Source stop $FastApiServiceName
  } else {
    Stop-Service -Name $FastApiServiceName -Force -ErrorAction SilentlyContinue
  }
  Start-Sleep -Seconds 2
  Clear-FastApiPort
}

function Start-AppService() {
  $service = Get-CimInstance Win32_Service | Where-Object { $_.Name -eq $FastApiServiceName } | Select-Object -First 1
  if (-not $service) {
    Write-Warning "FastAPI service not found: $FastApiServiceName. Start it manually if needed."
    return
  }
  $nssm = Get-Command nssm.exe -ErrorAction SilentlyContinue
  if ($nssm) {
    & $nssm.Source start $FastApiServiceName
  } else {
    Start-Service -Name $FastApiServiceName
  }
}

function Reload-Nginx() {
  $nssm = Get-Command nssm.exe -ErrorAction SilentlyContinue
  if ($nssm) {
    $nginxService = Get-CimInstance Win32_Service | Where-Object { $_.Name -eq $NginxServiceName } | Select-Object -First 1
    if ($nginxService) {
      & $nssm.Source restart $NginxServiceName
      Write-Output "$NginxServiceName restarted."
      return
    }
  }

  $nginxService = Get-CimInstance Win32_Service | Where-Object { $_.Name -like "*nginx*" -or $_.PathName -like "*nginx*" } | Select-Object -First 1
  if ($nginxService -and $nginxService.PathName) {
    $nginxExe = ($nginxService.PathName -replace '^"', '') -replace '".*$', ''
    if (Test-Path -LiteralPath $nginxExe) {
      & $nginxExe -s reload
      Write-Output "Nginx reloaded via $nginxExe"
      return
    }
  }

  foreach ($path in @("C:\nginx\nginx.exe", "C:\nginx-1.31.1\nginx.exe", "C:\Program Files\nginx\nginx.exe")) {
    if (Test-Path -LiteralPath $path) {
      & $path -s reload
      Write-Output "Nginx reloaded via $path"
      return
    }
  }

  Write-Warning "Could not find Nginx automatically. Reload Nginx manually if the site still shows old assets."
}

function Wait-ForJson([string]$Url, [string]$Label) {
  $lastError = ""
  for ($i = 0; $i -lt 30; $i++) {
    try {
      $result = Invoke-RestMethod -Uri $Url -TimeoutSec 3
      Write-Output "$Label OK: $($result | ConvertTo-Json -Compress)"
      return
    } catch {
      $lastError = $_.Exception.Message
      Start-Sleep -Seconds 1
    }
  }
  throw "$Label failed after deployment: $lastError"
}

foreach ($required in @("backend\app\main.py", "backend\app\services.py", "frontend\dist\index.html", "requirements.txt")) {
  $path = Join-Path $PackageRoot $required
  if (-not (Test-Path -LiteralPath $path)) {
    throw "This does not look like a complete update package. Missing: $required"
  }
}

Write-Output "Package root: $PackageRoot"
Write-Output "Project root: $ProjectRoot"
Write-Output "Frontend target: $FrontendTargetDir"

New-Item -ItemType Directory -Force -Path $ProjectRoot | Out-Null
New-Item -ItemType Directory -Force -Path $BackupRoot | Out-Null

foreach ($relative in @("backend", "frontend\dist", "frontend\src", "scripts", "requirements.txt", "README.md", "DEPLOY_CHECKLIST.md", "deploy\nginx")) {
  $source = Join-Path $ProjectRoot $relative
  if (Test-Path -LiteralPath $source) {
    $dest = Join-Path $BackupRoot $relative
    New-Item -ItemType Directory -Force -Path (Split-Path $dest -Parent) | Out-Null
    Copy-Item -LiteralPath $source -Destination $dest -Recurse -Force
  }
}
Write-Output "Backup created: $BackupRoot"

Stop-AppService

Copy-ReplaceDir (Join-Path $PackageRoot "backend") (Join-Path $ProjectRoot "backend")
Copy-ReplaceDir (Join-Path $PackageRoot "frontend\dist") (Join-Path $ProjectRoot "frontend\dist")
Copy-ReplaceDir (Join-Path $PackageRoot "frontend\src") (Join-Path $ProjectRoot "frontend\src")
Copy-ReplaceDir (Join-Path $PackageRoot "scripts") (Join-Path $ProjectRoot "scripts")
if (Test-Path -LiteralPath (Join-Path $PackageRoot "docs")) {
  Copy-ReplaceDir (Join-Path $PackageRoot "docs") (Join-Path $ProjectRoot "docs")
}
if (Test-Path -LiteralPath (Join-Path $PackageRoot "deploy\nginx")) {
  Copy-ReplaceDir (Join-Path $PackageRoot "deploy\nginx") (Join-Path $ProjectRoot "deploy\nginx")
}

foreach ($file in @("requirements.txt", "README.md", "DEPLOY_CHECKLIST.md", "frontend\package.json", "frontend\package-lock.json", "frontend\vite.config.ts", "frontend\tsconfig.json", "frontend\tsconfig.node.json")) {
  Copy-FileIfPresent $file
}

$pip = Join-Path $ProjectRoot ".venv\Scripts\pip.exe"
if (-not (Test-Path -LiteralPath $pip)) {
  throw "pip.exe not found at $pip. Confirm the production virtualenv exists before deploying."
}
& $pip install -r (Join-Path $ProjectRoot "requirements.txt")

Assert-NotRootPath $FrontendTargetDir "FrontendTargetDir"
New-Item -ItemType Directory -Force -Path $FrontendTargetDir | Out-Null
Get-ChildItem -LiteralPath $FrontendTargetDir -Force | Remove-Item -Recurse -Force
Copy-Item -Path (Join-Path $ProjectRoot "frontend\dist\*") -Destination $FrontendTargetDir -Recurse -Force
Write-Output "Frontend published to $FrontendTargetDir"

Start-AppService
Reload-Nginx

Wait-ForJson $HealthUrl "Health check"
Wait-ForJson $TimeUrl "Time check"

Write-Output "Cloud update installed successfully."
