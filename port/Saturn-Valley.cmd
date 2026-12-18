@echo off
setlocal
pushd "%~dp0" || exit /b 1
title MOTHERBOARD 2 - Saturn Valley and Milky Well
echo MOTHERBOARD 2   /   Genesis + TurboGrafx-16
echo F3 switches scanlines between soft, strong and off.
echo Recruit Jeff, feed Master Belch Fly Honey and record Milky Well melody #3.
echo Your own separate save is created when you exit with Esc.
".\boothush.exe" --machine custom --board Phase-Distorter.bhm --images images.json --strict-full --coalesce-polls --ticks 30000000000 --timeout-ms 3600000 --until-us 3300000000 --play-window --scanlines soft --dashboard --dashboard-labels dashboard.json --gamepad --battery pce.cd_work_ram_64k:0:256 --battery-file "Saturn-Valley.bhs" --overlay genesis.work_ram_64k:48:1e > "Saturn-Valley-last-run.json"
set "rc=%errorlevel%"
if not "%rc%"=="0" (
  type "Saturn-Valley-last-run.json"
  echo BootHush stopped with code %rc%. See Saturn-Valley-last-run.json for details.
  pause
)
popd
exit /b %rc%
