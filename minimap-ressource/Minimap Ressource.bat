@echo off
rem Lancement en développement (sans installeur). Les utilisateurs passent par l'installeur.
chcp 65001 >nul
title Minimap Ressource
cd /d "%~dp0overlay"

where python >nul 2>nul || (
  echo Python est introuvable. Installez Python 3.12 en cochant "Add to PATH".
  pause & exit /b 1
)
where npm >nul 2>nul || (
  echo Node.js est introuvable.
  pause & exit /b 1
)
python -c "import UnityPy, cv2, dxcam, mss" >nul 2>nul || (
  echo Installation des modules Python, une seule fois...
  python -m pip install --user --quiet UnityPy opencv-python-headless pillow dxcam mss
)
if not exist "node_modules\electron\dist\electron.exe" (
  echo Installation d'Electron, une seule fois...
  call npm install --no-audit --no-fund || (pause & exit /b 1)
)

echo Minimap Ressource demarre. Cette fenetre affiche les messages du moteur.
echo Pour quitter : clic droit sur l'icone pres de l'horloge, puis Quitter.
call npm start
if errorlevel 1 pause
