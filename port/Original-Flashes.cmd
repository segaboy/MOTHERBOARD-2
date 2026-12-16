@echo off
setlocal
pushd "%~dp0" || exit /b 1
title MOTHERBOARD 2 - Opening
echo MOTHERBOARD 2   /   Genesis + TurboGrafx-16
echo F3 switches scanlines between soft, strong and off.
echo Move with WASD. F confirms. E opens the menu. Press Esc to save and close.
echo Original lighting includes intense, rapid flashes. E is Start. F selects. Space cancels. R accepts a default name.
echo Close this window and use Play.cmd for reduced flashing.
pause
".\boothush.exe" --machine custom --board Phase-Distorter.bhm --images images.json --strict-full --coalesce-polls --ticks 30000000000 --timeout-ms 3600000 --until-us 3300000000 --play-window --scanlines soft --dashboard --dashboard-labels dashboard.json --gamepad --battery pce.cd_work_ram_64k:0:2048 --overlay genesis.work_ram_64k:49:02 --battery-file "Opening.bhs" > "Opening-last-run.json"
set "rc=%errorlevel%"
if not "%rc%"=="0" (
  type "Opening-last-run.json"
  echo BootHush stopped with code %rc%. See Opening-last-run.json for details.
  pause
)
popd
exit /b %rc%
