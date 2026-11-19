@echo off
rem Registers three Windows tasks that run the price watch every day at 01:00, 06:00 and 11:00,
rem each with up to 10 new deep checks (one Claude five-hour window each; it stops by itself at the limit).
rem You get a notification and the buy list opens when a company joins the buy list.
cd /d "%~dp0"
set "PY="
for /f "delims=" %%p in ('where pythonw 2^>nul') do if not defined PY set "PY=%%p"
if not defined PY for /f "delims=" %%p in ('where python') do if not defined PY set "PY=%%p"
if not defined PY (echo Python not found. & pause & exit /b 1)
rem the old single weekday task, if it exists
schtasks /Delete /TN "Buffett price watch" /F >nul 2>&1
schtasks /Create /F /SC DAILY /ST 01:00 /TN "Buffett price watch 01h" /TR "\"%PY%\" \"%~dp0watch.py\" --notify --deep 10"
schtasks /Create /F /SC DAILY /ST 06:00 /TN "Buffett price watch 06h" /TR "\"%PY%\" \"%~dp0watch.py\" --notify --deep 10"
schtasks /Create /F /SC DAILY /ST 11:00 /TN "Buffett price watch 11h" /TR "\"%PY%\" \"%~dp0watch.py\" --notify --deep 10"
echo.
echo Done: the price watch runs every day at 01:00, 06:00 and 11:00, with up to 10 deep checks each time.
echo To remove them: schtasks /Delete /TN "Buffett price watch 01h" /F   (same for 06h and 11h)
pause
