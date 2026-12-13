@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
chcp 65001 >nul
if "%OLLAMA_MODEL%"=="" set OLLAMA_MODEL=qwen3:4b
echo.
echo ========================================
echo Edda's Writ - Ollama setup
echo ========================================
py -3 -m eddas_writ.ollama_setup --model "%OLLAMA_MODEL%"
echo ========================================
pause
