@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "APP_TITLE=Steam Manifest Tool  Manager"
title %APP_TITLE%

echo ========================================================
echo   %APP_TITLE%
echo ========================================================
echo.
echo [*] Lancement de RyuuManifestToolV2.exe...
start "" "%~dp0RyuuManifestToolV2.exe"
exit /b 0
