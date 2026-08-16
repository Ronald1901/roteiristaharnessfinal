@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul || (echo Python nao encontrado.& pause & exit /b 1)
python -m py_compile rh7_cli.py rh8_quality.py || goto :err
python rh7_cli.py doctor || goto :err
python rh7_cli.py selftest || goto :err
python -m unittest discover -s tests -v || goto :err
echo.
echo Harness Qwen Code Native validado.
pause
exit /b 0
:err
echo.
echo FALHA na validacao.
pause
exit /b 1
