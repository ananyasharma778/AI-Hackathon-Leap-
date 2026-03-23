@echo off
title LeapPlan AI - Launcher
echo.
echo  ============================================
echo   LeapPlan AI - Starting both servers...
echo  ============================================
echo.

echo Stopping any existing Python/Node servers...
taskkill /F /IM python.exe >nul 2>&1
taskkill /F /IM node.exe >nul 2>&1
timeout /t 2 /nobreak >nul

echo [1/2] Starting Backend (port 8000)...
start "LeapPlan Backend" cmd /k "cd /d D:\Antigraity\AI hackathon - Copy (2)\leapplan-backend && python run.py"

echo [2/2] Starting Frontend (port 3000)...
timeout /t 4 /nobreak >nul
start "LeapPlan Frontend" cmd /k "cd /d D:\Antigraity\AI hackathon - Copy (2)\leapplan-frontend && set PATH=D:\NODE JS;%PATH% && npx vite --port 3000 --strictPort"

echo.
echo  Both servers are starting up...
echo  Backend:  http://localhost:8000
echo  Frontend: http://localhost:3000
echo  API Docs: http://localhost:8000/docs
echo.
timeout /t 6 /nobreak >nul
start http://localhost:3000
