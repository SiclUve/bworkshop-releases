"""
Découpe chaque carte assemblée (cache/worldmaps/<monde>.png) en tuiles web
cache/tiles/<monde>/<niveau>/<col>_<row>.webp, niveau n = image réduite de 2^n,
jusqu'à ce qu'elle tienne dans une tuile. Écrit cache/tiles/<monde>/meta.json.
"""
import json
import os
import sys

from PIL import Image

import gamedata as g

Image.MAX_IMAGE_PIXELS = None
TILE = 512


def cut(world: str):
    src = Image.open(os.path.join(g.CACHE, "worldmaps", f"{world}.png")).convert("RGB")
    root = os.path.join(g.CACHE, "tiles", world)
    img, lvl = src, 0
    while True:
        d = os.path.join(root, str(lvl))
        os.makedirs(d, exist_ok=True)
        cols, rows = -(-img.width // TILE), -(-img.height // TILE)
        for c in range(cols):
            for r in range(rows):
                box = (c * TILE, r * TILE, min(img.width, (c + 1) * TILE), min(img.height, (r + 1) * TILE))
                img.crop(box).save(os.path.join(d, f"{c}_{r}.webp"), quality=82)
        if max(img.size) <= TILE:
            break
        img = img.resize((max(1, img.width // 2), max(1, img.height // 2)), Image.LANCZOS)
        lvl += 1
    with open(os.path.join(root, "meta.json"), "w") as f:
        json.dump({"width": src.width, "height": src.height, "tile": TILE, "levels": lvl + 1}, f)
    print(f"monde {world} : {src.width}x{src.height}, {lvl + 1} niveaux")


def main() -> int:
    with open(os.path.join(g.CACHE, "worldmaps", "index.json")) as f:
        worlds = sys.argv[1:] or list(json.load(f))
    for w in worlds:
        cut(w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
