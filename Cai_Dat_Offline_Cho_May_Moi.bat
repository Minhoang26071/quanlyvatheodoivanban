@echo off
setlocal enabledelayedexpansion
pushd "%~dp0"
title Cai Dat Moi Truong Offline 100%% - Quan ly va theo doi van ban

echo ======================================================================
echo    CAI DAT MOI TRUONG 100%% OFFLINE - KHONG CAN INTERNET
echo    QUAN LY VA THEO DOI VAN BAN - LE MINH HOANG
echo ======================================================================
echo.

set "INSTALLER=%~dp0cai_dat_offline\python-3.12.10-amd64.exe"
set "PKG_DIR=%~dp0cai_dat_offline\packages"

if not exist "%INSTALLER%" (
    echo [LOI] Khong tim thay tep cai dat Python tai:
    echo       %INSTALLER%
    echo Vui long kiem tra lai thu muc cai_dat_offline.
    echo.
    pause
    popd
    exit /b 1
)

:: 1. Tim Python 3.12 san co (uu tien dung phien ban khop bo wheel cp312)
set "PYBIN="

if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    set "PYBIN=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
)
if "!PYBIN!"=="" (
    if exist "%ProgramFiles%\Python312\python.exe" (
        set "PYBIN=%ProgramFiles%\Python312\python.exe"
    )
)
if "!PYBIN!"=="" (
    for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python*") do (
        if exist "%%D\python.exe" (
            "%%D\python.exe" -c "import sys; raise SystemExit(0 if sys.version_info[:2]==(3,12) else 1)" >nul 2>&1
            if !ERRORLEVEL! EQU 0 set "PYBIN=%%D\python.exe"
        )
    )
)
if "!PYBIN!"=="" (
    for /d %%D in ("%ProgramFiles%\Python*") do (
        if exist "%%D\python.exe" (
            "%%D\python.exe" -c "import sys; raise SystemExit(0 if sys.version_info[:2]==(3,12) else 1)" >nul 2>&1
            if !ERRORLEVEL! EQU 0 set "PYBIN=%%D\python.exe"
        )
    )
)
if "!PYBIN!"=="" (
    python -c "import sys; raise SystemExit(0 if sys.version_info[:2]==(3,12) else 1)" >nul 2>&1
    if !ERRORLEVEL! EQU 0 (
        set "PYBIN=python"
    )
)

if "!PYBIN!"=="" (
    echo [1/2] Dang tien hanh cai dat Python 3.12 tu bo cai offline...
    echo       Vui long cho trong giay lat, tien trinh dang chay...
    start /wait "" "%INSTALLER%" /passive InstallAllUsers=0 PrependPath=1 Include_test=0 Include_pip=1
    echo [1/2] Da hoan tat cai dat Python co ban!
    echo.
) else (
    echo [1/2] Da tim thay Python 3.12 san co tai:
    echo       !PYBIN!
    echo.
)

:: 2. Tim lai duong dan Python 3.12 sau cai dat
set "PYBIN="
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    set "PYBIN=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
)
if "!PYBIN!"=="" (
    if exist "%ProgramFiles%\Python312\python.exe" (
        set "PYBIN=%ProgramFiles%\Python312\python.exe"
    )
)
if "!PYBIN!"=="" (
    for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python*") do (
        if exist "%%D\python.exe" set "PYBIN=%%D\python.exe"
    )
)
if "!PYBIN!"=="" (
    for /d %%D in ("%ProgramFiles%\Python*") do (
        if exist "%%D\python.exe" set "PYBIN=%%D\python.exe"
    )
)
if "!PYBIN!"=="" (
    python -V >nul 2>&1
    if !ERRORLEVEL! EQU 0 set "PYBIN=python"
)

if "!PYBIN!"=="" (
    echo [LOI] Khong the xac dinh duong dan Python sau khi cai dat.
    echo Vui long khoi dong lai may hoac chay truc tiep file:
    echo       %INSTALLER%
    echo.
    pause
    popd
    exit /b 1
)

:: 3. Kiem tra thu vien da co san chua
"!PYBIN!" -c "import flask, selenium, xlsxwriter, docx, pypdf, lxml; print('OK')" >nul 2>&1
if !ERRORLEVEL! EQU 0 (
    echo [2/2] Cac thu vien can thiet da co san va hoat dong tot!
    goto FINISH
)

echo [2/2] Dang cai dat cac thu vien offline tu thu muc packages...
"!PYBIN!" -X utf8 -m pip install --no-index --find-links="%PKG_DIR%" -r "%~dp0docs\requirements.txt"

if !ERRORLEVEL! NEQ 0 (
    echo.
    echo [CANH BAO] Co the mot so goi thu vien chua duoc nap day du.
    echo Vui long kiem tra thong bao loi o tren.
    echo.
    pause
    popd
    exit /b !ERRORLEVEL!
)

:FINISH
echo.
echo ======================================================================
echo    [THANH CONG] CAI DAT MOI TRUONG OFFLINE HOAN TAT 100%%!
echo ======================================================================
echo  Ban co the khoi chay he thong bang cac file sau:
echo    - Chay_Phan_Mem.bat  : Ung dung Desktop App
echo    - Chay_Ban_Web.bat   : Phien ban Web App
echo    - Chay_He_Thong.bat  : Menu tong hop
echo ======================================================================
echo.
pause
popd
