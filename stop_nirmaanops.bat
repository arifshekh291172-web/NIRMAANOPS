@echo off
setlocal enabledelayedexpansion
title NIRMAANOPS Stopper

echo ============================================================
echo   NIRMAANOPS - Stopping Backend ^& Frontend Services
echo ============================================================
echo.

call :StopPort 8000 "Backend (FastAPI)"
call :StopPort 3000 "Frontend (Next.js)"

:: Clean up titled terminal windows if still open
taskkill /FI "WINDOWTITLE eq NIRMAANOPS-Backend*" /T /F >nul 2>nul
taskkill /FI "WINDOWTITLE eq NIRMAANOPS-Frontend*" /T /F >nul 2>nul

echo.
echo ============================================================
echo   Done! All NIRMAANOPS services on ports 8000 ^& 3000 stopped.
echo ============================================================
timeout /t 3 /nobreak >nul
endlocal
exit /b 0

:StopPort
set "PORT=%~1"
set "LABEL=%~2"
set "FOUND=0"
for /f "tokens=5" %%P in ('netstat -ano ^| findstr /R /C:":%PORT% .*LISTENING"') do (
    if not "%%P"=="0" (
        echo Stopping %LABEL% on port %PORT% ^(PID %%P^)...
        taskkill /PID %%P /T /F >nul 2>nul
        set "FOUND=1"
    )
)
if "!FOUND!"=="0" (
    echo [INFO] %LABEL% is not running on port %PORT%.
)
exit /b 0
