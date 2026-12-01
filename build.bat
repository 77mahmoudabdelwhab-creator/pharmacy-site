@echo off
cd /d "%~dp0"
call "%~dp0setup_env.bat" || goto :error
rem Build in a short temporary folder, then copy the result here. assets\ (logo, shop photo) is bundled inside the exe.
"%VENV%\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --name AhmedElOmdaPharmacy --icon "%~dp0assets\app.ico" --add-data "%~dp0assets;assets" --workpath "%TEMP%\aelb\build" --distpath "%TEMP%\aelb\dist" --specpath "%TEMP%\aelb" "%~dp0pharmacy_app.py" || goto :error
if not exist dist mkdir dist
copy /y "%TEMP%\aelb\dist\AhmedElOmdaPharmacy.exe" dist\ >nul || goto :error
echo Done: dist\AhmedElOmdaPharmacy.exe
if not "%1"=="nopause" pause
exit /b 0
:error
echo Build failed.
if not "%1"=="nopause" pause
exit /b 1
