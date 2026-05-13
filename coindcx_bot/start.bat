@echo off
title CoinDCX Signal Scanner

echo.
echo  Stopping any running instances...
taskkill /F /IM python.exe >nul 2>&1
timeout /t 2 /nobreak >nul

echo  Starting CoinDCX Signal Scanner...
echo.
cd /d "%~dp0"
python main.py

pause
