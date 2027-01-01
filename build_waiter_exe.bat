@echo off
setlocal
cd /d "%~dp0"

echo REM Fish Ofitsiant EXE yig'ilmoqda...
py -m pip install --upgrade pyinstaller
if errorlevel 1 goto error

py -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name "REM_Fish_Ofitsiant" ^
  --icon "my_icon.ico" ^
  --add-data "my_icon.ico;." ^
  --hidden-import=theme --hidden-import=printer_utils --hidden-import=receipts ^
  waiter.py
if errorlevel 1 goto error

echo.
echo Tayyor: %CD%\dist\REM_Fish_Ofitsiant.exe
pause
exit /b 0

:error
echo.
echo EXE yig'ishda xato yuz berdi.
pause
exit /b 1
