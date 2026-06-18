@echo off
setlocal
set "PACKAGE_DIR=%~dp0"
set "INSTALLER=%PACKAGE_DIR%scripts\install_cloud_update.ps1"

if not exist "%INSTALLER%" (
  echo Cloud update failed.
  echo Missing installer: "%INSTALLER%"
  echo Please extract the full zip package before running this file.
  pause
  exit /b 1
)

cd /d "%PACKAGE_DIR%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; & '%INSTALLER%'"
if errorlevel 1 (
  echo.
  echo Cloud update failed. Check the error above.
  pause
  exit /b 1
)

echo.
echo Cloud update finished successfully.
pause
