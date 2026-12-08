@echo off
cd /d "%~dp0frontend"
if not exist "node_modules\.bin\vite.cmd" (
  echo Primero ejecuta npm ci en frontend, como indica README.md.
  pause
  exit /b 1
)
call npm.cmd run dev
pause
