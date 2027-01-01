@echo off
setlocal
rem Makes .\venv, installs the game into it, then runs the celltide command with
rem whatever you typed. Double-click to play alone (celltide game);
rem "Start-Game.bat server" hosts a world, "Start-Game.bat client" joins one.
rem Settings: server.properties and client.properties next to this file.

set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
set "PY=%ROOT%\venv\Scripts\python.exe"

where python >nul 2>&1
if errorlevel 1 (
    echo [start] python not found on PATH. Install Python 3.10+ ^(tick "Add Python to PATH"^), then run again.
    pause
    exit /b 1
)
if not exist "%PY%" (
    echo [start] first run: creating venv at %ROOT%\venv ...
    python -m venv "%ROOT%\venv"
    if errorlevel 1 (
        echo [start] venv creation failed.
        pause
        exit /b 1
    )
)
"%PY%" -c "import celltide.server, numpy, websockets" >nul 2>&1
if errorlevel 1 (
    echo [start] first run: installing the game and its dependencies, this can take a few minutes ...
    "%PY%" -m pip install -q -r "%ROOT%\requirements.txt"
    if not errorlevel 1 "%PY%" -m pip install -q --no-deps -e "%ROOT%"
    if errorlevel 1 (
        echo [start] pip install failed.
        pause
        exit /b 1
    )
)

cd /d "%ROOT%"
if "%~1"=="" (
    "%PY%" -m celltide game
) else (
    "%PY%" -m celltide %*
)
