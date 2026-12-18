@echo off
setlocal
cd /d "%~dp0"
set "BIN=%~dp0boothush.exe"
if not exist "%BIN%" (
  echo Missing boothush.exe beside this launcher.
  pause
  exit /b 1
)
"%BIN%" --machine custom --strict-full --board "%~dp0Phase-Distorter.bhm" --images "%~dp0images.json" --dashboard-labels "%~dp0dashboard.json" --battery "%~dp0Saturn-Valley.bhs" --overlay genesis.work_ram_64k:48:1e --scanlines soft --window --fps 60 --title "MOTHERBOARD 2 | Saturn Valley & Master Belch" --ticks 0 --timeout-ms 3600000 --until-us 3300000000
if errorlevel 1 (
  echo.
  echo Launch failed with exit code %ERRORLEVEL%.
  pause
)
