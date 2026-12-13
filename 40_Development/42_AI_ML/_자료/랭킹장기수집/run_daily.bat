@echo off
rem Daily job: capture the 4 automatic ranking screens, then build ranks.csv.
cd /d "%~dp0"
C:\Users\nklee\anaconda3\python.exe capture.py C1 C2 C5 C6
C:\Users\nklee\anaconda3\python.exe build_csv.py
