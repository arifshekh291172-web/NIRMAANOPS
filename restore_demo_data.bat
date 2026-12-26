@echo off
setlocal enabledelayedexpansion
title NIRMAANOPS - Restore Full Demo Data

set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
set "BACKEND_DIR=%ROOT%\backend"

echo ============================================================
echo   NIRMAANOPS - Restoring All Projects, Sites ^& Demo Data
echo   (5 projects, 8 sites, 100 workers, 12 skills, stock, finance)
echo ============================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python not found in PATH.
    pause
    exit /b 1
)

echo [1/3] Stopping running backend on port 8000 (releases DB lock)...
for /f "tokens=5" %%P in ('netstat -ano ^| findstr /R /C:":8000 .*LISTENING"') do (
    if not "%%P"=="0" (
        taskkill /PID %%P /T /F >nul 2>nul
    )
)
timeout /t 2 /nobreak >nul

echo [2/3] Resetting ^& seeding full database...
pushd "%BACKEND_DIR%"
python -m app.seed.demo_data --reset
if errorlevel 1 (
    echo.
    echo [ERROR] Database restore failed! Check error output above.
    popd
    pause
    exit /b 1
)
popd

echo.
echo [3/3] Restarting backend on port 8000...
start "NIRMAANOPS-Backend" /D "%BACKEND_DIR%" cmd /k "python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

echo.
echo ============================================================
echo   RESTORE COMPLETE!
echo   - 5 Projects, 8 Sites, 100 Workers, 12 Skills
echo   - 28-day Attendance, Materials, POs, 12 Machines
echo   - Budgets, Expenses, Payments, Funding, Approvals
echo.
echo   IMPORTANT: Browser me Log Out karke dubara Log In karo!
echo   Email    : director@nirmaanops.demo
echo   Password : Nirmaan@2026
echo ============================================================
pause
endlocal
