@echo off
setlocal
pushd "%~dp0" || exit /b 1
title MOTHERBOARD 2 - First-Night
echo MOTHERBOARD 2   /   Genesis + TurboGrafx-16
echo F3 switches scanlines between soft, strong and off.
echo Move with WASD. F confirms. E opens the menu. Press Esc to save and close.
echo R moves you to the current objective. Use F to interact.
".\boothush.exe" --machine custom --board Phase-Distorter.bhm --images images.json --strict-full --coalesce-polls --ticks 30000000000 --timeout-ms 3600000 --until-us 3300000000 --play-window --scanlines soft --dashboard --dashboard-labels dashboard.json --gamepad --battery pce.cd_work_ram_64k:0:256 --battery-file "First-Night.bhs" --overlay genesis.work_ram_64k:48:01 > "First-Night-last-run.json"
set "rc=%errorlevel%"
if not "%rc%"=="0" (
  type "First-Night-last-run.json"
  echo BootHush stopped with code %rc%. See First-Night-last-run.json for details.
  pause
)
popd
exit /b %rc%
