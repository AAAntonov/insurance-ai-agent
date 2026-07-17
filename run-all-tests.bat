@echo off
setlocal
call "%~dp0run-backend-tests.bat"
if errorlevel 1 exit /b 1
call "%~dp0run-frontend-tests.bat"
if errorlevel 1 exit /b 1
