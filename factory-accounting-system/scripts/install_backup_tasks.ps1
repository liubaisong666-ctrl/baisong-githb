param(
  [string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path,
  [string]$DatabaseUrl,
  [string]$UploadDir,
  [string]$PgDumpPath = "C:\Program Files\PostgreSQL\16\bin\pg_dump.exe",
  [string]$DbBackupRoot = "C:\backups\soy_inventory\db",
  [string]$UploadsBackupRoot = "C:\backups\soy_inventory\uploads",
  [int]$RetentionDays = 30,
  [string]$DbBackupTime = "02:00",
  [string]$UploadsBackupTime = "02:20"
)

$ErrorActionPreference = "Stop"

if (-not $DatabaseUrl) {
  throw "DatabaseUrl is required."
}

if (-not $UploadDir) {
  $UploadDir = Join-Path $ProjectRoot "data\uploads"
}

$dbScript = Join-Path $ProjectRoot "scripts\backup_postgres.ps1"
$uploadsScript = Join-Path $ProjectRoot "scripts\backup_uploads.ps1"

$dbAction = "powershell.exe -ExecutionPolicy Bypass -File `"$dbScript`" -DatabaseUrl `"$DatabaseUrl`" -PgDumpPath `"$PgDumpPath`" -BackupRoot `"$DbBackupRoot`" -RetentionDays $RetentionDays"
$uploadsAction = "powershell.exe -ExecutionPolicy Bypass -File `"$uploadsScript`" -UploadDir `"$UploadDir`" -BackupRoot `"$UploadsBackupRoot`" -RetentionDays $RetentionDays"

schtasks /Create /TN "FactoryApp PostgreSQL Backup" /TR $dbAction /SC DAILY /ST $DbBackupTime /F
if ($LASTEXITCODE -ne 0) {
  throw "Failed to create PostgreSQL backup scheduled task."
}

schtasks /Create /TN "FactoryApp Uploads Backup" /TR $uploadsAction /SC DAILY /ST $UploadsBackupTime /F
if ($LASTEXITCODE -ne 0) {
  throw "Failed to create uploads backup scheduled task."
}

Write-Output "Scheduled backup tasks created."

