@echo off
setlocal
pushd "%~dp0" || exit /b 1
title MOTHERBOARD 2 - Onett Arcade, Frank and Mayor Pirkle
echo MOTHERBOARD 2   /   Genesis + TurboGrafx-16
echo F3 switches scanlines between soft, strong and off.
echo Beat the Sharks, defeat Frank and Frankystein Mark II, and get the Shack Key.
echo Your own separate save is created when you exit with Esc.
".\boothush.exe" --machine custom --board Phase-Distorter.bhm --images images.json --strict-full --coalesce-polls --ticks 30000000000 --timeout-ms 3600000 --until-us 3300000000 --play-window --scanlines soft --dashboard --dashboard-labels dashboard.json --gamepad --battery pce.cd_work_ram_64k:0:256 --battery-file "Onett-Arcade.bhs" --overlay genesis.work_ram_64k:48:24 > "Onett-Arcade-last-run.json"
set "rc=%errorlevel%"
if not "%rc%"=="0" (
  type "Onett-Arcade-last-run.json"
  echo BootHush stopped with code %rc%. See Onett-Arcade-last-run.json for details.
  pause
)
popd
exit /b %rc%
