@echo off
cd /d "%~dp0"
py -m pip install dearpygui pywin32 webcolors pillow pyinstaller || goto fail
py -m PyInstaller --noconfirm --onefile --noconsole --distpath . --name KRPManager --icon "Graphics\KRPManager_logo_256x.ico" main.py || goto fail
echo.
echo Done. Double-click KRPManager.exe in this folder.
pause
exit /b 0
:fail
echo.
echo Build failed. Copy the messages above and send them to Claude.
pause
exit /b 1
