@echo off
setlocal
pushd "%~dp0" || exit /b 1
title MOTHERBOARD 2 - Scaraba, Deep Darkness and Pink Cloud
echo MOTHERBOARD 2   /   Genesis + TurboGrafx-16
echo F3 switches scanlines between soft, strong and off.
echo Sail past Kraken, defeat Master Barf, cure the Tenda and record Pink Cloud #6.
echo Your own separate save is created when you exit with Esc.
".\boothush.exe" --machine custom --board Phase-Distorter.bhm --images images.json --strict-full --coalesce-polls --ticks 30000000000 --timeout-ms 3600000 --until-us 3300000000 --play-window --scanlines soft --dashboard --dashboard-labels dashboard.json --gamepad --battery pce.cd_work_ram_64k:0:256 --battery-file "Scaraba.bhs" --overlay genesis.work_ram_64k:48:21 > "Scaraba-last-run.json"
set "rc=%errorlevel%"
if not "%rc%"=="0" (
  type "Scaraba-last-run.json"
  echo BootHush stopped with code %rc%. See Scaraba-last-run.json for details.
  pause
)
popd
exit /b %rc%
