@echo off
title CoinDCX AutoBot

echo.
echo  ============================================
echo   CoinDCX AutoBot
echo  ============================================
echo.

taskkill /F /IM python.exe >nul 2>&1
timeout /t 1 /nobreak >nul

echo  Starting bot...
cd /d "%~dp0"
python -X utf8 main.py

pause
