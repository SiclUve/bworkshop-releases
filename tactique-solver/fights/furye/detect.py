"""Repère les monstres de Furye sur une capture : corps noir entouré d'un halo orange, pieds au centre de la case."""
import numpy as np

from . import rules as F


def masks(rgb):
    r, g, b = (rgb[..., k].astype(np.int16) for k in range(3))
    dark = (r < 62) & (g < 62) & (b < 72)
    glow = (r > 185) & (g > 95) & (g < 215) & (b < 120) & (r - b > 100) & (r - g > 25)
    return dark, glow


def foes(rgb, geo):
    """({case: score}, lisible ?) ; geo en pixels de la capture."""
    h, w = rgb.shape[:2]
    tw, th = geo.tile_w, geo.tile_h
    dark, glow = masks(rgb)
    body = {}
    for c in range(F.ROWS * F.COLS):
        x, y = geo.cell_xy(*divmod(c, F.COLS))
        x0, x1, y0, y1 = int(x - 0.5 * tw), int(x + 0.5 * tw), int(y - 1.1 * th), int(y + 0.35 * th)
        if not (0 <= x < w and 0 <= y < h):
            return {}, False
        x0, x1, y1 = max(0, x0), min(w, x1), min(h, y1)
        yy, xx = np.mgrid[max(0, y0):y1, x0:x1]
        e = ((xx - x) / (0.40 * tw)) ** 2 + ((yy - (y - 0.36 * th)) / (0.62 * th)) ** 2
        body[c] = (slice(max(0, y0), y1), slice(x0, x1), e)
    left = {"d": dark.copy(), "g": glow.copy()}

    def part(m, c, a, b, k=0.3):
        x, y = geo.cell_xy(*divmod(c, F.COLS))
        v = left[m][max(0, int(y + a * th)):max(1, int(y + b * th)), max(0, int(x - k * tw)):int(x + k * tw)]
        return v.mean() if v.size else 0.0

    def score(c):
        """(score, Osseuse ?) : corps trapu, ou squelette fin et haut dont seul le halo touche le sol."""
        ys, xs, e = body[c]
        k = e <= 1
        d, g = left["d"][ys, xs][k].mean(), left["g"][ys, xs][k].mean()
        low = d + 0.8 * g - 0.6 * part("d", c, 0.15, 0.5) if d > 0.06 and g > 0.04 else 0.0
        up, up_g, foot = part("d", c, -1.4, -0.75), part("g", c, -1.4, -0.75), part("g", c, -0.5, -0.05)
        bone = 0.55 * min(1, up / 0.15, up_g / 0.2, foot / 0.35)
        if part("d", c, -0.5, 0.3) > 0.12 or foot < 0.2 or up < 0.07:
            # squelette fin (zoom arrière / petite résolution) : fort halo en haut et au pied
            if part("d", c, -0.5, 0.3) <= 0.08 and up >= 0.025 and up_g >= 0.18 and foot >= 0.18:
                bone = 0.55 * min(1, up / 0.03, up_g / 0.2, foot / 0.35)
            else:
                bone = 0.0
        return max((low, False), (bone, True))

    found = {}
    while len(found) < 12:
        s = {c: score(c) for c in body if c not in found}
        c = max(s, key=s.get)
        if s[c][0] < 0.24:
            break
        found[c] = round(float(s[c][0]), 2)
        if s[c][1]:
            x, y = geo.cell_xy(*divmod(c, F.COLS))
            for m in left.values():
                m[max(0, int(y - 1.9 * th)):max(1, int(y + 0.35 * th)), max(0, int(x - 0.27 * tw)):int(x + 0.27 * tw)] = False
            continue
        ys, xs, e = body[c]
        for m in left.values():                      # ce qui appartient à ce monstre ne compte plus pour ses voisins
            m[ys, xs] &= ~(e <= 1.45)
    return found, True
