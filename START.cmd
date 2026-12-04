@echo off
cd /d "%~dp0"
where dotnet >nul 2>&1 || (echo Install .NET 8 SDK first.& pause & exit /b 1)
dotnet build Dormitory.sln || (pause & exit /b 1)
start "Dormitory server" cmd /k dotnet run --no-build --project Dormitory.Server -- "%~dp0Database\dormitory.db"
timeout /t 3 /nobreak >nul
dotnet run --no-build --project Dormitory.Client
