"""
Test du moteur empaqueté (intégration continue) : fabrique des captures de minimap à partir
des données embarquées, les passe au moteur construit (`mr-engine image`) et vérifie qu'il
reconnaît le bon monde au bon endroit.

  MR_CACHE=bundle-data python tools/ci_smoke.py <chemin de mr-engine> [nombre]
"""
import json
import os
import random
import subprocess
import sys
import tempfile

import cv2

import gamedata as g
import test_detector as T


def main() -> int:
    engine = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 12
    by_world, idx = T.load_maps()
    img1 = cv2.imread(os.path.join(g.CACHE, "worldmaps", "1.png"))
    other_w = next(w for w in by_world if w != 1 and str(w) in idx)
    other = cv2.imread(os.path.join(g.CACHE, "worldmaps", f"{other_w}.png"))
    good = 0
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(n):
            scene, truth = T.make_case(1, by_world[1], idx["1"], img1, other)
            p = os.path.join(tmp, f"case{i}.png")
            cv2.imwrite(p, scene)
            out = subprocess.run([engine, "image", p], capture_output=True, text=True, timeout=180,
                                 env=dict(os.environ, MR_CACHE=g.CACHE))
            try:
                r = json.loads(out.stdout.strip().splitlines()[-1])
            except (ValueError, IndexError):
                print(f"{i}: sortie illisible\n{out.stdout[-500:]}\n{out.stderr[-2000:]}")
                continue
            P = idx["1"]
            ok = r.get("ok") and r.get("world") == 1
            if ok:
                X, Y, w, h = truth["rect"]
                cx, cy = X + w / 2, Y + h / 2
                ex = abs((cx - truth["tx"]) / truth["scale"] - (cx - r["tx"]) / r["scale"]) / P["mapW"]
                ey = abs((cy - truth["ty"]) / truth["scale"] - (cy - r["ty"]) / r["scale"]) / P["mapH"]
                ok = max(ex, ey) < 0.3
            good += bool(ok)
            print(f"{i}: {'OK' if ok else 'RATÉ'} monde={r.get('world')} {r.get('inliers')} pts {r.get('ms')} ms")
    print(f"{good}/{n} réussis")
    return 0 if good >= n * 0.7 else 1


if __name__ == "__main__":
    random.seed(11)
    sys.exit(main())
