@echo off
rem Construit dist\TactiqueSolver.exe (un seul fichier, sans Python a installer).
cd /d "%~dp0"
py -3 -m pip install -q -r requirements.txt pyinstaller pillow || goto :err
if not exist engines\rk_engine.dll call build_engine.bat || goto :err
if not exist engines\bg_engine.dll call build_engine.bat || goto :err
if not exist engines\fu_engine.dll call build_engine.bat || goto :err
if not exist icon.ico py -3 make_icon.py
py -3 -m PyInstaller --noconfirm --clean --onefile --windowed --name TactiqueSolver --icon icon.ico ^
  --add-binary "engines\*.dll;engines" --add-data "assets\ui\app\*.png;assets\ui\app" ^
  --hidden-import pynput.keyboard._win32 --hidden-import pynput.mouse._win32 ^
  --exclude-module PIL --exclude-module cv2 --exclude-module tkinter --exclude-module scipy --exclude-module matplotlib ^
  --exclude-module ssl --exclude-module _ssl --exclude-module http --exclude-module urllib --exclude-module email --exclude-module xmlrpc --exclude-module ftplib --exclude-module smtplib ^
  app.py || goto :err
rmdir /s /q build 2>nul
del /q TactiqueSolver.spec 2>nul
echo.
echo Fini : dist\TactiqueSolver.exe
if /i not "%1"=="nopause" pause
exit /b 0
:err
echo La construction a echoue, envoie-moi le message ci-dessus.
if /i not "%1"=="nopause" pause
exit /b 1
