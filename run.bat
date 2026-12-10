@echo off
cd /d "%~dp0"
python launchers\gui_app.py
if errorlevel 1 (
    echo.
    echo [ERROR] File Sorter Pro exited with code %errorlevel%.
    pause
)
