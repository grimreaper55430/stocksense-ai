@echo off
echo Starting StockSense AI...

if not exist "%~dp0backend\schwab_tokens.json" (
    echo Schwab tokens not found - running one-time Schwab login...
    pushd "%~dp0backend"
    venv\Scripts\python.exe schwab_auth.py
    popd
)

start "StockSense Backend" cmd /k "cd /d %~dp0backend && venv\Scripts\uvicorn.exe main:app --reload --port 8000"

start "StockSense Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"

timeout /t 5 /nobreak >nul

start "" "http://localhost:5173"
