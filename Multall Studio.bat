@echo off
rem Abre Multall Studio (interfaz grafica) con el Python de Anaconda, sin consola.
rem Si algo falla al arrancar, ejecuta "Multall Studio (consola).bat" para ver el error.
setlocal enabledelayedexpansion
cd /d "%~dp0"
set "PYW="
for %%P in ("Z:\Anaconda\pythonw.exe" "%USERPROFILE%\anaconda3\pythonw.exe" "%USERPROFILE%\miniconda3\pythonw.exe" "C:\ProgramData\anaconda3\pythonw.exe") do if not defined PYW if exist "%%~P" set "PYW=%%~P"
if not defined PYW if exist "%USERPROFILE%\.conda\environments.txt" for /f "usebackq delims=" %%E in ("%USERPROFILE%\.conda\environments.txt") do if not defined PYW if exist "%%E\pythonw.exe" set "PYW=%%E\pythonw.exe"
if not defined PYW (
    echo No se encuentra pythonw.exe de Anaconda.
    pause
    exit /b 1
)
start "" "!PYW!" -m multall_gui %*
