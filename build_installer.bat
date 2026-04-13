@echo off
cd /d "%~dp0"
echo === Building Cam Simulator ===
echo.

REM Step 1: Build executable with PyInstaller
echo Installing PyInstaller if needed...
pip install pyinstaller --quiet
echo.
echo Building executable...
pyinstaller --noconfirm cam_simulator.spec
if errorlevel 1 (
    echo PyInstaller build failed.
    pause
    exit /b 1
)

echo.
echo === Building Installer ===
echo.

REM Step 2: Build installer with Inno Setup (winget installs under LocalAppData)
set ISCC=
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe
if exist "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" set ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe
if exist "C:\Program Files\Inno Setup 6\ISCC.exe" set ISCC=C:\Program Files\Inno Setup 6\ISCC.exe

if "%ISCC%"=="" (
    echo Inno Setup not found. Please install from: https://jrsoftware.org/isinfo.php
    echo.
    echo After installing Inno Setup, run this script again.
    echo Or manually compile installer.iss with Inno Setup Compiler.
    pause
    exit /b 1
)

"%ISCC%" installer.iss
if errorlevel 1 (
    echo Installer build failed.
    pause
    exit /b 1
)

echo.
if exist "installer_output\CamSimulator_Setup.exe" (
    echo Done. Installer: installer_output\CamSimulator_Setup.exe
) else (
    echo Installer may be in installer_output folder.
)
pause
