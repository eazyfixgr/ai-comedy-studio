@echo off
setlocal
set "STUDIO_ROOT=%~dp0"
if exist "%STUDIO_ROOT%.venv\Scripts\pythonw.exe" (
    start "" /D "%STUDIO_ROOT%" "%STUDIO_ROOT%.venv\Scripts\pythonw.exe" "%STUDIO_ROOT%run.py" %*
    exit /b 0
)
py "%STUDIO_ROOT%run.py" %*
if errorlevel 1 pause
