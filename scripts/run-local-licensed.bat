@echo off
REM Runs the Release build with licensing pointed at a local NebulaLicensingServer.
REM Start that server first (see NebulaLicensingServer docs/LOCAL_SETUP.md).
REM Release builds ignore appsettings.Development.json, so the URL is passed here
REM and the shipped appsettings.json keeps Licensing:BaseUrl empty.
set Licensing__BaseUrl=http://localhost:5244
cd /d "%~dp0..\bin\Release\net10.0-windows\win-x64"
start "" NebulaServer.exe %*
