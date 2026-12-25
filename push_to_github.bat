@echo off
setlocal enabledelayedexpansion
title NIRMAANOPS - Push to GitHub

set "REPO_URL=https://github.com/arifshekh291172-web/NIRMAANOPS.git"
set "PROJECT_DIR=%~dp0"
if "%PROJECT_DIR:~-1%"=="\" set "PROJECT_DIR=%PROJECT_DIR:~0,-1%"

echo ============================================================
echo   NIRMAANOPS - Safe Upload to GitHub
echo   Target: %REPO_URL%
echo   Folder: %PROJECT_DIR%
echo ============================================================
echo.

where git >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Git is not installed or not in PATH.
    pause
    exit /b 1
)

cd /d "%PROJECT_DIR%"
if errorlevel 1 (
    echo [ERROR] Could not open project directory.
    pause
    exit /b 1
)

if not exist ".gitignore" (
    echo [ERROR] .gitignore missing! Aborting to prevent leaking secrets or node_modules.
    pause
    exit /b 1
)

if not exist ".git" (
    echo [1/5] Initializing git repository...
    git init
    if errorlevel 1 (
        pause
        exit /b 1
    )
) else (
    echo [1/5] Git repository already initialized.
)

git branch -M main

echo [2/5] Configuring remote origin...
git remote get-url origin >nul 2>nul
if errorlevel 1 (
    git remote add origin "%REPO_URL%"
) else (
    git remote set-url origin "%REPO_URL%"
)

echo [3/5] Staging project files (respecting .gitignore)...
git add -A

:: Safety check: block accidental staging of .env or local database files (.env.example is allowed)
git diff --cached --name-only | findstr /R /I "\.env$ \.db$ \.db-wal$ \.db-shm$ \.sqlite$ \.sqlite3$" >nul 2>nul
if not errorlevel 1 (
    echo.
    echo [SECURITY ABORT] A .env or database file is staged! Unstaging all...
    git reset
    echo Please verify .gitignore before pushing.
    pause
    exit /b 1
)

echo.
echo [4/5] Files ready to commit:
git status --short
echo.
set /p CONFIRM="Proceed with commit and push to main? (Y/N): "
if /I not "%CONFIRM%"=="Y" (
    echo Cancelled by user.
    pause
    exit /b 0
)

git diff --cached --quiet
if errorlevel 1 (
    git commit -m "feat: NIRMAANOPS enterprise construction ops platform with Gemini AI"
    if errorlevel 1 (
        echo [ERROR] Commit failed. If git asks for user.name/email, configure:
        echo   git config --global user.name "Your Name"
        echo   git config --global user.email "your@email.com"
        pause
        exit /b 1
    )
) else (
    echo [INFO] No new staged changes to commit; pushing existing commits.
)

echo.
echo [5/5] Pushing to %REPO_URL% (main)...
git push -u origin main
if errorlevel 1 (
    echo.
    echo [ERROR] Push failed. Check GitHub login / repo permissions, or if remote
    echo already has commits (e.g. README), pull with:
    echo   git pull --rebase origin main
    echo then run this script again.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo   SUCCESS! Uploaded to https://github.com/arifshekh291172-web/NIRMAANOPS
echo ============================================================
pause
endlocal
