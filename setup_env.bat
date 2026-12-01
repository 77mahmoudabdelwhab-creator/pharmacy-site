@echo off
rem Prepares a virtual environment in a short path (avoids the Windows path length limit).
set "VENV=%TEMP%\aelv"
set "CONDA=%USERPROFILE%\anaconda3"
if exist "%CONDA%\python.exe" set "PATH=%CONDA%;%CONDA%\Library\bin;%CONDA%\DLLs;%PATH%"
if not exist "%VENV%\Scripts\python.exe" (
    py -3.11 -m venv "%VENV%" 2>nul
    if not exist "%VENV%\Scripts\python.exe" (
        if not exist "%CONDA%\python.exe" exit /b 1
        "%CONDA%\python.exe" -m venv "%VENV%" || exit /b 1
    )
)
"%VENV%\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r "%~dp0requirements.txt" || exit /b 1
exit /b 0
