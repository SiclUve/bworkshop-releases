"""
Contrôle visuel de la projection : dessine le contour de toutes les maps connues du jeu
(et en vert celles qui ont des ressources) sur la carte de chaque monde.
Sortie : cache/checks/<monde>.jpg
"""
import json
import os
import sys

from PIL import Image, ImageDraw

import gamedata as g

Image.MAX_IMAGE_PIXELS = None


def main() -> int:
    index = json.load(open(os.path.join(g.CACHE, "worldmaps", "index.json")))
    res = json.load(open(os.path.join(g.CACHE, "resources.json"), encoding="utf-8"))
    with_res = {(m["world"], m["x"], m["y"]) for m in res["maps"]}
    all_maps = g.rows("mapsinformation")
    out_dir = os.path.join(g.CACHE, "checks")
    os.makedirs(out_dir, exist_ok=True)
    for wid in sys.argv[1:] or list(index):
        p = index[wid]
        img = Image.open(os.path.join(g.CACHE, "worldmaps", f"{wid}.png")).convert("RGB")
        f = min(1.0, 1400 / max(img.size))
        img = img.resize((int(img.width * f), int(img.height * f)))
        d = ImageDraw.Draw(img)
        n = 0
        for m in all_maps:
            if str(m.get("worldMap")) != wid:
                continue
            x0 = (p["originX"] + m["posX"] * p["mapW"]) * f
            y0 = (p["originY"] + m["posY"] * p["mapH"]) * f
            green = (int(wid), m["posX"], m["posY"]) in with_res
            d.rectangle([x0, y0, x0 + p["mapW"] * f - 1, y0 + p["mapH"] * f - 1],
                        outline=(40, 220, 60) if green else (230, 30, 30), width=2 if green else 1)
            n += 1
        img.save(os.path.join(out_dir, f"{wid}.jpg"), quality=85)
        print(f"monde {wid} : {n} maps dessinées")
    return 0


if __name__ == "__main__":
    sys.exit(main())
