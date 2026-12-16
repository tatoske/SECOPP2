@echo off
cd /d "%~dp0"
start "SECOP2 Backend" cmd /k "cd /d backend && python -m uvicorn app.main:app --reload"
start "SECOP2 Frontend" cmd /k "cd /d frontend && npm run dev"
timeout /t 3 /nobreak >nul
start "" "http://localhost:5173"
