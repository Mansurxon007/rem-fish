@echo off
setlocal
cd /d "%~dp0"

echo Ishlayotgan eski dasturlar yopilmoqda...
taskkill /F /T /IM "RemFish-POS.exe" >nul 2>&1
taskkill /F /T /IM "RemFish-Ofitsiant.exe" >nul 2>&1
timeout /t 2 /nobreak >nul

del /F /Q "dist\RemFish-POS.exe" >nul 2>&1
del /F /Q "dist\RemFish-Ofitsiant.exe" >nul 2>&1
rmdir /s /q "build" >nul 2>&1
if exist "dist\RemFish-POS.exe" goto :locked
if exist "dist\RemFish-Ofitsiant.exe" goto :locked

py -m pip install --upgrade pyinstaller
if errorlevel 1 goto :error
py -m pip install -r requirements.txt
if errorlevel 1 goto :error

echo RemFish-POS EXE yig'ilmoqda (yangi dizayn va sozlamalar)...
py -m PyInstaller --noconfirm --clean --onefile --windowed --name "RemFish-POS" --icon "my_icon.ico" --add-data "my_icon.ico;." --hidden-import=theme --hidden-import=printer_utils --hidden-import=receipts main.py
if errorlevel 1 goto :error

echo RemFish-Ofitsiant EXE yig'ilmoqda...
py -m PyInstaller --noconfirm --clean --onefile --windowed --name "RemFish-Ofitsiant" --icon "my_icon.ico" --add-data "my_icon.ico;." --hidden-import=theme --hidden-import=printer_utils --hidden-import=receipts waiter.py
if errorlevel 1 goto :error

echo.
echo Tayyor: dist\RemFish-POS.exe
echo Tayyor: dist\RemFish-Ofitsiant.exe
pause
exit /b 0

:locked
echo.
echo EXE fayli boshqa dastur yoki antivirus tomonidan band.
echo RemFish dasturlarini yoping, dist papkasini ochgan oynani yoping
echo va Windows Security tekshiruvi tugagach qayta urining.
pause
exit /b 5

:error
echo EXE yaratishda xato yuz berdi.
pause
exit /b 1
