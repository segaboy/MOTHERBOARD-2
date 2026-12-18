@echo off
setlocal
pushd "%~dp0" || exit /b 1
title MOTHERBOARD 2 - Winters, Dalaam, Prince Poo and Magnet Hill
echo MOTHERBOARD 2   /   Genesis + TurboGrafx-16
echo F3 switches scanlines between soft, strong and off.
echo Record Rainy Circle #4, recruit Prince Poo in Dalaam and clear Magnet Hill #5.
echo Your own separate save is created when you exit with Esc.
".\boothush.exe" --machine custom --board Phase-Distorter.bhm --images images.json --strict-full --coalesce-polls --ticks 30000000000 --timeout-ms 3600000 --until-us 3300000000 --play-window --scanlines soft --dashboard --dashboard-labels dashboard.json --gamepad --battery pce.cd_work_ram_64k:0:256 --battery-file "Dalaam.bhs" --overlay genesis.work_ram_64k:48:20 > "Dalaam-last-run.json"
set "rc=%errorlevel%"
if not "%rc%"=="0" (
  type "Dalaam-last-run.json"
  echo BootHush stopped with code %rc%. See Dalaam-last-run.json for details.
  pause
)
popd
exit /b %rc%
