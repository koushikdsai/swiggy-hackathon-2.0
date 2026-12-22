@echo off
title Campus Meal Pass Launcher
echo Starting FastAPI backend on http://127.0.0.1:8000 ...
start "CMP Backend (FastAPI)" cmd /k "cd /d %~dp0backend && .venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000"
echo Starting React + Vite frontend on http://127.0.0.1:5173 ...
start "CMP Frontend (Vite)" cmd /k "cd /d %~dp0frontend && npm run dev"
timeout /t 3 /nobreak >nul
start "" http://127.0.0.1:5173
