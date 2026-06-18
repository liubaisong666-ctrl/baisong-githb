param(
  [string]$DatabaseUrl = $env:DATABASE_URL,
  [string]$PgDumpPath = "pg_dump",
  [string]$BackupRoot = "C:\backups\soy_inventory\db",
  [int]$RetentionDays = 30
)

if (-not $DatabaseUrl) {
  throw "DATABASE_URL is required. Pass -DatabaseUrl or set the environment variable."
}

New-Item -ItemType Directory -Force -Path $BackupRoot | Out-Null

$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$target = Join-Path $BackupRoot "soy_inventory_$timestamp.dump"

& $PgDumpPath --format=custom --file="$target" "$DatabaseUrl"
if ($LASTEXITCODE -ne 0) {
  throw "pg_dump failed with exit code $LASTEXITCODE"
}

Get-ChildItem -Path $BackupRoot -Filter "*.dump" |
  Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-$RetentionDays) } |
  Remove-Item -Force

Write-Output "Database backup created: $target"
