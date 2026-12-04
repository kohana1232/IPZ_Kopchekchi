@echo off
cd /d "%~dp0"
start "Dormitory server" cmd /k py -3 server.py
timeout /t 2 /nobreak >nul
py -3 client.py
