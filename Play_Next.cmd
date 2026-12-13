@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
chcp 65001 >nul
if "%OLLAMA_MODEL%"=="" set OLLAMA_MODEL=qwen3:4b

echo.
echo ========================================
echo Edda's Writ - Ollama preflight
echo ========================================
py -3 -m eddas_writ.ollama_setup --model "%OLLAMA_MODEL%"
if errorlevel 1 echo [AI] Ollama unavailable - offline rules mode remains enabled.
echo ========================================
echo Starting the game...
echo ========================================

start "Edda's Writ Python backend" cmd /k "py -3 -m eddas_writ.web"
cd frontend
if not exist node_modules\next\dist\bin\next npm install
npm run dev

if errorlevel 1 pause
