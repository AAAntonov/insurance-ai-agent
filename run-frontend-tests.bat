@echo off
setlocal
cd /d "%~dp0frontend"
if not exist node_modules (
  echo node_modules not found. Run: npm install
  exit /b 1
)
call npm test
if errorlevel 1 exit /b 1
