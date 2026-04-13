@echo off
cd /d "%~dp0"
echo Installing PyInstaller if needed...
pip install pyinstaller --quiet
echo.
echo Building Cam Simulator...
pyinstaller --noconfirm cam_simulator.spec
echo.
if exist "dist\CamSimulator\CamSimulator.exe" (
    echo Done. Run dist\CamSimulator\CamSimulator.exe
    echo.
    echo To create an installer, run build_installer.bat
) else (
    echo Build may have failed. Check output above.
)
pause
