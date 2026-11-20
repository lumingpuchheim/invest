@echo off
rem Removes the scheduled price-watch runs (01:00, 06:00, 11:00 and the old 08:40 one).
for %%n in ("Buffett price watch 01h" "Buffett price watch 06h" "Buffett price watch 11h" "Buffett price watch") do (
  schtasks /Delete /TN %%n /F >nul 2>&1 && echo Removed %%~n
)
echo.
echo Done. No scheduled runs left. You can still run: python watch.py
pause
