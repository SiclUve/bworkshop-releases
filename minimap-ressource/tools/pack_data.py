"""
Prépare les données embarquées dans l'application (dossier bundle-data/ à la racine du projet),
à partir du cache construit par `python engine.py setup`.

Ne garde que ce qui sert à l'exécution :
- resources.json (ressources, noms FR/EN, maps) ;
- worldmaps/index.json et les cartes assemblées, en niveaux de gris (le détecteur ne lit que ça) ;
- features/*.npz (points de repère) ;
- icons/*.png des ressources présentes.
"""
import json
import os
import shutil
import sys

import cv2

import gamedata as g

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bundle-data")


def main() -> int:
    src = g.CACHE
    shutil.rmtree(OUT, ignore_errors=True)
    for d in ("worldmaps", "features", "icons"):
        os.makedirs(os.path.join(OUT, d))
    res = json.load(open(os.path.join(src, "resources.json"), encoding="utf-8"))
    shutil.copy(os.path.join(src, "resources.json"), OUT)
    index = json.load(open(os.path.join(src, "worldmaps", "index.json")))
    shutil.copy(os.path.join(src, "worldmaps", "index.json"), os.path.join(OUT, "worldmaps"))
    for w in index:
        img = cv2.imread(os.path.join(src, "worldmaps", f"{w}.png"), cv2.IMREAD_GRAYSCALE)
        if img is None:
            continue
        cv2.imwrite(os.path.join(OUT, "worldmaps", f"{w}.png"), img, [cv2.IMWRITE_PNG_COMPRESSION, 9])
        f = os.path.join(src, "features", f"{w}.npz")
        if os.path.exists(f):
            shutil.copy(f, os.path.join(OUT, "features"))
    for r in res["resources"]:
        f = os.path.join(src, "icons", f"{r['iconId']}.png")
        if os.path.exists(f):
            shutil.copy(f, os.path.join(OUT, "icons"))
    with open(os.path.join(OUT, "setup.json"), "w") as f:
        json.dump({"version": 2, "bundled": True}, f)
    size = sum(os.path.getsize(os.path.join(r, n)) for r, _, fs in os.walk(OUT) for n in fs)
    print(f"{len(index)} cartes, {len(res['resources'])} ressources -> {os.path.abspath(OUT)} ({size / 2**20:.0f} Mo)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
