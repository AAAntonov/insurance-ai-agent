@echo off
setlocal
echo Starting Insurance AI Agent in DEMO mode...
start "Backend" cmd /k "%~dp0start_backend.bat"
timeout /t 3 /nobreak >nul
start "Frontend" cmd /k "%~dp0start_frontend.bat"
echo Backend: http://localhost:8000
echo Frontend: http://localhost:5173
