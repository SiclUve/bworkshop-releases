"""Lecture des glyphes de Prescience : un sourire lumineux jaune pâle au centre de la case.

Le sol de Dofus 3 est un damier orange assombri vers les bords : la part de vert dans le rouge ne dépend pas de l'ombre,
et chaque couleur du damier a sa propre référence.
"""
import numpy as np

from . import rules as R

_OFF = np.array([(a, b) for a in np.linspace(-0.6, 0.6, 17) for b in np.linspace(-0.6, 0.6, 17) if a * a + b * b <= 0.36])


def glow(rgb, geo, cell):
    """Vert / rouge des points les plus clairs du centre de la case (None : hors de l'écran ou cachée)."""
    x, y = geo.cell_xy(*cell)
    px = (x + _OFF[:, 0] * geo.tile_w / 2).astype(int)
    py = (y + _OFF[:, 1] * geo.tile_h / 2).astype(int)
    h, w = rgb.shape[:2]
    ok = (px >= 0) & (py >= 0) & (px < w) & (py < h)
    if ok.mean() < 0.6:
        return None
    v = rgb[py[ok], px[ok]].astype(float)
    v = v[v[:, 0] > 50]
    return float(np.percentile(v[:, 1] / v[:, 0], 90)) if len(v) >= 10 else 0.0


def read_glyphs(rgb, geo, cells):
    """(cases avec un glyphe, cases douteuses parmi elles, cases hors de l'écran)"""
    val = {c: glow(rgb, geo, c) for c in set(R.CELLS) | set(cells)}
    base = {}
    for p in (0, 1):
        v = [val[c] for c in R.CELLS if val[c] is not None and sum(c) % 2 == p]
        base[p] = float(np.median(v)) if v else 9.0
    got, doubt, out = [], [], []
    for c in cells:
        if val[c] is None:
            out.append(c)
            continue
        k = val[c] - base[sum(c) % 2]
        if k > 0.09:                               # relevé : 0,115 à 0,29 avec un glyphe, 0,063 au plus sans
            got.append(c)
            if k < 0.12:
                doubt.append(c)
    return got, doubt, out
