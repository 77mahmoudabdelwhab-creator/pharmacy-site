@echo off
cd /d "%~dp0"
call "%~dp0setup_env.bat" || goto :error
"%VENV%\Scripts\python.exe" pharmacy_app.py || goto :error
exit /b 0
:error
echo Failed. Install Python 3.11 64-bit or Anaconda, then try again.
pause
exit /b 1
