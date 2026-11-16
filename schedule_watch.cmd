@echo off
rem Registers a Windows task that runs the price watch every weekday morning at 08:40.
rem It shows a notification and opens the page when a company drops below its buy price.
cd /d "%~dp0"
set "PY="
for /f "delims=" %%p in ('where pythonw 2^>nul') do if not defined PY set "PY=%%p"
if not defined PY for /f "delims=" %%p in ('where python') do if not defined PY set "PY=%%p"
if not defined PY (echo Python not found. & pause & exit /b 1)
schtasks /Create /F /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 08:40 /TN "Buffett price watch" /TR "\"%PY%\" \"%~dp0watch.py\" --notify"
echo.
echo Done: the price watch runs every weekday at 08:40.
echo To remove it: schtasks /Delete /TN "Buffett price watch" /F
pause
