@echo off
rem Lanzador de multall_tool para la consola de Windows.
rem Uso (desde la carpeta multall_pipeline):  multall <orden> [argumentos]
rem   multall preview ejemplos\proyecto_tfg_3etapas.json --exact
rem   multall run ejemplos\proyecto_tfg_3etapas.json
rem Sin argumentos muestra la ayuda.
setlocal enabledelayedexpansion
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
set "PYTHONPATH=%~dp0;%PYTHONPATH%"
set "PY="
for %%P in ("Z:\Anaconda\python.exe" "%USERPROFILE%\anaconda3\python.exe" "%USERPROFILE%\miniconda3\python.exe" "C:\ProgramData\anaconda3\python.exe") do if not defined PY if exist "%%~P" set "PY=%%~P"
if not defined PY if exist "%USERPROFILE%\.conda\environments.txt" for /f "usebackq delims=" %%E in ("%USERPROFILE%\.conda\environments.txt") do if not defined PY if exist "%%E\python.exe" set "PY=%%E\python.exe"
if not defined PY for /f "delims=" %%P in ('where python 2^>nul ^| findstr /v /i WindowsApps') do if not defined PY set "PY=%%P"
if not defined PY (
    echo No se encuentra Python. Instala Anaconda o edita la primera ruta de este archivo.
    exit /b 1
)
if "%~1"=="" (
    "!PY!" -m multall_tool --help
    exit /b 0
)
"!PY!" -m multall_tool %*
exit /b %ERRORLEVEL%
