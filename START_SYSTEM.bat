@echo off
echo ============================================
echo   FACE RECOGNITION SYSTEM - QUICK START
echo ============================================
echo.
echo Starting Face Recognition with Database...
echo (Min confidence: 50%% - logs ALL recognitions)
echo.

start cmd /k "title Face Recognition && python face_system.py --enable-database --min-confidence-db 50"

timeout /t 3 /nobreak > nul

echo.
echo Starting Dashboard...
echo (Auto-refresh every 2 seconds)
echo.

start cmd /k "title Dashboard && python dashboard.py"

echo.
echo ============================================
echo   SYSTEM STARTED!
echo ============================================
echo.
echo Face Recognition: Running in separate window
echo Dashboard: http://localhost:8050
echo.
echo Press any key to exit this launcher...
pause > nul
