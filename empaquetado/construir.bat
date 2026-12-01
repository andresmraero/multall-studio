@echo off
rem ===========================================================================
rem  Construye Multall Studio para Windows:
rem    _build\dist\Multall Studio\          programa listo para usar (carpeta)
rem    dist\MultallStudio-<version>-win64.zip   la misma carpeta comprimida (portable)
rem    dist\MultallStudio-<version>-instalador.exe   si Inno Setup 6 esta instalado
rem  La primera vez descarga unos 300 MB (PySide6, numpy, scipy...) en un entorno
rem  aislado (_build\venv); no toca el Anaconda. Tarda 5-15 minutos.
rem  Registro completo en empaquetado\construir.log
rem ===========================================================================
setlocal enabledelayedexpansion
cd /d "%~dp0\.."
echo Construyendo Multall Studio... (registro en empaquetado\construir.log)
call :main > empaquetado\construir.log 2>&1
type empaquetado\construir.log | findstr /b /c:"===" /c:"OK" /c:"ERROR" /c:"AVISO" /c:"CONSTRUIR"
echo.
echo FIN. Puedes cerrar esta ventana.
if not "%1"=="/nopause" pause
exit /b

:main
set PYTHONUTF8=1
set "PY="
for %%P in ("Z:\Anaconda\python.exe" "%USERPROFILE%\anaconda3\python.exe" "%USERPROFILE%\miniconda3\python.exe" "C:\ProgramData\anaconda3\python.exe") do if not defined PY if exist "%%~P" set "PY=%%~P"
if not defined PY for /f "delims=" %%P in ('where python 2^>nul') do if not defined PY set "PY=%%P"
if not defined PY (echo ERROR: no se encuentra Python & goto :eof)
set "VER="
for /f "tokens=2 delims==" %%V in ('findstr /b /c:"__version__" multall_gui\__init__.py') do set "VER=%%V"
set VER=!VER: =!
set VER=!VER:"=!
if not defined VER set "VER=1.0.0"
echo === %DATE% %TIME%  Multall Studio !VER!  con !PY!
for %%E in (meangen stagen multall) do if not exist "bin\%%E.exe" (echo ERROR: falta bin\%%E.exe & goto :eof)
if not exist "docs\Manual_Multall_Studio.pdf" echo AVISO: falta docs\Manual_Multall_Studio.pdf
if not exist "docs\Manual_Multall_Studio_EN.pdf" echo AVISO: falta docs\Manual_Multall_Studio_EN.pdf

echo === 1/5 Entorno aislado de construccion (_build\venv)
if not exist "_build\venv\Scripts\python.exe" (
    "!PY!" -m venv "_build\venv" || (echo ERROR: no se pudo crear el entorno & goto :eof)
)
set "VPY=%CD%\_build\venv\Scripts\python.exe"
for %%D in ("!PY!") do set "PYHOME=%%~dpD"
rem PATH: el entorno aislado primero (Qt de PySide6, no el de Anaconda) y al final las DLL de
rem Anaconda que necesitan los modulos de Python (libffi para _ctypes, ssl, lzma, bz2, expat...)
set "PATH=%CD%\_build\venv\Scripts;%SystemRoot%\system32;%SystemRoot%;%SystemRoot%\System32\WindowsPowerShell\v1.0;!PYHOME!DLLs;!PYHOME!Library\bin"
set "PYTHONNOUSERSITE=1"
set "PYTHONPATH="
"!VPY!" -m pip install --disable-pip-version-check -q --upgrade pip
"!VPY!" -m pip install --disable-pip-version-check -r empaquetado\requisitos_construccion.txt || (echo ERROR: pip install & goto :eof)
"!VPY!" -c "import PySide6, numpy, scipy, matplotlib, pandas, openpyxl, PyInstaller; from PySide6 import QtWidgets, QtOpenGLWidgets; print('OK entorno: PySide6', PySide6.__version__, 'numpy', numpy.__version__, 'scipy', scipy.__version__, 'matplotlib', matplotlib.__version__, 'pandas', pandas.__version__, 'PyInstaller', PyInstaller.__version__)" || (echo ERROR: entorno incompleto & goto :eof)

echo === 2/5 PyInstaller
"!VPY!" -m PyInstaller --noconfirm --clean --distpath "_build\dist" --workpath "_build\work" empaquetado\multall_studio.spec || (echo ERROR: PyInstaller & goto :eof)
set "APP=_build\dist\Multall Studio"
if not exist "!APP!\Multall Studio.exe" (echo ERROR: no se ha generado Multall Studio.exe & goto :eof)
findstr /c:"Library not found" /c:"could not resolve" "_build\work\multall_studio\warn-multall_studio.txt" 2>nul
echo Prueba rapida de arranque (linea de comandos):
"!APP!\multall_tool.exe" --help > nul && echo OK multall_tool.exe arranca || echo ERROR: multall_tool.exe no arranca

echo === 3/5 Ejecutables, ejemplos, manual
mkdir "!APP!\bin" "!APP!\ejemplos" "!APP!\docs" 2>nul
copy /y bin\meangen.exe "!APP!\bin\" >nul
copy /y bin\stagen.exe "!APP!\bin\" >nul
copy /y bin\multall.exe "!APP!\bin\" >nul
copy /y ejemplos\*.json "!APP!\ejemplos\" >nul
if exist docs\Manual_Multall_Studio.pdf copy /y docs\Manual_Multall_Studio.pdf "!APP!\docs\" >nul
if exist docs\Manual_Multall_Studio_EN.pdf copy /y docs\Manual_Multall_Studio_EN.pdf "!APP!\docs\" >nul
copy /y README.md "!APP!\" >nul
copy /y empaquetado\LICENCIAS.txt "!APP!\" >nul
echo OK carpeta: %CD%\!APP!

echo === 4/5 Autoprueba del programa construido (1-3 minutos)
del /q "!APP!\selftest.log" 2>nul
powershell -NoProfile -Command "$p = Start-Process -FilePath '!APP!\Multall Studio.exe' -ArgumentList '--selftest' -PassThru; if (-not $p.WaitForExit(900000)) { $p.Kill(); 'ERROR: la autoprueba no termino en 15 min' } else { 'codigo de salida ' + $p.ExitCode }"
if exist "!APP!\selftest.log" (type "!APP!\selftest.log" & copy /y "!APP!\selftest.log" empaquetado\selftest.log >nul & del /q "!APP!\selftest.log") else (echo ERROR: la autoprueba no escribio selftest.log)

echo === 5/5 Paquetes
if not exist dist mkdir dist
del /q "dist\MultallStudio-!VER!-win64.zip" 2>nul
powershell -NoProfile -Command "Compress-Archive -Path '_build\dist\Multall Studio' -DestinationPath 'dist\MultallStudio-!VER!-win64.zip' -CompressionLevel Optimal" && echo OK zip: %CD%\dist\MultallStudio-!VER!-win64.zip
set "ISCC="
for %%I in ("%CD%\..\Inno Setup 6\ISCC.exe" "%CD%\Inno Setup 6\ISCC.exe" "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe" "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe") do if not defined ISCC if exist "%%~I" set "ISCC=%%~I"
if defined ISCC (
    "!ISCC!" /Q /DMyAppVersion=!VER! empaquetado\multall_studio.iss && echo OK instalador: %CD%\dist\MultallStudio-!VER!-instalador.exe
) else (
    echo AVISO: Inno Setup 6 no esta instalado, asi que no se genera el instalador; el zip portable si. Instalalo desde https://jrsoftware.org/isinfo.php y vuelve a ejecutar este script.
)
echo CONSTRUIR_FIN
goto :eof
