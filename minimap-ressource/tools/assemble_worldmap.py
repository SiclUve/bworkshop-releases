"""
Assemble les cartes du monde à partir des tuiles extraites dans le cache.

- Entrées : cache/worldmap/<num>_<pathid>.png (tuiles) et cache/worldmap/catalog.json
  (path_id -> monde, zoom, numéro), produit par worldmap_catalog.py
- Sorties : cache/worldmaps/<monde>.png + cache/worldmaps/index.json (hors du projet)

Pour chaque monde on prend le plus grand zoom disponible. Les tuiles sont numérotées
1..N ligne par ligne ; la largeur de la grille se lit sur les tuiles elles-mêmes
(la dernière colonne est plus étroite), à défaut sur la table WorldMapsDataRoot.

Usage : python assemble_worldmap.py [monde ...]   (défaut : mondes ayant des ressources)
"""
import glob
import json
import math
import os
import sys
from collections import defaultdict

from PIL import Image

import gamedata as g

TILE = 1024
TILES_DIR = os.path.join(g.CACHE, "worldmap")
OUT_DIR = os.path.join(g.CACHE, "worldmaps")


def load_sets():
    """(monde, zoom) -> {numéro: (chemin, (l, h))}"""
    with open(os.path.join(TILES_DIR, "catalog.json")) as f:
        cat = json.load(f)
    sets = defaultdict(dict)
    for p in glob.glob(os.path.join(TILES_DIR, "*.png")):
        pid = os.path.splitext(os.path.basename(p))[0].split("_", 1)[1]
        info = cat.get(pid)
        if info:
            with Image.open(p) as im:
                sets[(info["world"], info["scale"])][info["tile"]] = (p, im.size)
    return sets


def columns(tiles, world, scale):
    n = len(tiles)
    # 1) la première tuile plus étroite que 1024 ferme la première ligne
    for i in range(1, n + 1):
        if tiles[i][1][0] < TILE:
            if n % i == 0:
                return i
            break
    # 2) sinon, la table du jeu
    c = math.ceil(round(world["totalWidth"] * scale) / TILE)
    return c if c and n % c == 0 else None


def assemble(world, tiles, scale):
    n = len(tiles)
    if sorted(tiles) != list(range(1, n + 1)):
        return None, "numérotation incomplète"
    cols = columns(tiles, world, scale)
    if not cols:
        return None, "largeur de grille introuvable"
    rows = n // cols
    W = sum(tiles[c + 1][1][0] for c in range(cols))
    H = sum(tiles[r * cols + 1][1][1] for r in range(rows))
    out = Image.new("RGB", (W, H))
    y = 0
    for r in range(rows):
        x = 0
        for c in range(cols):
            p, (w, h) = tiles[r * cols + c + 1]
            out.paste(Image.open(p).convert("RGB"), (x, y))
            x += w
        y += tiles[r * cols + 1][1][1]
    return out, f"zoom {scale}, {cols}x{rows} tuiles"


def main() -> int:
    worlds = {w["id"]: w for w in g.rows("worldmaps")}
    sets = load_sets()
    if len(sys.argv) > 1:
        wanted = [int(a) for a in sys.argv[1:]]
    else:
        with open(os.path.join(g.CACHE, "resources.json"), encoding="utf-8") as f:
            wanted = sorted({m["world"] for m in json.load(f)["maps"]})
    os.makedirs(OUT_DIR, exist_ok=True)
    index_path = os.path.join(OUT_DIR, "index.json")
    index = json.load(open(index_path)) if os.path.exists(index_path) else {}

    for wid in wanted:
        w = worlds.get(wid)
        scales = sorted((s for (ww, s) in sets if ww == wid), reverse=True)
        if not w or not scales:
            print(f"monde {wid} : pas de carte")
            continue
        scale = scales[0]
        img, note = assemble(w, sets[(wid, scale)], scale)
        if img is None:
            print(f"monde {wid} : échec, {note}")
            continue
        img.save(os.path.join(OUT_DIR, f"{wid}.png"))
        # projection exprimée dans les pixels de l'image produite (zoom appliqué)
        index[str(wid)] = {
            "zoom": scale, "zooms": scales, "width": img.width, "height": img.height,
            "originX": w["origineX"] * scale, "originY": w["origineY"] * scale,
            "mapW": w["mapWidth"] * scale, "mapH": w["mapHeight"] * scale,
        }
        print(f"monde {wid} : {img.width}x{img.height}, {note} (zooms dispo {scales})")
    with open(index_path, "w") as f:
        json.dump(index, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
