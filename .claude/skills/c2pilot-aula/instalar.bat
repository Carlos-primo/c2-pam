@echo off
rem Instala o C2Pilot da aula neste computador (uma vez so). Leva uns 5 minutos e baixa uns 2 GB.
cd /d "%~dp0"
set VENV=..\..\..\local\c2pilot\.venv
if not exist "%VENV%\Scripts\python.exe" (
  python -m venv "%VENV%"
  if errorlevel 1 (
    echo Nao achei o Python. Instale o Python 3.10 ou mais novo marcando "Add to PATH" e rode de novo.
    pause
    exit /b 1
  )
)
"%VENV%\Scripts\python" -m pip install --upgrade pip --quiet
"%VENV%\Scripts\python" -m pip install -r requirements.txt
if errorlevel 1 (
  echo A instalacao nao terminou. Confira a internet e rode de novo.
  exit /b 1
)
where nvidia-smi >nul 2>nul
if not errorlevel 1 (
  echo Placa de video NVIDIA encontrada: instalando a transcricao rapida.
  "%VENV%\Scripts\python" -m pip install -r requirements-gpu.txt
)
echo.
echo C2Pilot instalado.
