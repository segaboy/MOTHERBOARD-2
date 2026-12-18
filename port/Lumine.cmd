@echo off
setlocal
pushd "%~dp0" || exit /b 1
title MOTHERBOARD 2 - Lumine Hall, Lost Underworld and Fire Spring
echo MOTHERBOARD 2   /   Genesis + TurboGrafx-16
echo F3 switches scanlines between soft, strong and off.
echo Defeat Electro Specter and Carbon Dog to complete all 8 Sound Stone melodies.
echo Your own separate save is created when you exit with Esc.
".\boothush.exe" --machine custom --board Phase-Distorter.bhm --images images.json --strict-full --coalesce-polls --ticks 30000000000 --timeout-ms 3600000 --until-us 3300000000 --play-window --scanlines soft --dashboard --dashboard-labels dashboard.json --gamepad --battery pce.cd_work_ram_64k:0:256 --battery-file "Lumine.bhs" --overlay genesis.work_ram_64k:48:22 > "Lumine-last-run.json"
set "rc=%errorlevel%"
if not "%rc%"=="0" (
  type "Lumine-last-run.json"
  echo BootHush stopped with code %rc%. See Lumine-last-run.json for details.
  pause
)
popd
exit /b %rc%
