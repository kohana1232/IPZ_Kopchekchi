@echo off
cd /d "%~dp0"
dotnet run --project Dormitory.Client -- --preview
pause
