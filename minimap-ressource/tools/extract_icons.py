"""
Extrait du jeu (lecture seule) les icônes des ressources listées dans cache/resources.json
vers cache/icons/<iconId>.png.
"""
import json
import os
import sys


import gamedata as g

UnityPy = g.unitypy()

BUNDLE = os.path.join(g.CONTENT, "Picto", "Items", "item_assets_2x.bundle")


def main() -> int:
    with open(os.path.join(g.CACHE, "resources.json"), encoding="utf-8") as f:
        wanted = {str(r["iconId"]) for r in json.load(f)["resources"] if r.get("iconId")}
    out_dir = os.path.join(g.CACHE, "icons")
    os.makedirs(out_dir, exist_ok=True)

    env = UnityPy.load(BUNDLE)
    done = set()
    for path, obj in env.container.items():
        name = os.path.splitext(os.path.basename(path))[0]
        if name in wanted and name not in done and obj.type.name in ("Texture2D", "Sprite"):
            obj.read().image.save(os.path.join(out_dir, f"{name}.png"))
            done.add(name)
    missing = wanted - done
    print(f"{len(done)} icônes extraites, {len(missing)} manquantes {sorted(missing)[:10]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
