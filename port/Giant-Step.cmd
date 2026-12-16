@echo off
setlocal
pushd "%~dp0" || exit /b 1
title MOTHERBOARD 2 - Giant-Step
echo MOTHERBOARD 2   /   Genesis + TurboGrafx-16
echo F3 switches scanlines between soft, strong and off.
echo Follow the trail up through the shack. Climb ropes with W and S.
echo R opens the map. Use E then F to jump to the next objective.
echo After Giant Step, open Keepsakes and press Left to play the melody.
".\boothush.exe" --machine custom --board Phase-Distorter.bhm --images images.json --strict-full --coalesce-polls --ticks 30000000000 --timeout-ms 3600000 --until-us 3300000000 --play-window --scanlines soft --dashboard --dashboard-labels dashboard.json --gamepad --battery pce.cd_work_ram_64k:0:256 --battery-file "Giant-Step.bhs" --overlay genesis.work_ram_64k:48:03 > "Giant-Step-last-run.json"
set "rc=%errorlevel%"
if not "%rc%"=="0" (
  type "Giant-Step-last-run.json"
  echo BootHush stopped with code %rc%. See Giant-Step-last-run.json for details.
  pause
)
popd
exit /b %rc%
