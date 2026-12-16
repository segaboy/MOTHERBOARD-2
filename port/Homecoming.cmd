@echo off
setlocal
pushd "%~dp0" || exit /b 1
title MOTHERBOARD 2 - Homecoming
echo MOTHERBOARD 2   /   Genesis + TurboGrafx-16
echo F3 switches scanlines between soft, strong and off.
echo Move with WASD. F confirms. E opens the menu. Press Esc to save and close.
echo R jumps to the objective. Talk to the father, then Buzz Buzz with F.
echo Use arrows and F for choices. R opens the Town Map once borrowed.
".\boothush.exe" --machine custom --board Phase-Distorter.bhm --images images.json --strict-full --coalesce-polls --ticks 30000000000 --timeout-ms 3600000 --until-us 3300000000 --play-window --scanlines soft --dashboard --dashboard-labels dashboard.json --gamepad --battery pce.cd_work_ram_64k:0:256 --battery-file "Homecoming.bhs" --overlay genesis.work_ram_64k:48:02 > "Homecoming-last-run.json"
set "rc=%errorlevel%"
if not "%rc%"=="0" (
  type "Homecoming-last-run.json"
  echo BootHush stopped with code %rc%. See Homecoming-last-run.json for details.
  pause
)
popd
exit /b %rc%
