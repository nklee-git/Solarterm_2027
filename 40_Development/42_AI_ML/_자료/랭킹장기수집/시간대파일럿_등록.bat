@echo off
chcp 65001 >nul
rem Registers one-time tasks for the time-slot pilot: 2026-10-30 (Thu) and 2026-11-01 (Sat),
rem slots 06:00 09:00 12:00 15:00 18:00 21:00 23:30. The PC must be on and signed in.
rem Remove all: for /f %%t in ('schtasks /query /fo csv /nh ^| findstr /i "Solarterm-Pilot"') do schtasks /delete /tn %%~t /f
set "DIR=%~dp0"
for %%D in (2026/10/30 2026/11/01) do (
  for %%T in (06:00 09:00 12:00 15:00 18:00 21:00 23:30) do (
    call :reg %%D %%T
  )
)
echo.
schtasks /query /fo table /nh | findstr /i "Solarterm-Pilot"
pause
goto :eof

:reg
set "D=%1"
set "T=%2"
set "TN=Solarterm-Pilot-%D:/=%-%T::=%"
set "SL=s%T::=%"
schtasks /create /tn "%TN%" /sc once /sd %D% /st %T% /f /tr "\"%DIR%run_slot.bat\" %SL%"
goto :eof
