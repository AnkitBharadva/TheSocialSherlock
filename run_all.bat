@echo off
title Trinetra OSINT Platform // Unified Launcher
chcp 65001 >nul
cls

echo =============================================================================
echo   TRINETRA // UNIFIED REAL-TIME OSINT & TREND INTELLIGENCE PLATFORM
echo =============================================================================

:: Check if Conda tri environment python exists
if exist "D:\anaconda3\envs\tri\python.exe" (
    set "PY_EXE=D:\anaconda3\envs\tri\python.exe"
) else (
    set "PY_EXE=python"
)

echo [*] Starting all platform services via %PY_EXE%...
"%PY_EXE%" "%~dp0run_all.py"

pause
