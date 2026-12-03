@echo off
chcp 65001 >nul
set "PYTHONIOENCODING=utf-8"
setlocal enabledelayedexpansion
pushd "%~dp0.."
title Dong Bo Ngam VBDH - Le Minh Hoang

set "PYBIN="
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    set "PYBIN=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    goto RUN_CLI
)
if exist "%ProgramFiles%\Python312\python.exe" (
    set "PYBIN=%ProgramFiles%\Python312\python.exe"
    goto RUN_CLI
)

python -V >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    set "PYBIN=python"
    goto RUN_CLI
)

py -3 -V >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    set "PYBIN=py -3"
    goto RUN_CLI
)

for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python*") do (
    if exist "%%D\python.exe" (
        set "PYBIN=%%D\python.exe"
        goto RUN_CLI
    )
)
for /d %%D in ("%ProgramFiles%\Python*") do (
    if exist "%%D\python.exe" (
        set "PYBIN=%%D\python.exe"
        goto RUN_CLI
    )
)

:RUN_CLI
if "%PYBIN%"=="" set "PYBIN=python"
echo Dang chay dong bo co ngam...
%PYBIN% -X utf8 app\cli_sync.py --headless >> data\sync_cron.log 2>&1
popd
exit /b %ERRORLEVEL%
