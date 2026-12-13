@echo off
rem Time-slot pilot job: %1 = slot name (e.g. s0900). Captures the 4 automatic screens, then rebuilds ranks.csv.
cd /d "%~dp0"
C:\Users\nklee\anaconda3\python.exe capture.py C1 C2 C5 C6 --slot %1
C:\Users\nklee\anaconda3\python.exe build_csv.py
