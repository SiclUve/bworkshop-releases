"""Calibration à la main : 2 clics, recalage sur le damier du sol, réglage fin au clavier."""
import random

import numpy as np

from geometry import IsoMap


_OFF = [(a, b) for a in np.linspace(-0.9, 0.9, 9) for b in np.linspace(-0.9, 0.9, 9) if abs(a) + abs(b) <= 0.91]
_OFF_ARR = np.array(_OFF)


def checker_score(rgb, geo, cells):
    """De 0 à 1 : à quel point les cases paires et impaires de cette grille ont deux teintes distinctes, jusqu'à leurs
    bords (une grille décalée perd les bords). Valeurs bornées : les objets posés sur le sol comptent peu."""
    h, w = rgb.shape[:2]
    cells = cells if isinstance(cells, np.ndarray) else np.asarray(cells)
    x = geo.ox + cells[:, 1] * geo.ux + cells[:, 0] * geo.vx
    y = geo.oy + cells[:, 1] * geo.uy + cells[:, 0] * geo.vy
    mx, my = geo.tile_w / 2, geo.tile_h / 2
    ok = (x > mx) & (y > my) & (x < w - mx - 1) & (y < h - my - 1)
    par = cells[ok].sum(axis=1) % 2 == 1
    if ok.sum() < 30 or par.all() or not par.any():
        return 0.0
    px = (x[ok][:, None] + _OFF_ARR[:, 0] * mx).astype(int)
    py = (y[ok][:, None] + _OFF_ARR[:, 1] * my).astype(int)
    v = rgb[py, px].astype(float).sum(axis=2)
    a, b = np.median(v[par]), np.median(v[~par])
    gap = abs(a - b)
    if gap < 6:
        return 0.0
    sign = np.where(par == (a > b), 1.0, -1.0)[:, None]
    return float((sign * np.clip((v - (a + b) / 2) / (gap / 2), -1, 1)).mean())


MIN_SCORE = 0.24          # vidéos de Dofus 3 (éclairage inégal, interface) : 0,27 à 0,35


def refine(rgb, geo, cells, anchor=None, steps=(0.12, 0.05, 0.02, 0.008)):
    """Ajuste échelle et position sur le damier, en restant à moins d'un tiers de case des clics."""
    ar, ac = anchor or cells[len(cells) // 2]
    arr = np.asarray(cells)
    x0, y0 = geo.cell_xy(ar, ac)
    s0 = geo.tile_w / 2
    best, bs = geo, checker_score(rgb, geo, arr)
    for pas in steps:                                  # en demi-cases
        for _ in range(8):
            cur, cs = best, bs
            px, py = best.cell_xy(ar, ac)
            s = best.tile_w / 2
            for ds in (-1, 0, 1):
                for ex in (-1, 0, 1):
                    for ey in (-1, 0, 1):
                        qx, qy, qs = px + ex * s0 * pas, py + ey * s0 * pas / 2, s * (1 + ds * pas * 0.08)
                        if abs(qx - x0) > 0.35 * s0 or abs(qy - y0) > 0.2 * s0 or abs(qs / s0 - 1) > 0.03:
                            continue
                        g = make(qx, qy, qs, ar, ac)
                        v = checker_score(rgb, g, arr)
                        if v > cs + 1e-9:
                            cur, cs = g, v
            if cs <= bs:
                break
            best, bs = cur, cs
    return (best, bs) if bs >= MIN_SCORE else (geo, 0.0)      # pas de damier net : on garde les clics


def make(px, py, s, r, c):
    """Grille iso 2:1 : la case (r, c) au point (px, py), demi-largeur de case s."""
    return IsoMap(px - (c - r) * s, py - (c + r) * s / 2, s, s / 2, -s, s / 2)


def from_free_cell(rgb, cell, p1, p2, cells, tile_range=(28, 260)):
    """Le 2e clic est au centre d'une case quelconque : on cherche quel écart (en cases) donne le meilleur damier."""
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    if abs(dx) < 40:
        return None
    found = []
    # tri rapide sur un quart des cases (étapes grossières), puis réglage complet des 2 meilleures
    few = random.Random(0).sample(list(cells), max(60, len(cells) // 4)) if len(cells) > 60 else list(cells)
    for u in range(2, 40):
        s = abs(dx) / u
        if not tile_range[0] <= 2 * s <= tile_range[1]:
            continue
        v = round(dy / (s / 2))
        if (u + v) % 2:
            v += 1 if dy / (s / 2) > v else -1
        if abs(dy - v * s / 2) > 0.5 * s:
            continue
        g, k = refine(rgb, make(p1[0], p1[1], s, *cell), few, anchor=cell, steps=(0.12, 0.05))
        if k:
            found.append((k, u, g))
    found.sort(key=lambda t: -t[0])
    full = [refine(rgb, g, cells, anchor=cell) for _, _, g in found[:2]]
    full = [(k, n, g) for n, (g, k) in enumerate(full) if k]
    return max(full)[2] if full else None


def fit_room(rgb, geo, cells, reach=4):
    """Recale la salle d'un nombre entier de cases d'après le sol visible (utile si le 1er clic n'est pas la case
    attendue). Renvoie (grille, décalage (dr, dc), accord 0..1) ; décalage (0, 0) si rien de net."""
    h, w = rgb.shape[:2]
    cells = np.asarray(cells)
    mx, my = geo.tile_w / 2, geo.tile_h / 2
    off = np.array([(a, b) for a, b in _OFF if abs(a) + abs(b) <= 0.6]) * (mx, my)

    def tones(c):
        x, y = geo.ox + c[:, 1] * geo.ux + c[:, 0] * geo.vx, geo.oy + c[:, 1] * geo.uy + c[:, 0] * geo.vy
        ok = (x > mx) & (y > my) & (x < w - mx - 1) & (y < h - my - 1)
        px = (x[ok][:, None] + off[:, 0]).astype(int)
        py = (y[ok][:, None] + off[:, 1]).astype(int)
        return c[ok], rgb[py, px].astype(int)

    c, v = tones(cells)
    if len(c) < 30:
        return geo, (0, 0), 0.0
    par = c.sum(axis=1) % 2
    tone = [np.median(np.median(v[par == k], axis=1), axis=0) for k in (0, 1)]
    m = 2 * reach
    r0, c0 = cells.min(axis=0) - m
    r1, c1 = cells.max(axis=0) + m
    area = np.array([(r, k) for r in range(r0, r1 + 1) for k in range(c0, c1 + 1)])
    area, v = tones(area)
    t = np.array(tone)[area.sum(axis=1) % 2]
    floor = (np.abs(v - t[:, None, :]).max(axis=2) <= 14).mean(axis=1) >= 0.5
    room = {tuple(x) for x in cells}
    res = []
    for dr in range(-reach, reach + 1):
        for dc in range(-reach, reach + 1):
            inside = np.array([(r - dr, k - dc) in room for r, k in area])
            near = inside | np.array([any((r - dr + i, k - dc + j) in room for i in (-2, 0, 2) for j in (-2, 0, 2))
                                      for r, k in area])
            res.append((float((inside == floor)[near].mean()), -abs(dr) - abs(dc), dr, dc))
    res.sort(reverse=True)
    best = res[0]
    zero = next(x for x in res if x[2] == x[3] == 0)
    if best[0] < 0.85 or best[0] - zero[0] < 0.015:
        return geo, (0, 0), zero[0]
    x, y = geo.cell_xy(best[2], best[3])
    return make(x, y, geo.tile_w / 2, 0, 0), (best[2], best[3]), best[0]
