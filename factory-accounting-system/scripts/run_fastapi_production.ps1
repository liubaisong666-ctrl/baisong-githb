param(
  [string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path,
  [string]$EnvFile = ".env.production",
  [string]$HostAddress = "127.0.0.1",
  [int]$Port = 8000,
  [int]$Workers = 2
)

$ErrorActionPreference = "Stop"

Set-Location $ProjectRoot

$envPath = Join-Path $ProjectRoot $EnvFile
if (Test-Path -LiteralPath $envPath) {
  Get-Content -LiteralPath $envPath | ForEach-Object {
    $line = $_.Trim()
    if (-not $line -or $line.StartsWith("#")) {
      return
    }
    $parts = $line.Split("=", 2)
    if ($parts.Count -eq 2) {
      [Environment]::SetEnvironmentVariable($parts[0].Trim(), $parts[1].Trim(), "Process")
    }
  }
}

if (-not $env:SECRET_KEY) {
  throw "SECRET_KEY is required. Create .env.production before starting FastAPI."
}

if (-not $env:DATABASE_URL) {
  throw "DATABASE_URL is required. Create .env.production before starting FastAPI."
}

$uvicorn = Join-Path $ProjectRoot ".venv\Scripts\uvicorn.exe"
if (-not (Test-Path -LiteralPath $uvicorn)) {
  throw "uvicorn.exe not found. Run: python -m venv .venv; .\.venv\Scripts\pip.exe install -r requirements.txt"
}

& $uvicorn "backend.app.main:app" --host $HostAddress --port $Port --workers $Workers

