"""
Banc de test (« labo ») du détecteur : mesures reproductibles avant / après chaque changement.

Suites :
  cold      détection à froid sur captures synthétiques (monde, position, échelle, cadre, temps)
  track     séquences animées : glissements, zoom, redimensionnement, avec les icônes de
            l'overlay dessinées dans la capture (comme en vrai : l'écran capturé contient
            l'overlay, en retard d'une image) -> erreur image par image, temps
  video     rejoue les vidéos réelles (dossier Vidéos) et compare au recalage complet

Usage : python lab.py [cold|track|video|all] [--n 30] [--no-pollution]
"""
import argparse
import glob
import json
import os
import random
import sys
import time

import cv2
import numpy as np

import gamedata as g
import test_detector as T
from detector import Detector, load_worlds, load_cells

MASK = "--no-mask" not in sys.argv          # gommer les icônes de l'overlay (comparaison avant/après)
# vidéos de jeu à rejouer : motif de fichiers dans MR_LAB_VIDEOS (ex. "D:\captures\*.mp4")
VIDEOS = sorted(glob.glob(os.environ["MR_LAB_VIDEOS"])) if os.environ.get("MR_LAB_VIDEOS") else []


# ---------------------------------------------------------------- outils

class Icons:
    def __init__(self, res):
        self.res = {r["id"]: r for r in res["resources"]}
        self.cache = {}

    def get(self, rid, size):
        key = (rid, size)
        if key not in self.cache:
            p = os.path.join(g.CACHE, "icons", f"{self.res[rid]['iconId']}.png")
            im = cv2.imread(p, cv2.IMREAD_UNCHANGED)
            self.cache[key] = None if im is None else cv2.resize(im, (size, size), interpolation=cv2.INTER_AREA)
        return self.cache[key]


def draw_overlay(frame, st, cells, P, icons):
    """Dessine dans la capture ce que l'overlay afficherait pour l'état st (pollution réaliste)."""
    if not st or not st.get("ok"):
        return
    s, tx, ty = st["scale"], st["tx"], st["ty"]
    x, y, w, h = st["rect"]
    cw, ch = P["mapW"] * s, P["mapH"] * s
    H, W = frame.shape[:2]
    for c in cells:
        sx = (P["originX"] + c["x"] * P["mapW"]) * s + tx
        sy = (P["originY"] + c["y"] * P["mapH"]) * s + ty
        cx, cy = int(sx + cw / 2), int(sy + ch / 2)
        if not (x <= cx < x + w and y <= cy < y + h):
            continue
        rid = max(c["res"], key=lambda k: c["res"][k])
        if cw >= 14:
            size = int(min(22, ch * 0.95))
            ic = icons.get(int(rid), max(6, size))
            if ic is None or ic.shape[2] < 4:
                continue
            x0, y0 = cx - size // 2, cy - size // 2
            if x0 < 0 or y0 < 0 or x0 + size > W or y0 + size > H:
                continue
            a = ic[:, :, 3:4] / 255.0
            roi = frame[y0:y0 + size, x0:x0 + size]
            roi[:] = (roi * (1 - a) + ic[:, :, :3] * a).astype(np.uint8)
        else:
            cv2.circle(frame, (cx, cy), 3, (90, 190, 120), -1)


def proj_err(r, truth):
    """Écart (px écran) entre positions projetées, maximum sur 4 points du cadre vrai."""
    X, Y, w, h = truth["rect"]
    e = 0.0
    for a in (0.2, 0.8):
        for b in (0.2, 0.8):
            px, py = X + w * a, Y + h * b
            wx, wy = (px - truth["tx"]) / truth["scale"], (py - truth["ty"]) / truth["scale"]
            qx, qy = wx * r["scale"] + r["tx"], wy * r["scale"] + r["ty"]
            e = max(e, float(np.hypot(qx - px, qy - py)))
    return e


# ---------------------------------------------------------------- suites

def suite_cold(worlds, n, pollute, data):
    by_world, idx, res = data
    icons = Icons(res)
    random.seed(7); np.random.seed(7)
    pool = sorted(w for w in by_world if str(w) in idx and w in worlds)
    weights = [6 if w == 1 else 1 for w in pool]
    imgs = {}
    img = lambda w: imgs.setdefault(w, cv2.imread(os.path.join(g.CACHE, "worldmaps", f"{w}.png")))
    ok, times, errs = 0, [], []
    fails = {}
    for i in range(n):
        w = random.choices(pool, weights)[0]
        other = random.choice([v for v in pool if v != w])
        scene, truth = T.make_case(w, by_world[w], idx[str(w)], img(w), img(other))
        if pollute:
            draw_overlay(scene, dict(truth, ok=True), by_world[w], idx[str(w)], icons)
        det = Detector(worlds)
        t = time.perf_counter(); r = det.detect(scene); times.append((time.perf_counter() - t) * 1000)
        if r.get("ok") and r["world"] == w:
            e = proj_err(r, truth); errs.append(e)
            good = e < 0.2 * idx[str(w)]["mapW"] * truth["scale"] and T.iou(r["rect"], truth["rect"]) > 0.8
        else:
            good = False
        ok += good
        if not good:
            fails[w] = fails.get(w, 0) + 1
    return {"réussis": f"{ok}/{n}", "ms_médian": round(float(np.median(times))),
            "ms_max": round(max(times)), "écart_px_médian": round(float(np.median(errs)), 2) if errs else None,
            "échecs_par_monde": fails}


def render(img, s, tx, ty, rect, bg):
    """Capture : décor bg + minimap (carte projetée) dans rect, avec léger bruit."""
    frame = bg.copy()
    X, Y, w, h = rect
    M = np.float32([[s, 0, tx - X], [0, s, ty - Y]])
    mini = cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_AREA, borderValue=(20, 20, 20))
    frame[Y:Y + h, X:X + w] = mini
    cv2.rectangle(frame, (X - 3, Y - 3), (X + w + 2, Y + h + 2), (60, 50, 40), 3)
    return frame


def suite_track(worlds, n, pollute, data):
    """n séquences de 90 images : glissement, arrêt, zoom (palier), redimensionnement, glissement."""
    by_world, idx, res = data
    icons = Icons(res)
    cells = load_cells() if MASK else ({}, {})
    random.seed(11); np.random.seed(11)
    P = idx["1"]
    img = cv2.imread(os.path.join(g.CACHE, "worldmaps", "1.png"))
    bg_src = cv2.imread(os.path.join(g.CACHE, "worldmaps", "2.png"))
    errs, times, lost, phases = [], [], 0, {}
    for k in range(n):
        bg = cv2.resize(cv2.flip(bg_src[500:1400, 500:2100], 1), T.SCREEN)
        zooms = P["zooms"]
        zi = random.randrange(1, len(zooms))
        ui = random.uniform(0.8, 1.3)
        s = zooms[zi] * ui
        m = random.choice(by_world[1])
        X, Y = random.randint(900, 1150), random.randint(350, 480)
        rect = [X, Y, random.randint(300, 430), random.randint(250, 400)]
        cx = P["originX"] + (m["x"] + 0.5) * P["mapW"]
        cy = P["originY"] + (m["y"] + 0.5) * P["mapH"]
        tx, ty = X + rect[2] / 2 - s * cx, Y + rect[3] / 2 - s * cy
        det = Detector(worlds, cells)
        clock = [0.0]
        det.clock = lambda: clock[0]                          # horloge simulée : 30 images/s
        shown = None                                          # état affiché (pollution, 1 image de retard)
        # glissement vers l'intérieur de la carte (sinon la minimap sort de l'image du monde : vide)
        vx = -abs(random.uniform(4, 14)) * np.sign(img.shape[1] / 2 - cx)
        vy = -abs(random.uniform(3, 10)) * np.sign(img.shape[0] / 2 - cy)
        for f in range(90):
            phase = "glisse" if f < 25 else "arrêt" if f < 40 else "zoom" if f < 55 else "cadre" if f < 70 else "glisse2"
            if phase in ("glisse", "glisse2"):
                tx += vx; ty += vy
            elif phase == "zoom" and f == 40:                 # palier de zoom, centré sur la minimap
                c0 = ((X + rect[2] / 2 - tx) / s, (Y + rect[3] / 2 - ty) / s)
                s = zooms[zi - 1] * ui
                tx, ty = X + rect[2] / 2 - s * c0[0], Y + rect[3] / 2 - s * c0[1]
            elif phase == "cadre" and f < 64:                 # le joueur agrandit le panneau
                rect = [rect[0] - 4, rect[1] - 3, rect[2] + 4, rect[3] + 3]
            frame = render(img, s, tx, ty, rect, bg)
            if pollute:
                draw_overlay(frame, shown, by_world[1], P, icons)
            det.shown = shown if MASK else None
            clock[0] += 1 / 30
            t = time.perf_counter(); r = det.step(frame); dt = (time.perf_counter() - t) * 1000
            times.append(dt)
            truth = {"scale": s, "tx": tx, "ty": ty, "rect": rect}
            if r.get("ok") and r["world"] == 1:
                e = proj_err(r, truth)
                errs.append(e)
                phases.setdefault(phase, []).append(e)
            else:
                lost += 1
                phases.setdefault(phase, []).append(999)
                if "-v" in sys.argv:
                    print(f"  séquence {k} image {f} ({phase}) perdue : zoom {zooms[zi]}->{zooms[zi-1]} "
                          f"ui {ui:.2f} cadre {rect} raison {r.get('reason')}", file=sys.stderr)
            # comme l'overlay : le dernier bon état reste affiché 1,5 s après une perte
            if r.get("ok"):
                shown, shown_at = r, f
            elif shown is not None and f - shown_at > 45:
                shown = None
    pct = lambda v, q: round(float(np.percentile(v, q)), 1)
    return {"images": len(times), "perdues": lost, "ms_médian": pct(times, 50), "ms_p95": pct(times, 95),
            "écart_px_médian": pct(errs, 50), "écart_px_p95": pct(errs, 95),
            "par_phase_p90": {p: pct(v, 90) for p, v in phases.items()}}


def suite_video(worlds):
    out = {}
    for path in sorted(VIDEOS):
        live, ref = Detector(worlds), Detector(worlds)
        cap = cv2.VideoCapture(path)
        i, times, errs, lost, first = 0, [], [], 0, None
        while True:
            ok, f = cap.read()
            if not ok:
                break
            frame = np.ascontiguousarray(f[23:1032])
            t = time.perf_counter(); r = live.step(frame); times.append((time.perf_counter() - t) * 1000)
            if r.get("ok") and first is None:
                first = round(times[-1])
            lost += not r.get("ok")
            if i % 10 == 0 and r.get("ok"):
                ref.last = None
                gref = ref.detect(frame)
                if gref.get("ok") and gref["world"] == r["world"]:
                    errs.append(proj_err(r, gref | {"rect": r["rect"]}))
            i += 1
        out[os.path.basename(path)] = {
            "images": i, "sans_détection": lost, "1re_détection_ms": first,
            "ms_médian": round(float(np.median(times)), 1), "ms_p95": round(float(np.percentile(times, 95)), 1),
            "écart_px_p95": round(float(np.percentile(errs, 95)), 1) if errs else None,
            "écart_px_max": round(max(errs), 1) if errs else None}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("suite", nargs="?", default="all")
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--no-pollution", action="store_true")
    ap.add_argument("--no-mask", action="store_true")
    ap.add_argument("-v", action="store_true", help="détail des images perdues")
    a = ap.parse_args()
    worlds = load_worlds()
    by_world, idx = T.load_maps()
    res = json.load(open(os.path.join(g.CACHE, "resources.json"), encoding="utf-8"))
    data = (by_world, idx, res)
    pol = not a.no_pollution
    report = {}
    if a.suite in ("cold", "all"):
        report["cold"] = suite_cold(worlds, a.n, pol, data)
    if a.suite in ("track", "all"):
        report["track"] = suite_track(worlds, max(3, a.n // 6), pol, data)
    if a.suite in ("video", "all"):
        report["video"] = suite_video(worlds)
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
