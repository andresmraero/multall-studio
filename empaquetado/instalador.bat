@echo off
rem ===========================================================================
rem  Genera el instalador de Multall Studio a partir del programa ya construido
rem  (_build\dist\Multall Studio, ver construir.bat) con Inno Setup 6, y lo prueba:
rem  instalacion silenciosa en una carpeta temporal, autoprueba y desinstalacion.
rem  Resultado: dist\MultallStudio-<version>-instalador.exe
rem  Registro en empaquetado\instalador.log
rem ===========================================================================
setlocal enabledelayedexpansion
cd /d "%~dp0\.."
echo Generando el instalador... (registro en empaquetado\instalador.log)
call :main > empaquetado\instalador.log 2>&1
type empaquetado\instalador.log | findstr /b /c:"===" /c:"OK" /c:"ERROR" /c:"AVISO" /c:"FALLO" /c:"SELFTEST" /c:"INSTALADOR"
echo.
echo FIN. Puedes cerrar esta ventana.
if not "%1"=="/nopause" pause
exit /b

:main
set "VER="
for /f "tokens=2 delims==" %%V in ('findstr /b /c:"__version__" multall_gui\__init__.py') do set "VER=%%V"
set VER=!VER: =!
set VER=!VER:"=!
if not defined VER set "VER=1.0.0"
echo === %DATE% %TIME%  Multall Studio !VER!
set "APP=_build\dist\Multall Studio"
if not exist "!APP!\Multall Studio.exe" (echo ERROR: no existe !APP!\Multall Studio.exe: ejecuta antes construir.bat & goto :eof)
if not exist "!APP!\bin\multall.exe" (echo ERROR: falta !APP!\bin\multall.exe & goto :eof)
if not exist "!APP!\docs\Manual_Multall_Studio.pdf" echo AVISO: falta el manual en !APP!\docs
set "ISCC="
for %%I in ("%CD%\..\Inno Setup 6\ISCC.exe" "%CD%\Inno Setup 6\ISCC.exe" "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe" "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe") do if not defined ISCC if exist "%%~I" set "ISCC=%%~fI"
if not defined ISCC (echo ERROR: no se encuentra ISCC.exe de Inno Setup 6 & goto :eof)
echo OK Inno Setup: !ISCC!

echo === 1/3 Compilar el instalador
if not exist dist mkdir dist
set "SETUP=dist\MultallStudio-!VER!-instalador.exe"
del /q "!SETUP!" 2>nul
"!ISCC!" /Q /DMyAppVersion=!VER! empaquetado\multall_studio.iss
if not exist "!SETUP!" (echo ERROR: Inno Setup no genero !SETUP! & goto :eof)
for %%F in ("!SETUP!") do echo OK instalador: %%~fF  ^(%%~zF bytes^)

echo === 2/3 Prueba: instalacion silenciosa en una carpeta temporal y autoprueba
set "TDIR=%CD%\_build\prueba_instalacion"
if exist "!TDIR!" rd /s /q "!TDIR!"
start "" /wait "!SETUP!" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CURRENTUSER /NOICONS /DIR="!TDIR!" /LOG="%CD%\empaquetado\instalacion_prueba.log"
if not exist "!TDIR!\Multall Studio.exe" (echo ERROR: la instalacion de prueba no dejo Multall Studio.exe & goto :eof)
echo OK instalado en !TDIR!
powershell -NoProfile -Command "$p = Start-Process -FilePath '!TDIR!\Multall Studio.exe' -ArgumentList '--selftest' -PassThru; if (-not $p.WaitForExit(900000)) { $p.Kill(); 'ERROR: la autoprueba no termino en 15 min' } else { 'codigo de salida ' + $p.ExitCode }"
if exist "!TDIR!\selftest.log" (type "!TDIR!\selftest.log" & copy /y "!TDIR!\selftest.log" empaquetado\selftest_instalado.log >nul) else (echo ERROR: la autoprueba no escribio selftest.log)

echo === 3/3 Desinstalar la copia de prueba
if exist "!TDIR!\unins000.exe" (
    start "" /wait "!TDIR!\unins000.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART
    rem el desinstalador sigue un momento en segundo plano: esperar a que termine
    for /l %%N in (1,1,60) do if exist "!TDIR!\unins000.exe" ping -n 2 127.0.0.1 >nul
    if exist "!TDIR!\unins000.exe" (echo AVISO: el desinstalador no termino) else (echo OK desinstalado)
) else (echo AVISO: no hay desinstalador en la copia de prueba)
if exist "!TDIR!" rd /s /q "!TDIR!"
echo INSTALADOR_FIN
goto :eof
