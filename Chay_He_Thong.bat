@echo off
chcp 65001 >nul
set "PYTHONIOENCODING=utf-8"
setlocal enabledelayedexpansion
pushd "%~dp0"
title He Thong Quan Ly Va Theo Doi Van Ban - Le Minh Hoang

:MENU
cls
echo ======================================================================
echo    HỆ THỐNG QUẢN LÝ VÀ THEO DÕI VĂN BẢN - LÊ MINH HOÀNG
echo    Phiên bản Hợp nhất: Cổng Web VBDH + Quản lý File Nội bộ
echo    6 Tab: Tra cứu văn bản, Quản lý văn bản, Thẩm định, Nhắc việc, Văn bản QPPL, Cài đặt
echo    Khởi chạy mượt mà - Ẩn 100%% màn hình đen CMD
echo ======================================================================
echo.
echo    [1] Khởi chạy Bản Web (Quản lý và theo dõi văn bản - http://localhost:5000)
echo    [2] Khởi chạy App Desktop (Giao diện ứng dụng hoàn chỉnh - Không hiện CMD)
echo    [3] Khởi chạy CẢ HAI cùng lúc (Desktop App + Web Server)
echo    [4] Tắt Web Server (Giải phóng cổng 5000)
echo    [5] Cài đặt môi trường Offline (Chạy 1 lần khi copy sang máy tính mới)
echo    [6] Chạy Tiến trình Đồng bộ Cào Ngầm (CLI Background Sync)
echo    [7] Tạo / Khôi phục Lối tắt trên Desktop (Ẩn CMD, Biểu tượng chuẩn)
echo    [0] Thoát
echo.
echo ======================================================================
set /p opt="Nhập lựa chọn của bạn (0 - 7): "

if "%opt%"=="1" (
    if exist "%~dp0scripts\Chay_Ban_Web.vbs" (
        start "" wscript.exe "%~dp0scripts\Chay_Ban_Web.vbs"
    ) else (
        call "%~dp0Chay_Ban_Web.bat"
    )
    popd
    exit /b 0
)
if "%opt%"=="2" (
    if exist "%~dp0scripts\Chay_Phan_Mem.vbs" (
        start "" wscript.exe "%~dp0scripts\Chay_Phan_Mem.vbs"
    ) else (
        call "%~dp0Chay_Phan_Mem.bat"
    )
    popd
    exit /b 0
)
if "%opt%"=="3" (
    if exist "%~dp0scripts\Chay_Ban_Web.vbs" (
        start "" wscript.exe "%~dp0scripts\Chay_Ban_Web.vbs"
    ) else (
        start "" "%~dp0Chay_Ban_Web.bat"
    )
    if exist "%~dp0scripts\Chay_Phan_Mem.vbs" (
        start "" wscript.exe "%~dp0scripts\Chay_Phan_Mem.vbs"
    ) else (
        start "" "%~dp0Chay_Phan_Mem.bat"
    )
    popd
    exit /b 0
)
if "%opt%"=="4" (
    call "%~dp0Dung_Ban_Web.bat"
    goto MENU
)
if "%opt%"=="5" (
    call "%~dp0Cai_Dat_Offline_Cho_May_Moi.bat"
    goto MENU
)
if "%opt%"=="6" (
    start "" cmd /c "%~dp0scripts\Chay_Dong_Bo_Ngam.bat"
    goto MENU
)
if "%opt%"=="7" (
    echo.
    echo Dang tao loi tat ra Man hinh Desktop...
    if exist "%~dp0scripts\Tao_Loi_Tat.vbs" (
        wscript.exe "%~dp0scripts\Tao_Loi_Tat.vbs"
        echo [OK] Da tao thanh cong Loi tat 'Quan Ly Va Theo Doi Van Ban' tren Desktop!
    ) else (
        echo [LOI] Khong tim thay scripts\Tao_Loi_Tat.vbs!
    )
    timeout /t 2 >nul
    goto MENU
)
if "%opt%"=="0" (
    popd
    exit /b 0
)

echo Lựa chọn không hợp lệ. Vui lòng nhập từ 0 đến 7.
timeout /t 2 >nul
goto MENU
