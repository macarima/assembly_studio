@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONHOME=
set PYTHONPATH=
set PYTHONDONTWRITEBYTECODE=1
runtime\python.exe app\main.py
echo.
echo exit code: %errorlevel%
pause
