@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt
if errorlevel 1 goto fail
set AHK_LAUNCHER_DEBUG=
python ahk_launcher.py
pause
exit /b 0
:fail
echo FAILED
pause
exit /b 1
