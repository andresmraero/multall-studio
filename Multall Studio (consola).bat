@echo off
rem Abre Multall Studio mostrando la consola (para ver mensajes de error).
setlocal enabledelayedexpansion
cd /d "%~dp0"
set PYTHONUTF8=1
set "PY="
for %%P in ("Z:\Anaconda\python.exe" "%USERPROFILE%\anaconda3\python.exe" "%USERPROFILE%\miniconda3\python.exe" "C:\ProgramData\anaconda3\python.exe") do if not defined PY if exist "%%~P" set "PY=%%~P"
if not defined PY if exist "%USERPROFILE%\.conda\environments.txt" for /f "usebackq delims=" %%E in ("%USERPROFILE%\.conda\environments.txt") do if not defined PY if exist "%%E\python.exe" set "PY=%%E\python.exe"
if not defined PY (echo No se encuentra Python de Anaconda & pause & exit /b 1)
"!PY!" -m multall_gui %* > multall_studio.log 2>&1
type multall_studio.log
pause
