"""
Banc d'essai du détecteur sur des captures synthétiques.

Chaque cas : une "minimap" = morceau de la carte d'un monde, à un zoom de jeu (paliers
du jeu) multiplié par une échelle d'interface, dans un rectangle de taille variable,
avec assombrissement, bruit, icônes parasites et compression JPEG, collée dans une fausse
scène de jeu (morceau d'une autre carte + bruit). On compare au résultat attendu.

Usage : python test_detector.py [nombre_de_cas] [--save]
"""
import json
import os
import random
import sys
import time

import cv2
import numpy as np

import gamedata as g
from detector import Detector, load_worlds

random.seed(7)
np.random.seed(7)
OUT = os.path.join(g.CACHE, "detector_tests")
SCREEN = (1600, 900)


def load_maps():
    res = json.load(open(os.path.join(g.CACHE, "resources.json"), encoding="utf-8"))
    idx = json.load(open(os.path.join(g.CACHE, "worldmaps", "index.json")))
    by_world = {}
    for m in res["maps"]:
        by_world.setdefault(m["world"], []).append(m)
    return by_world, idx


def make_case(world, maps, P, img, scene_src):
    zoom = random.choice(P.get("zooms", [1.0]))
    ui = random.uniform(0.75, 1.5)
    s = zoom * ui                                   # px écran par px carte (zoom 1.0)
    w, h = random.randint(220, 520), random.randint(170, 420)
    m = random.choice(maps)
    cx = P["originX"] + (m["x"] + 0.5) * P["mapW"] + random.uniform(-1, 1) * P["mapW"]
    cy = P["originY"] + (m["y"] + 0.5) * P["mapH"] + random.uniform(-1, 1) * P["mapH"]
    # minimap : écran = s * carte + t, centrée sur (cx, cy)
    tx, ty = w / 2 - s * cx, h / 2 - s * cy
    M = np.float32([[s, 0, tx], [0, s, ty]])
    mini = cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_AREA, borderValue=(20, 20, 20))
    # rendu "jeu" : légère baisse de contraste, teinte, bruit, icônes, joueur
    mini = cv2.convertScaleAbs(mini, alpha=random.uniform(0.8, 1.05), beta=random.uniform(-15, 10))
    for _ in range(random.randint(3, 12)):
        p = (random.randint(0, w - 1), random.randint(0, h - 1))
        cv2.circle(mini, p, random.randint(4, 9), tuple(int(c) for c in np.random.randint(0, 255, 3)), -1)
    cv2.circle(mini, (w // 2, h // 2), 7, (0, 200, 255), -1)
    mini = np.clip(mini.astype(np.int16) + np.random.normal(0, 4, mini.shape), 0, 255).astype(np.uint8)

    # scène (décor de jeu) : morceau d'une autre carte retourné en miroir et tourné, pour
    # qu'il ne soit pas lui-même une carte du monde reconnaissable (dans le jeu, le décor
    # est la scène isométrique, pas une carte du monde) ; agrandi, + bruit
    sh, sw = scene_src.shape[:2]
    sx, sy = random.randint(0, max(0, sw - 900)), random.randint(0, max(0, sh - 900))
    patch = cv2.flip(scene_src[sy:sy + 900, sx:sx + 900], 1)
    R = cv2.getRotationMatrix2D((patch.shape[1] / 2, patch.shape[0] / 2), random.uniform(25, 65), 1.4)
    patch = cv2.warpAffine(patch, R, (patch.shape[1], patch.shape[0]), borderMode=cv2.BORDER_REFLECT)
    scene = cv2.resize(patch[225:675, 50:850], SCREEN, interpolation=cv2.INTER_LINEAR)
    scene = np.clip(scene.astype(np.int16) + np.random.normal(0, 6, scene.shape), 0, 255).astype(np.uint8)
    X = random.randint(10, SCREEN[0] - w - 10)
    Y = random.randint(10, SCREEN[1] - h - 10)
    cv2.rectangle(scene, (X - 3, Y - 3), (X + w + 2, Y + h + 2), (60, 50, 40), 3)
    scene[Y:Y + h, X:X + w] = mini
    ok, enc = cv2.imencode(".jpg", scene, [cv2.IMWRITE_JPEG_QUALITY, 85])
    scene = cv2.imdecode(enc, cv2.IMREAD_COLOR)
    truth = {"world": world, "scale": s, "tx": tx + X, "ty": ty + Y, "rect": [X, Y, w, h],
             "zoom": zoom, "ui": round(ui, 2)}
    return scene, truth


def iou(a, b):
    ax1, ay1, bx1, by1 = a[0] + a[2], a[1] + a[3], b[0] + b[2], b[1] + b[3]
    ix = max(0, min(ax1, bx1) - max(a[0], b[0]))
    iy = max(0, min(ay1, by1) - max(a[1], b[1]))
    inter = ix * iy
    return inter / (a[2] * a[3] + b[2] * b[3] - inter)


def main() -> int:
    n = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 40
    save = "--save" in sys.argv
    os.makedirs(OUT, exist_ok=True)
    by_world, idx = load_maps()
    worlds = load_worlds()
    images = {}

    def img(w):
        if w not in images:
            images[w] = cv2.imread(os.path.join(g.CACHE, "worldmaps", f"{w}.png"))
        return images[w]

    pool = [w for w in by_world if str(w) in idx and w in worlds]
    weights = [6 if w == 1 else 1 for w in pool]
    stats = []
    only = int(sys.argv[sys.argv.index("--case") + 1]) if "--case" in sys.argv else None
    for i in range(n):
        world = random.choices(pool, weights)[0]
        other = random.choice([w for w in pool if w != world])
        scene, truth = make_case(world, by_world[world], idx[str(world)], img(world), img(other))
        if only is not None and i != only:
            continue
        det = Detector(worlds)                       # détection "à froid" (sans suivi)
        r = det.detect(scene)
        if only is not None and getattr(det, "debug_ok", None) is not None:
            dbg = scene.copy()
            dbg[det.debug_ok] = (dbg[det.debug_ok] * 0.4 + np.array([0, 255, 0]) * 0.6).astype(np.uint8)
            X, Y, w, h = truth["rect"]
            cv2.rectangle(dbg, (X, Y), (X + w, Y + h), (255, 255, 255), 1)
            c = det.debug_core
            cv2.rectangle(dbg, (c[0], c[1]), (c[2], c[3]), (255, 80, 0), 2)
            if r.get("ok"):
                x, y, w2, h2 = r["rect"]
                cv2.rectangle(dbg, (x, y), (x + w2, y + h2), (0, 0, 255), 2)
            cv2.imwrite(os.path.join(OUT, f"debug_{i:03d}.jpg"), dbg)
            print("vérité", truth["rect"], "cœur", c, "résultat", r.get("rect"))
        ok_world = r.get("ok") and r["world"] == world
        if ok_world:
            # erreur de position, mesurée au centre de la minimap, en maps
            X, Y, w, h = truth["rect"]
            cx_s, cy_s = X + w / 2, Y + h / 2
            true_c = ((cx_s - truth["tx"]) / truth["scale"], (cy_s - truth["ty"]) / truth["scale"])
            pred_c = ((cx_s - r["tx"]) / r["scale"], (cy_s - r["ty"]) / r["scale"])
            P = idx[str(world)]
            err = max(abs(true_c[0] - pred_c[0]) / P["mapW"], abs(true_c[1] - pred_c[1]) / P["mapH"])
            serr = abs(r["scale"] / truth["scale"] - 1)
            ov = iou(r["rect"], truth["rect"])
        else:
            err, serr, ov = 99, 99, 0
        good = ok_world and err < 0.2 and serr < 0.03 and ov > 0.8
        stats.append({"good": good, "err": err, "serr": serr, "iou": ov, "ms": r.get("ms"), **truth,
                      "found": r.get("world"), "inliers": r.get("inliers")})
        print(f"{i:3d} monde {world:>2} zoom {truth['zoom']:<4} ui {truth['ui']:<4} "
              f"{truth['rect'][2]}x{truth['rect'][3]} -> "
              f"{'OK ' if good else 'RATÉ'} monde={r.get('world')} err={err:.2f} map, "
              f"échelle {serr * 100:.1f} %, IoU {ov:.2f}, {r.get('inliers')} pts, {r.get('ms')} ms")
        if save or not good:
            vis = scene.copy()
            X, Y, w, h = truth["rect"]
            cv2.rectangle(vis, (X, Y), (X + w, Y + h), (0, 255, 0), 2)
            if r.get("ok"):
                x, y, w2, h2 = r["rect"]
                cv2.rectangle(vis, (x, y), (x + w2, y + h2), (0, 0, 255), 2)
            core = getattr(det, "debug_core", None)
            if core:
                cv2.rectangle(vis, (core[0], core[1]), (core[2], core[3]), (255, 80, 0), 1)
            cv2.imwrite(os.path.join(OUT, f"case_{i:03d}_{'ok' if good else 'fail'}.jpg"), vis)

    good = sum(s["good"] for s in stats)
    ms = sorted(s["ms"] for s in stats if s["ms"] is not None)
    print(f"\n{good}/{n} réussis ; temps médian {ms[len(ms) // 2]} ms, max {ms[-1]} ms")
    json.dump(stats, open(os.path.join(OUT, "results.json"), "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
