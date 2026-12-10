"""
Extrait (lecture seule) toutes les tuiles des cartes du monde du jeu
vers cache/worldmap/<numéro>_<path_id>.png.
"""
import os
import sys


import gamedata as g

UnityPy = g.unitypy()

BUNDLE = os.path.join(g.CONTENT, "Picto", "Worldmaps", "worldmap_assets_.bundle")


def main() -> int:
    out = os.path.join(g.CACHE, "worldmap")
    os.makedirs(out, exist_ok=True)
    n = 0
    for obj in UnityPy.load(BUNDLE).objects:
        if obj.type.name == "Texture2D":
            tex = obj.read()
            tex.image.save(os.path.join(out, f"{tex.m_Name}_{obj.path_id}.png"))
            n += 1
    print(f"{n} tuiles -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
