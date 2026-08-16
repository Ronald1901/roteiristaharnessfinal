@echo off
setlocal
where qwen >nul 2>nul
if %errorlevel%==0 (
  echo Qwen Code ja esta instalado:
  qwen --version
  pause
  exit /b 0
)
echo Instalando Qwen Code pelo instalador oficial Alibaba ModelStudio...
curl -fsSL -o "%TEMP%\install-qwen.bat" https://qwen-code-assets.oss-cn-hangzhou.aliyuncs.com/installation/install-qwen.bat
if errorlevel 1 goto :err
call "%TEMP%\install-qwen.bat" --source bailian
if errorlevel 1 goto :err
echo.
echo Instalacao concluida. Feche e reabra o terminal antes de usar.
pause
exit /b 0
:err
echo Falha na instalacao. Veja INSTALACAO_QWEN_CODE.md
pause
exit /b 1
