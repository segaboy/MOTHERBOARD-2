@echo off
setlocal
set "HERE=%~dp0"
set "SAVES=%HERE%saves"
if not exist "%SAVES%" mkdir "%SAVES%"
if not exist "%SAVES%\Scaraba.bhs" (
    "%HERE%boothush.exe" --machine custom --board "%HERE%Phase-Distorter.bhm" --images "%HERE%images.json" --dashboard-labels "%HERE%dashboard.json" --scanlines soft --overlay genesis.work_ram_64k:48:21 --save-ram "%SAVES%\Scaraba.bhs"
) else (
    "%HERE%boothush.exe" --machine custom --board "%HERE%Phase-Distorter.bhm" --images "%HERE%images.json" --dashboard-labels "%HERE%dashboard.json" --scanlines soft --save-ram "%SAVES%\Scaraba.bhs"
)
