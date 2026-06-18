param(
  [string]$UploadDir = $env:UPLOAD_DIR,
  [string]$BackupRoot = "C:\backups\soy_inventory\uploads",
  [int]$RetentionDays = 30
)

if (-not $UploadDir) {
  $UploadDir = Join-Path (Resolve-Path ".") "data\uploads"
}

if (-not (Test-Path -LiteralPath $UploadDir)) {
  throw "Upload directory does not exist: $UploadDir"
}

New-Item -ItemType Directory -Force -Path $BackupRoot | Out-Null

$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$target = Join-Path $BackupRoot "uploads_$timestamp.zip"

$items = Get-ChildItem -LiteralPath $UploadDir -Force
if ($items.Count -gt 0) {
  Compress-Archive -Path (Join-Path $UploadDir "*") -DestinationPath $target -Force
} else {
  Compress-Archive -Path $UploadDir -DestinationPath $target -Force
}

Get-ChildItem -Path $BackupRoot -Filter "*.zip" |
  Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-$RetentionDays) } |
  Remove-Item -Force

Write-Output "Uploads backup created: $target"
