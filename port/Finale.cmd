@echo off
setlocal
set "HERE=%~dp0"
set "SAVES=%HERE%saves"
if not exist "%SAVES%" mkdir "%SAVES%"
if not exist "%SAVES%\Finale.bhs" (
    "%HERE%boothush.exe" --machine custom --board "%HERE%Phase-Distorter.bhm" --images "%HERE%images.json" --dashboard-labels "%HERE%dashboard.json" --scanlines soft --overlay genesis.work_ram_64k:48:23 --save-ram "%SAVES%\Finale.bhs"
) else (
    "%HERE%boothush.exe" --machine custom --board "%HERE%Phase-Distorter.bhm" --images "%HERE%images.json" --dashboard-labels "%HERE%dashboard.json" --scanlines soft --save-ram "%SAVES%\Finale.bhs"
)
