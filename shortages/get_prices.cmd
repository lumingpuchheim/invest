@echo off
rem Downloads the US producer prices for the shortage test. Takes a few minutes.
cd /d "%~dp0"
title Downloading US producer prices
python get_prices.py
echo.
pause
