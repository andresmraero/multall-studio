@echo off
rem ===================================================================
rem  Prepara gfortran (entorno conda propio, no toca el base), busca la
rem  cabecera commall-open-20.9 y compila los tres programas.
rem  Todo queda registrado en preparar_y_compilar.log
rem ===================================================================
cd /d "%~dp0"
echo Trabajando... el registro se guarda en preparar_y_compilar.log
call :main > preparar_y_compilar.log 2>&1
type preparar_y_compilar.log
echo.
echo FIN. Puedes cerrar esta ventana.
pause
exit /b

:main
setlocal enabledelayedexpansion
echo === %DATE% %TIME%

rem --- 1. Cabecera commall-open-20.9 -----------------------------------
if exist "commall-open-20.9" (
    echo commall-open-20.9: ya presente
) else (
    echo Buscando commall-open-20.9 ...
    set "FOUND="
    for %%R in ("Z:\TFG_Multall" "%USERPROFILE%\Documents" "%USERPROFILE%\Desktop" "%USERPROFILE%\Downloads" "%USERPROFILE%\OneDrive" "%USERPROFILE%") do (
        if not defined FOUND if exist "%%~R" (
            for /f "delims=" %%F in ('dir /s /b /a-d "%%~R\commall-open-20.9*" 2^>nul') do (
                if not defined FOUND set "FOUND=%%F"
            )
        )
    )
    if defined FOUND (
        echo Encontrado: !FOUND!
        copy /y "!FOUND!" "commall-open-20.9"
    ) else (
        echo ERROR_COMMALL: no se encuentra commall-open-20.9 en el equipo
    )
)

rem --- 2. gfortran ----------------------------------------------------
set "GF="
set "ENVDIR=%~dp0conda_gfortran"
if exist "%ENVDIR%\Library\mingw-w64\bin\gfortran.exe" set "GF=%ENVDIR%\Library\mingw-w64\bin\gfortran.exe"
if not defined GF (
    where gfortran >nul 2>nul && for /f "delims=" %%G in ('where gfortran') do if not defined GF set "GF=%%G"
)
if not defined GF (
    set "CONDA="
    for %%C in (
        "%USERPROFILE%\anaconda3\condabin\conda.bat"
        "%USERPROFILE%\miniconda3\condabin\conda.bat"
        "C:\ProgramData\anaconda3\condabin\conda.bat"
        "C:\ProgramData\Anaconda3\condabin\conda.bat"
        "C:\ProgramData\miniconda3\condabin\conda.bat"
        "%LOCALAPPDATA%\anaconda3\condabin\conda.bat"
        "%LOCALAPPDATA%\miniconda3\condabin\conda.bat"
    ) do if not defined CONDA if exist "%%~C" set "CONDA=%%~C"
    if not defined CONDA (
        where conda >nul 2>nul && for /f "delims=" %%C in ('where conda') do if not defined CONDA set "CONDA=%%C"
    )
    if not defined CONDA (
        echo ERROR_CONDA: no se encuentra conda
        goto :eof
    )
    echo Usando conda: !CONDA!
    echo Creando entorno con gfortran en !ENVDIR! ^(unos minutos^) ...
    call "!CONDA!" create -y -p "!ENVDIR!" -c msys2 m2w64-gcc-fortran
    if exist "!ENVDIR!\Library\mingw-w64\bin\gfortran.exe" set "GF=!ENVDIR!\Library\mingw-w64\bin\gfortran.exe"
)
if not defined GF (
    echo ERROR_GFORTRAN: no se pudo instalar gfortran
    goto :eof
)
for %%D in ("!GF!") do set "PATH=%%~dpD;!PATH!"
echo Usando gfortran: !GF!
"!GF!" --version

if not exist "commall-open-20.9" goto :eof

rem --- 3. Compilar ----------------------------------------------------
set "OUT=..\bin"
if not exist "%OUT%" mkdir "%OUT%"
set "FLAGS=-O2 -std=legacy -fno-automatic -static -Wl,--stack,268435456"
echo [1/3] meangen.exe
"!GF!" %FLAGS% -o "%OUT%\meangen.exe" meangen-17.4.f || (echo ERROR_COMPILE meangen & goto :eof)
echo [2/3] stagen.exe
"!GF!" %FLAGS% -o "%OUT%\stagen.exe" stagen-18.1.f || (echo ERROR_COMPILE stagen & goto :eof)
echo [3/3] multall.exe
"!GF!" %FLAGS% -o "%OUT%\multall.exe" multall-open-20.9.f || (echo ERROR_COMPILE multall & goto :eof)
echo COMPILACION_OK
dir "%OUT%\*.exe"
goto :eof
