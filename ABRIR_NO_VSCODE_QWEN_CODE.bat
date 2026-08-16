@echo off
setlocal
cd /d "%~dp0"
where code >nul 2>nul || (echo Comando VS Code 'code' nao encontrado.& pause & exit /b 1)
code .
echo Projeto aberto. Use a extensao oficial Qwen Code ou o terminal integrado e execute: qwen
