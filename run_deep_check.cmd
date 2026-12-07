@echo off
rem Runs the price watch with 20 new deep checks, in this window (not in the background).
rem Change the number below for more or fewer checks.
cd /d "%~dp0"
title Deep check - 20 companies
python watch.py --deep 20
echo.
echo Finished. Lists: screens\passed.html and screens\buy_list.html
pause
