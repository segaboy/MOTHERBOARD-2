@echo off
setlocal
pushd "%~dp0" || exit /b 1
title MOTHERBOARD 2 - Battle-Viewer
echo MOTHERBOARD 2   /   Genesis + TurboGrafx-16
echo F3 switches scanlines between soft, strong and off.
echo Left and Right change encounters. F shows or hides the enemy.
echo Up compares 15-bit source and 18-bit enhanced sprites.
echo R compares original and 60 Hz color and motion. E shows controls.
echo Moving patterns and shifting colors. Press Esc to exit.
".\boothush.exe" --machine custom --board Phase-Distorter.bhm --images images.json --strict-full --coalesce-polls --ticks 30000000000 --timeout-ms 3600000 --until-us 3300000000 --play-window --scanlines soft --dashboard --dashboard-labels dashboard.json --gamepad --overlay genesis.work_ram_64k:48:04 > "Battle-Viewer-last-run.json"
set "rc=%errorlevel%"
if not "%rc%"=="0" (
  type "Battle-Viewer-last-run.json"
  echo BootHush stopped with code %rc%. See Battle-Viewer-last-run.json for details.
  pause
)
popd
exit /b %rc%
