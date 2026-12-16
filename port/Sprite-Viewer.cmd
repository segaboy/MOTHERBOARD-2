@echo off
setlocal
pushd "%~dp0" || exit /b 1
title MOTHERBOARD 2 - Sprite-Viewer
echo MOTHERBOARD 2   /   Genesis + TurboGrafx-16
echo F3 switches scanlines between soft, strong and off.
echo Left and Right change sprites. F changes the background. Esc exits.
".\boothush.exe" --machine custom --board Phase-Distorter.bhm --images images.json --strict-full --coalesce-polls --ticks 30000000000 --timeout-ms 3600000 --until-us 3300000000 --play-window --scanlines soft --dashboard --dashboard-labels dashboard.json --gamepad --overlay genesis.work_ram_64k:48:05 > "Sprite-Viewer-last-run.json"
set "rc=%errorlevel%"
if not "%rc%"=="0" (
  type "Sprite-Viewer-last-run.json"
  echo BootHush stopped with code %rc%. See Sprite-Viewer-last-run.json for details.
  pause
)
popd
exit /b %rc%
