@echo off
REM ============================================================
REM  M07 - Live Coding, on its own.
REM
REM  This module's services only (PORTS.txt: API 8107, web 5207).
REM  Without Docker's sandbox image no code is run. On your own machine only, SANDBOX=local
REM  in .env runs Python unsandboxed.
REM  The backend's venv is Python 3.12.
REM
REM  Usage:  start_coding.bat          launch M07
REM          start_coding.bat -Check   verify prerequisites only
REM ============================================================

cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\launch.ps1" -Only m07 -Title "M07 - Live Coding" %*
