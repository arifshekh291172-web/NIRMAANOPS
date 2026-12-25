@echo off
setlocal enabledelayedexpansion
title NIRMAANOPS Launcher

set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
set "BACKEND_DIR=%ROOT%\backend"
set "FRONTEND_DIR=%ROOT%\frontend"
set "MODE=prod"
if /I "%~1"=="--dev" set "MODE=dev"

echo ============================================================
echo   NIRMAANOPS - Starting Backend ^& Frontend Services
echo ============================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python not found in PATH. Please install Python 3.11+ first.
    pause
    exit /b 1
)

where npm.cmd >nul 2>nul
if errorlevel 1 (
    echo [ERROR] npm.cmd not found in PATH. Please install Node.js first.
    pause
    exit /b 1
)

:: 1. Start Backend (Port 8000)
netstat -ano | findstr /R /C:":8000 .*LISTENING" >nul 2>nul
if errorlevel 1 (
    echo [1/2] Initializing database ^& starting FastAPI backend on port 8000...
    pushd "%BACKEND_DIR%"
    python -m alembic upgrade head
    if errorlevel 1 (
        echo [WARN] Alembic upgrade reported an issue; continuing with app startup.
    )
    python -m app.seed.demo_data --if-empty
    popd
    start "NIRMAANOPS-Backend" /D "%BACKEND_DIR%" cmd /k "python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
) else (
    echo [1/2] Backend is already running on port 8000. Skipping duplicate launch.
)

:: 2. Start Frontend (Port 3000)
netstat -ano | findstr /R /C:":3000 .*LISTENING" >nul 2>nul
if errorlevel 1 (
    if /I "%MODE%"=="dev" (
        echo [2/2] Starting Next.js frontend ^(dev mode^) on port 3000...
        start "NIRMAANOPS-Frontend" /D "%FRONTEND_DIR%" cmd /k "npm.cmd run dev -- -p 3000 -H 127.0.0.1"
    ) else if exist "%FRONTEND_DIR%\.next\BUILD_ID" (
        echo [2/2] Starting Next.js frontend ^(production build^) on port 3000...
        start "NIRMAANOPS-Frontend" /D "%FRONTEND_DIR%" cmd /k "npm.cmd run start -- -p 3000 -H 127.0.0.1"
    ) else (
        echo [2/2] No production build found; starting Next.js frontend ^(dev mode^) on port 3000...
        start "NIRMAANOPS-Frontend" /D "%FRONTEND_DIR%" cmd /k "npm.cmd run dev -- -p 3000 -H 127.0.0.1"
    )
) else (
    echo [2/2] Frontend is already running on port 3000. Skipping duplicate launch.
)

echo.
echo Waiting for servers to initialize...
timeout /t 5 /nobreak >nul

echo.
echo ============================================================
echo   NIRMAANOPS is Ready!
echo   Frontend : http://127.0.0.1:3000
echo   API Docs : http://127.0.0.1:8000/docs
echo   Health   : http://127.0.0.1:8000/api/v1/health
echo.
echo   Demo Login (Director) : director@nirmaanops.demo
echo   Demo Password         : Nirmaan@2026
echo.
echo   To stop both services, run stop_nirmaanops.bat
echo ============================================================

start "" "http://127.0.0.1:3000"
endlocal
