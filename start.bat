@echo off
rem Double-click to chat with the bot. Needs Python 3.11+ and Ollama.
cd /d "%~dp0"

where ollama >nul 2>&1
if errorlevel 1 (
  echo Ollama is missing. Install it for free from https://ollama.com/download and try again.
  pause
  exit /b 1
)

if not exist .venv (
  echo First run: installing, this takes a few minutes.
  python -m venv .venv
  .venv\Scripts\pip install -r requirements.txt
)
if not exist .env copy .env.example .env >nul

rem Starts Ollama if it isn't running yet, and downloads the model on the first run
ollama pull qwen2.5:3b
if errorlevel 1 (
  echo Could not get the model. Is Ollama running?
  pause
  exit /b 1
)

echo.
echo Chat with the bot on http://localhost:8010. Press Ctrl+C to stop.
start http://localhost:8010
.venv\Scripts\python -m uvicorn bot.app:app --port 8010
pause
