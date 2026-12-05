@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
rem Abre o C2Pilot da aula: escolha o aluno e de a aula de fone. Clique em Terminar quando a aula acabar.
cd /d "%~dp0"
set PY=..\..\..\local\c2pilot\.venv\Scripts\python.exe
if not exist "%PY%" call instalar.bat
"%PY%" scripts\c2pilot_aula.py %*
if errorlevel 1 pause
