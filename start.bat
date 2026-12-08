@echo off
REM  DOUBLE-CLICK THIS. It is the whole of what you have to remember.
REM
REM  It exists because a .ps1 cannot reliably be double-clicked on Windows: the default
REM  execution policy refuses unsigned scripts, so `update_and_run.ps1` either opens in
REM  Notepad or dies with a policy error -- neither of which looks like "the app did not
REM  start". This passes -ExecutionPolicy Bypass for this one run only; it changes nothing
REM  about the machine's policy.
REM
REM  Arguments pass straight through, so all of these work:
REM      start.bat              the web app, on this machine only
REM      start.bat -Lan         also reachable from your phone on the same wifi (no login!)
REM      start.bat -Streamlit   the old interface
REM      start.bat -NoBrowser   do not open a browser

setlocal
cd /d "%~dp0"

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0update_and_run.ps1" %*

REM  The window stays open on the way out. Without this, a failure before the server starts
REM  closes the console instantly and takes its own error message with it -- which is the
REM  single most common way a double-clicked script "does nothing".
echo.
echo  --- stopped ---
pause
