"""Fabrique icon.ico (Windows) à partir de assets/ui/app/app_icon.png. Lancer : python make_icon.py"""
from pathlib import Path

from PIL import Image

here = Path(__file__).resolve().parent
img = Image.open(here / "assets" / "ui" / "app" / "app_icon.png").convert("RGBA").resize((256, 256), Image.LANCZOS)
img.save(here / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("icon.ico écrit")
