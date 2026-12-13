@echo off
setlocal
chcp 65001 >nul
title Voiceland
cd /d "%~dp0"
set "VOICELAND_HOME=%~dp0Data"
if exist "installed.flag" set "VOICELAND_HOME=%LOCALAPPDATA%\Voiceland\Data"
set "UV_PYTHON_INSTALL_DIR=%VOICELAND_HOME%\Runtime"
set "UV_CACHE_DIR=%VOICELAND_HOME%\cache\uv"
set "PYTHONNOUSERSITE=1"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "UV_LINK_MODE=copy"
set "PYTHONPATH="
set "PYTHONHOME="
set "VIRTUAL_ENV="
if not exist "%VOICELAND_HOME%" mkdir "%VOICELAND_HOME%"
if "%~1"=="--install" goto setup
if exist "%VOICELAND_HOME%\ready" goto launch
:setup
echo Voiceland - Preparing local runtime / A preparar o ambiente local
"%~dp0uv.exe" --no-config python install --no-bin --no-registry 3.12.14
if errorlevel 1 goto failed
:launch
"%~dp0uv.exe" --no-config run --offline --no-project --no-python-downloads --managed-python --python 3.12.14 python -u "%~dp0start.py" %1
if errorlevel 1 goto failed
exit /b 0
:failed
echo Voiceland - Installation failed / Erro de instalacao.
if not "%~1"=="--install" pause
exit /b 1
