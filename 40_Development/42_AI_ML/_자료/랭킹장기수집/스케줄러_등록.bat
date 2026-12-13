@echo off
chcp 65001 >nul
rem Registers a daily 00:05 task that runs run_daily.bat. Double-click to run.
rem Remove: schtasks /delete /tn "Solarterm-RankCapture" /f
set "DIR=%~dp0"
schtasks /create /tn "Solarterm-RankCapture" /sc daily /st 00:05 /f /tr "\"%DIR%run_daily.bat\""
echo.
schtasks /query /tn "Solarterm-RankCapture"
pause
