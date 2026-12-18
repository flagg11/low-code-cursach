@echo off
setlocal
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1
python -c "import llama_cpp, requests" 2>nul
if errorlevel 1 (
  echo Please see README.txt - install dependencies first.
  pause
  exit /b 1
)
if not exist "qwen2.5-1.5b-instruct-q4_k_m.gguf" (
  echo Model not found. See README.txt and run python model_file.py first.
  pause
  exit /b 1
)
echo Keep this window open for Loginom. Stop with Ctrl+C.
python -B server.py --open
if errorlevel 1 pause
