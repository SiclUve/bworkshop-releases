# PyInstaller : moteur d'analyse autonome (pas besoin de Python chez l'utilisateur).
# Détection seulement : les données sont fournies avec l'application (bundle-data/), le moteur
# installé ne lit donc jamais les fichiers du jeu.
#   pyinstaller tools/engine.spec --distpath engine-dist/<win|mac> --workpath build-tmp
import sys
from PyInstaller.utils.hooks import collect_all

datas, binaries, hidden = [], [], []
if sys.platform == "win32":
    for pkg in ["dxcam", "comtypes", "winrt"]:
        d, b, h = collect_all(pkg)
        datas += d; binaries += b; hidden += h
    # sous-modules winrt utilisés par l'OCR (tooltip.py), importés paresseusement :
    # collect_all("winrt") peut les manquer (paquet namespace réparti sur plusieurs distributions)
    hidden += ["winrt.windows.media.ocr", "winrt.windows.globalization",
               "winrt.windows.graphics.imaging"]
elif sys.platform == "darwin":
    hidden += ["Quartz", "AppKit", "objc"]

hidden += ["detector", "osapi", "gamedata", "mss", "tooltip", "harvest"]

a = Analysis(["engine.py"], pathex=["."], binaries=binaries, datas=datas, hiddenimports=hidden,
             excludes=["tkinter", "matplotlib", "pytest", "IPython", "UnityPy", "PIL"], noarchive=False)
# le module vidéo d'OpenCV (ffmpeg, ~25 Mo) ne sert pas : on n'ouvre ni vidéo ni caméra
a.binaries = [b for b in a.binaries if "opencv_videoio_ffmpeg" not in b[0]]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="mr-engine", console=True,
          upx=False, target_arch=None)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="mr-engine")
