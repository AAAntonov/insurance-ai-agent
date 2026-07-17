@echo off
setlocal
cd /d "%~dp0backend"
python -m pytest tests -q
if errorlevel 1 exit /b 1
