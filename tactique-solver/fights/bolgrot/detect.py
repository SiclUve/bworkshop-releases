"""Lecture du plateau Bolgrot : feux (flamme claire sur un socle rouge) et glyphes (case violette).

Réglé sur des images de Dofus 3 (sol bleu-vert) ; l'ancien client (sol brun) reste reconnu par read_old.
"""
import numpy as np

from . import rules as B


def cells():
    return sorted(B.OPEN)


def rc(i):
    return divmod(i, B.W)


def _box(a, x, y, hw, y0, y1):
    h, w = a.shape[:2]
    xa, xb, ya, yb = int(x - hw), int(x + hw) + 1, int(y + y0), int(y + y1) + 1
    if xa < 0 or ya < 0 or xb > w or yb > h:
        return None
    return a[ya:yb, xa:xb].reshape(-1, 3)


DRAGON = frozenset(i for i in B.OPEN for (r, c) in [divmod(i, B.W)] if 5 <= c - r <= 14 and 16 <= c + r <= 33)


def read(rgb, geo, player):
    """(feux, glyphes, douteux, cases hors écran ou cachées)."""
    a = rgb.astype(int)
    tw = geo.tile_w
    flat, up, ring, hidden = {}, {}, {}, []
    for i in cells():
        x, y = geo.cell_xy(*rc(i))
        f = _box(a, x, y, 0.17 * tw, -0.06 * tw, 0.06 * tw)
        if f is None:
            hidden.append(i)
            continue
        flat[i] = np.median(f, axis=0)
        up[i] = _box(a, x, y, 0.22 * tw, -0.42 * tw, 0.08 * tw)
        ring[i] = _box(a, x, y + 0.12 * tw, 0.3 * tw, -0.03 * tw, 0.08 * tw)
    fires, glyphs, doubt = set(), set(), set()
    if len(flat) < 40:
        return fires, glyphs, doubt, hidden
    allf = np.array(list(flat.values()))
    floor = np.median(allf, axis=0)
    if floor[0] > floor[2]:
        return read_old(rgb, geo, player)
    tint = floor / floor.sum()
    for i, m in flat.items():
        r, c = rc(i)
        nb = [flat[q] for q in ((r + j) * B.W + c + k for j in (-2, -1, 0, 1, 2) for k in (-2, -1, 0, 1, 2)
                                if (j + k) % 2 == 0 and (j or k) and 0 <= c + k < B.W) if q in flat]
        loc = np.median(nb, axis=0) if len(nb) >= 4 else floor
        bright = red = cyan = 0.0
        if up[i] is not None:
            p = up[i]
            pr, pg, pb = p.T
            bright = ((p.sum(axis=1) > loc.sum() + 140) & (pg >= pr - 10) & (pb >= pr - 5) &
                      (pb + pg - 2 * pr > 15)).mean()
            cyan = ((pb - pr > 60) & (pb > 180)).mean()
        else:
            hidden.append(i)
        if ring[i] is not None:
            q = ring[i]
            red = ((q[:, 0] - q[:, 2] > 25) & (q[:, 0] > q[:, 1] + 25)).mean()
        d = m - loc
        mag = (d[0] + d[2]) / 2 - d[1]
        if i == player:
            continue
        if bright >= 0.28 and red >= 0.03:
            fires.add(i)
            if red < 0.08:
                doubt.add(i)
        elif i in DRAGON and cyan >= 0.06:              # socle caché par le dragon translucide : la flamme suffit
            fires.add(i)
            doubt.add(i)
        elif mag > 18 and red < 0.15 and bright < 0.1 and m[2] >= m[0] - 12:
            glyphs.add(i)
            if mag < 24 or m.sum() < 0.5 * loc.sum():
                doubt.add(i)
        elif i not in DRAGON:
            off = np.abs(m / max(m.sum(), 1) - tint).max()
            if bright >= 0.28 or off > 0.1 or m.sum() < 0.5 * floor.sum():      # interface ou objet posé dessus
                hidden.append(i)
    cov = set(hidden)
    for i in fires | glyphs:                            # collé à l'interface : peut-être une icône
        r, c = rc(i)
        if sum((r + j) * B.W + c + k in cov for j in (-1, 0, 1) for k in (-1, 0, 1)) >= 1:
            doubt.add(i)
    return fires, glyphs, doubt - {player}, sorted(cov - {player})


def read_old(rgb, geo, player):
    a = rgb.astype(int)
    tw = geo.tile_w
    flat, up = {}, {}
    hidden = []
    for i in cells():
        x, y = geo.cell_xy(*rc(i))
        f = _box(a, x, y, 0.17 * tw, -0.06 * tw, 0.06 * tw)
        u = _box(a, x, y, 0.22 * tw, -0.42 * tw, 0.08 * tw)
        if f is None:
            hidden.append(i)
            continue
        flat[i] = np.median(f, axis=0)
        up[i] = u
    fires, glyphs, doubt = set(), set(), set()
    if len(flat) < 40:
        return fires, glyphs, doubt, hidden
    floor = np.median(np.array(list(flat.values())), axis=0)
    warm = floor[0] - floor[2]                       # chaleur du sol (rouge - bleu)
    for i, p in up.items():
        if i == player or p is None:
            continue
        r, g, b = p.T
        cold = (b - r > 60) & (b > 150)                                       # flamme cyan (ancien client)
        hot = (r > 170) & (r - b > warm + 45) & (r - g > 15) & (g >= b - 5)                       # orange
        share = max(cold.mean(), hot.mean())
        if share >= 0.10:
            fires.add(i)
            if share < 0.18:
                doubt.add(i)
        elif share >= 0.05:
            doubt.add(i)
        # violet : le vert tombe nettement sous la moyenne rouge / bleu par rapport au sol
        fr, fg, fb = flat[i]
        mag = (fr + fb) / 2 - fg - ((floor[0] + floor[2]) / 2 - floor[1])
        if i not in fires and mag > 22:
            glyphs.add(i)
            if mag < 32:
                doubt.add(i)
    return fires, glyphs, doubt - {player}, hidden
