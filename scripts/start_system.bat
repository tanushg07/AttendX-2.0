@echo off
REM Starts face recognition and the dashboard in separate windows (Windows).
REM Run from the project root after installing requirements.txt.

setlocal
cd /d "%~dp0\.."

where python >nul 2>nul
if errorlevel 1 (
    echo Python was not found on PATH. Install Python 3.10+ and try again.
    pause
    exit /b 1
)

echo Starting face recognition...
start "AttendX - Recognition" cmd /k "python -m attendx run"

timeout /t 3 /nobreak >nul

echo Starting dashboard on http://127.0.0.1:8050 ...
start "AttendX - Dashboard" cmd /k "python -m attendx dashboard"

echo.
echo AttendX is running. Close the two AttendX windows to stop it.
endlocal
