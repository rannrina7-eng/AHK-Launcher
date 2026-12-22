@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt
if errorlevel 1 goto fail
python -m PyInstaller --noconsole --onefile --name "AHK Launcher" --icon app.ico --add-data "web;web" --add-data "app.ico;." --collect-all webview ahk_launcher.py
if errorlevel 1 goto fail
echo DONE: dist\AHK Launcher.exe
pause
exit /b 0
:fail
echo FAILED
pause
exit /b 1
