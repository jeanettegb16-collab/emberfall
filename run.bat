@echo off
setlocal
cd /d "%~dp0"
if not "%~1"=="" set "EMBERFALL_RENDERER=%~1"
if not "%~2"=="" set "EMBERFALL_CRT=%~2"
python -c "import pygame" >nul 2>&1
if errorlevel 1 (
    echo EMBERFALL needs Python and pygame-ce on this Python installation.
    echo Install it with: python -m pip install pygame-ce
    pause
    exit /b 1
)
python -B main.py
if errorlevel 1 (
    echo EMBERFALL exited with an error. See the message above.
    pause
    exit /b 1
)
