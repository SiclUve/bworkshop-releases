"""Lecture des souffles : anneau orange au pied de chacun, puis tête sombre (Wukin) ou claire (Wukang).

Réglé sur des vidéos Dofus 3 (anneau orange des adversaires). Les cases mal lues se corrigent à la main.
"""
import numpy as np

from . import rules as J

_TH = np.linspace(0, 2 * np.pi, 72, endpoint=False)


def ring(mask, geo, cell):
    """Part de l'anneau visible autour de la case (0 à 1)."""
    x, y = geo.cell_xy(*cell)
    hw, hh = geo.tile_w / 2, geo.tile_h / 2
    h, w = mask.shape
    best = 0.0
    for k in np.linspace(0.52, 0.80, 8):
        px = np.rint(x + np.cos(_TH) * k * hw).astype(int)
        py = np.rint(y + np.sin(_TH) * k * hh).astype(int)
        hit = np.zeros(len(_TH), bool)
        for d in (-1, 0, 1):
            ok = (px >= 0) & (px < w) & (py + d >= 0) & (py + d < h)
            hit[ok] |= mask[py[ok] + d, px[ok]]
        best = max(best, float(hit.mean()))
    return best


def head(lum, geo, cell):
    """Part sombre là où se trouve la tête du souffle, ou None hors de l'écran."""
    x, y = geo.cell_xy(*cell)
    hw, hh = geo.tile_w / 2, geo.tile_h / 2
    h, w = lum.shape
    y0, y1 = (int(min(h, max(0, y + k * hh))) for k in (-3.4, -1.7))
    x0, x1 = (int(min(w, max(0, x + k * hw))) for k in (-0.4, 0.4))
    a = lum[y0:y1, x0:x1]
    return float((a < 60).mean()) if a.size else None


def read(rgb, geo, cells):
    """({case: NOIR ou BLANC}, cases douteuses)"""
    v = rgb.astype(int)
    r, g, b = v[..., 0], v[..., 1], v[..., 2]
    orange = (r > 125) & (g < 150) & (r - g > 50) & (r - b > 60) & (r - g > 0.45 * (r - b))
    lum = v.sum(axis=2) / 3
    found = {c: k for c in cells if (k := ring(orange, geo, c)) > 0.2}
    out, doubt = {}, []
    for c, k in found.items():
        hd = head(lum, geo, c)
        if hd is None:
            hd = 0.2
        out[c] = J.NOIR if hd > 0.2 else J.BLANC          # relevé : 0,32 à 0,55 noirs, 0 à 0,07 blancs
        if 0.12 < hd < 0.28 or k < 0.24:
            doubt.append(c)
    return out, doubt
