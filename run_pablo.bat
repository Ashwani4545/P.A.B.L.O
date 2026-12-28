@echo off
setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\activate.bat" call ".venv\Scripts\activate.bat"
if exist "venv\Scripts\activate.bat" call "venv\Scripts\activate.bat"

if not exist ".env" (
    echo [P.A.B.L.O] .env file not found.
    echo Copy .env.example to .env and add your Google API key.
    pause
    exit /b 1
)

where lk >nul 2>nul
if errorlevel 1 (
    echo [P.A.B.L.O] LiveKit CLI command "lk" was not found.
    echo Install the LiveKit CLI, then reopen this terminal.
    pause
    exit /b 1
)

echo Starting P.A.B.L.O in LOCAL CONSOLE mode.
echo No LiveKit Cloud room or remote worker session will be used.
echo Press Ctrl+C to stop P.A.B.L.O.
lk agent console agent.py

endlocal
