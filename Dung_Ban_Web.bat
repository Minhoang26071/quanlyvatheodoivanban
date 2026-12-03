@echo off
chcp 65001 >nul
title Dung Ban Web - Le Minh Hoang
echo Dang tat tien trinh Web Server quan ly van ban (Port 5000)...
for /f "tokens=5" %%a in ('netstat -aon 2^>nul ^| findstr ":5000" ^| findstr "LISTENING"') do (
    taskkill /f /pid %%a >nul 2>&1
)
echo.
echo Đã tắt hoàn tất Web Server!
timeout /t 2 >nul
exit /b 0
