@echo off
REM Start the Unilingua IDE. The Flask backend serves both the web UI and API.

cd /d "%~dp0"
if "%PORT%"=="" set PORT=5000

start "Unilingua IDE Backend" cmd /k python ide\backend_server.py
start http://127.0.0.1:%PORT%/
