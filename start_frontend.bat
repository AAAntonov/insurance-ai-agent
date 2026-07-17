@echo off
setlocal
cd /d "%~dp0frontend"
if not exist node_modules (
  echo Run: npm install
  exit /b 1
)
call npm run dev
