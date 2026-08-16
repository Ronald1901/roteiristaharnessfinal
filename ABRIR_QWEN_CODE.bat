@echo off
setlocal
cd /d "%~dp0"
where qwen >nul 2>nul || (echo Qwen Code nao encontrado. Rode INSTALAR_QWEN_CODE_OFICIAL.bat primeiro.& pause & exit /b 1)
qwen
