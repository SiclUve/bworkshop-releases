#!/bin/bash
# Construit dist/TactiqueSolver.app sur un Mac (Apple Silicon ou Intel).
# Il faut Python 3.10+ (python.org ou Homebrew) et les outils en ligne de commande Xcode (xcode-select --install).
set -e
cd "$(dirname "$0")"
python3 -m pip install -q -r requirements.txt pyinstaller pillow     # pillow : convertit l'icône en .icns
mkdir -p engines
ARCH="-arch $(uname -m)"
clang -O3 -shared -fPIC $ARCH -o engines/rk_engine.dylib fights/rainikrone/engine.c
clang -O3 -shared -fPIC $ARCH -o engines/bg_engine.dylib fights/bolgrot/engine.c
clang -O3 -shared -fPIC $ARCH -o engines/fu_engine.dylib fights/furye/engine.c
python3 -m PyInstaller --noconfirm --clean --windowed --name TactiqueSolver --icon assets/ui/app/app_icon.png \
  --add-binary "engines/*.dylib:engines" --add-data "assets/ui/app/*.png:assets/ui/app" \
  --hidden-import pynput.keyboard._darwin --hidden-import pynput.mouse._darwin \
  --exclude-module PIL --exclude-module cv2 --exclude-module tkinter --exclude-module scipy --exclude-module matplotlib \
  app.py
rm -rf build TactiqueSolver.spec
echo
echo "Fini : dist/TactiqueSolver.app"
echo "Au premier lancement : Réglages Système > Confidentialité et sécurité > autoriser TactiqueSolver dans"
echo "« Enregistrement de l'écran » et « Accessibilité » (lecture de l'écran, touches F6... et clic de calibration)."
