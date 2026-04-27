@echo off
REM Start the Babel IDE. The Flask backend serves both the web UI and API.

cd /d "%~dp0"
if "%PORT%"=="" set PORT=5000

start "Babel IDE Backend" cmd /k python ide\backend_server.py
start http://127.0.0.1:%PORT%/
