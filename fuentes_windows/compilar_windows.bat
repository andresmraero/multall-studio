@echo off
setlocal enabledelayedexpansion
rem ===================================================================
rem  Compila Meangen 17.4, Stagen 18.1 y Multall-open 20.9 para Windows
rem  Fuentes ya parcheadas: sin OPEN de /dev/tty.
rem  Resultado: ..\bin\meangen.exe, stagen.exe, multall.exe
rem ===================================================================
cd /d "%~dp0"

rem --- 1. Buscar gfortran ------------------------------------------------
set "GF="
where gfortran >nul 2>nul && set "GF=gfortran"
if not defined GF for %%D in (
    "C:\msys64\ucrt64\bin"
    "C:\msys64\mingw64\bin"
    "%USERPROFILE%\anaconda3\Library\mingw-w64\bin"
    "%USERPROFILE%\miniconda3\Library\mingw-w64\bin"
    "%USERPROFILE%\anaconda3\Library\bin"
    "%USERPROFILE%\miniconda3\Library\bin"
    "C:\mingw64\bin"
) do if not defined GF if exist "%%~D\gfortran.exe" (
    set "GF=%%~D\gfortran.exe"
    set "PATH=%%~D;!PATH!"
)
if not defined GF (
    echo.
    echo  No se encuentra gfortran. Instalalo de una de estas formas:
    echo    a^) Anaconda Prompt:  conda install -c conda-forge m2w64-gcc-fortran
    echo    b^) MSYS2 ^(msys2.org^), en la consola UCRT64:
    echo          pacman -S mingw-w64-ucrt-x86_64-gcc-fortran
    echo  y vuelve a ejecutar este archivo.
    pause
    exit /b 1
)
echo Usando: %GF%
"%GF%" --version | findstr /i "GNU"

if not exist "commall-open-20.9" (
    echo.
    echo  Falta el archivo de cabecera "commall-open-20.9" junto a multall-open-20.9.f
    pause
    exit /b 1
)

rem --- 2. Compilar --------------------------------------------------------
rem  -static            : el .exe no depende de DLLs de gfortran
rem  -fno-automatic     : variables locales estaticas (como en Fortran 77)
rem  --stack 256 MB     : pila amplia para los arrays grandes de Multall
set "OUT=..\bin"
if not exist "%OUT%" mkdir "%OUT%"
set "FLAGS=-O2 -std=legacy -fno-automatic -static -Wl,--stack,268435456"

echo.
echo [1/3] meangen.exe
"%GF%" %FLAGS% -o "%OUT%\meangen.exe" meangen-17.4.f || goto :error
echo [2/3] stagen.exe
"%GF%" %FLAGS% -o "%OUT%\stagen.exe"  stagen-18.1.f  || goto :error
echo [3/3] multall.exe
"%GF%" %FLAGS% -o "%OUT%\multall.exe" multall-open-20.9.f > compilar_multall.log 2>&1 || goto :error

echo.
echo  Compilacion correcta. Ejecutables en %OUT%
dir /b "%OUT%\*.exe"
pause
exit /b 0

:error
echo.
echo  ERROR de compilacion. Revisa los mensajes ^(o compilar_multall.log^).
pause
exit /b 1
