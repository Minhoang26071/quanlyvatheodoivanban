@echo off
pushd "%~dp0"

:: 1. Uu tien khoi chay qua VBScript de an hoan toan man hinh CMD den
if exist "%~dp0scripts\Chay_Ban_Web.vbs" (
    start "" wscript.exe "%~dp0scripts\Chay_Ban_Web.vbs"
    popd
    exit /b 0
)

:: 2. Fallback
setlocal enabledelayedexpansion
for /f "tokens=5" %%a in ('netstat -aon 2^>nul ^| findstr ":5000" ^| findstr "LISTENING"') do (
    taskkill /f /pid %%a >nul 2>&1
)

set "PYBINW="
if exist "%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe" (
    set "PYBINW=%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe"
)
if "!PYBINW!"=="" (
    if exist "%ProgramFiles%\Python312\pythonw.exe" (
        set "PYBINW=%ProgramFiles%\Python312\pythonw.exe"
    )
)
if "!PYBINW!"=="" (
    for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python*") do (
        if exist "%%D\pythonw.exe" set "PYBINW=%%D\pythonw.exe"
    )
)
if "!PYBINW!"=="" (
    for /d %%D in ("%ProgramFiles%\Python*") do (
        if exist "%%D\pythonw.exe" set "PYBINW=%%D\pythonw.exe"
    )
)
if "!PYBINW!"=="" (
    where pythonw.exe >nul 2>&1
    if !ERRORLEVEL! EQU 0 set "PYBINW=pythonw.exe"
)
if "!PYBINW!"=="" (
    where python.exe >nul 2>&1
    if !ERRORLEVEL! EQU 0 set "PYBINW=python.exe"
)

if "!PYBINW!"=="" (
    echo [LOI] Khong tim thay Python! Vui long kiem tra Python tren may.
    pause
    popd
    exit /b 1
)

start "" "!PYBINW!" -X utf8 "%~dp0app\main.py" --web
popd
exit /b 0
