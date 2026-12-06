"""Lecture du plateau Rainikrone sur une capture d'écran (tableau numpy RGB, H x L x 3).

1. Les 4 coins roses sont les seules grandes taches roses vives qui forment un losange iso (largeur = 2 x hauteur) :
   on cherche les taches roses, puis les 4 qui forment le meilleur losange. Ça donne la grille entière.
2. On mesure la couleur au centre de chaque case (médiane d'un petit losange intérieur).
3. On classe les couleurs en 4 familles (k-moyennes initialisées sur les couleurs du jeu, puis étiquetées par
   teinte et luminosité), ce qui s'adapte à l'éclairage, au gamma et aux réglages graphiques.

Aucune dépendance au jeu : tout se teste sur des images.
"""
from dataclasses import dataclass, field
from itertools import combinations

import numpy as np

from geometry import IsoMap

from . import rules as R


@dataclass
class Reading:
    grid: bytes
    geometry: IsoMap
    colors: dict = field(default_factory=dict)       # index -> couleur lue (1..4)
    doubt: dict = field(default_factory=dict)        # index -> marge (petite = douteux)
    rgb: dict = field(default_factory=dict)          # index -> couleur médiane mesurée
    centers: dict = field(default_factory=dict)      # nom de famille -> centre RGB final

    def doubtful(self, n=8, thresh=0.25):
        items = sorted(self.doubt.items(), key=lambda t: t[1])
        return [i for i, m in items[:n] if m < thresh]


class DetectError(Exception):
    pass


# ---------------------------------------------------------------- coins roses

def pink_mask(rgb):
    r = rgb[..., 0].astype(np.int16)
    g = rgb[..., 1].astype(np.int16)
    b = rgb[..., 2].astype(np.int16)
    return (r > 190) & (b > 120) & (r - g > 70) & (b - g > 25) & (r >= b - 10)


def _blobs(mask, ds):
    """Taches connexes sur le masque réduit d'un facteur ds. Renvoie [(nb pixels, cx, cy)] en pixels pleins."""
    h, w = mask.shape
    hh, ww = h // ds, w // ds
    small = mask[:hh * ds, :ww * ds].reshape(hh, ds, ww, ds).any(axis=(1, 3))
    lab = np.zeros(small.shape, np.int32)
    out = []
    ys, xs = np.nonzero(small)
    cur = 0
    for y0, x0 in zip(ys, xs):
        if lab[y0, x0]:
            continue
        cur += 1
        stack = [(y0, x0)]
        lab[y0, x0] = cur
        cells = []
        while stack:
            y, x = stack.pop()
            cells.append((y, x))
            for ny in (y - 1, y, y + 1):
                for nx in (x - 1, x, x + 1):
                    if 0 <= ny < hh and 0 <= nx < ww and small[ny, nx] and not lab[ny, nx]:
                        lab[ny, nx] = cur
                        stack.append((ny, nx))
        # centre précis : pixels pleins du masque dans la boîte de la tache
        cy = [c[0] for c in cells]
        cx = [c[1] for c in cells]
        y1, y2, x1, x2 = min(cy) * ds, (max(cy) + 1) * ds, min(cx) * ds, (max(cx) + 1) * ds
        sub = mask[y1:y2, x1:x2]
        py, px = np.nonzero(sub)
        if len(px) == 0:
            continue
        out.append((len(px), x1 + px.mean(), y1 + py.mean()))
    return out


def _rhombus_score(t, r, b, l):
    """Erreur relative d'un losange iso 2:1 (0 = parfait)."""
    w = r[0] - l[0]
    hgt = b[1] - t[1]
    if w <= 0 or hgt <= 0:
        return 9e9
    e = abs(t[0] - b[0]) / w + abs(l[1] - r[1]) / hgt
    e += abs((t[0] + b[0]) - (l[0] + r[0])) / w + abs((t[1] + b[1]) - (l[1] + r[1])) / hgt
    e += abs(w / hgt - 2.0) / 2.0
    return e


def _corner_mask(rgb):
    """Coins magenta de Dofus 3 (le pourtour rose pâle du plateau en est exclu)."""
    r, g, b = (rgb[..., k].astype(np.int16) for k in range(3))
    return (r > 180) & (b > 110) & (r - g > 80) & (b - g > 35) & (g < 130)


def _four(blobs, h):
    best, best_e = None, 9e9
    for quad in combinations(blobs[:14], 4):
        pts = [(x, y) for _, x, y in quad]
        t = min(pts, key=lambda p: p[1])
        b = max(pts, key=lambda p: p[1])
        rest = [p for p in pts if p is not t and p is not b]
        if len(rest) != 2:
            continue
        l, r = sorted(rest, key=lambda p: p[0])
        if (b[1] - t[1]) < 0.05 * h:
            continue
        sizes = [q[0] for q in quad]
        e = _rhombus_score(t, r, b, l) + 0.3 * (max(sizes) / max(1, min(sizes)) > 4)
        if e < best_e:
            best_e, best = e, IsoMap.from_corners(t, r, b, l, R.W)
    return best, best_e


def _three(blobs, h):
    """Un coin caché (personnage, effet) : on le déduit des trois autres."""
    best, best_e = None, 9e9
    for tri in combinations(blobs[:8], 3):
        sizes = [q[0] for q in tri]
        if max(sizes) > 2.5 * min(sizes):
            continue
        pts = [(x, y) for _, x, y in tri]
        for mid in range(3):                      # le coin opposé au coin manquant
            a, c = [pts[k] for k in range(3) if k != mid]
            four = pts + [(a[0] + c[0] - pts[mid][0], a[1] + c[1] - pts[mid][1])]
            t, b = min(four, key=lambda p: p[1]), max(four, key=lambda p: p[1])
            rest = sorted((p for p in four if p is not t and p is not b), key=lambda p: p[0])
            if len(rest) != 2 or b[1] - t[1] < 0.15 * h:
                continue
            e = _rhombus_score(t, rest[1], b, rest[0])
            if e < best_e:
                best_e, best = e, IsoMap.from_corners(t, rest[1], b, rest[0], R.W)
    return best, best_e


def find_geometry(rgb):
    h, w = rgb.shape[:2]
    base = max(1, min(h, w) // 300)
    cands, n = [], 0
    for mask in (pink_mask(rgb), _corner_mask(rgb)):
        for ds in (base, 3 * base):
            blobs = sorted((bl for bl in _blobs(mask, ds) if bl[0] >= 12), key=lambda t: -t[0])
            n = max(n, len(blobs))
            geo, e = _four(blobs, h)
            if geo is not None and e <= 0.25:
                cands.append((e, geo))
    if cands:
        return min(cands, key=lambda t: t[0])[1]
    for mask in (_corner_mask(rgb), pink_mask(rgb)):
        for ds in (base, 3 * base):
            blobs = sorted((bl for bl in _blobs(mask, ds) if bl[0] >= 12), key=lambda t: -t[0])
            geo, e = _three(blobs, h)
            if geo is not None and e <= 0.12:
                return geo
    raise DetectError("coins roses introuvables (moins de 4 taches roses)" if n < 4 else
                      "les taches roses ne forment pas le plateau (calibrez à la main)")


# ---------------------------------------------------------------- couleurs

# Couleurs de départ des 4 familles (capture du jeu) ; ajustées à chaque lecture par k-moyennes.
PROTO = {
    R.YELLOW: (244, 230, 135),
    R.RED: (243, 172, 130),
    R.GREEN: (188, 216, 143),
    R.BLACK: (180, 165, 130),   # kaki terne à l'écran
}


def sample_cell(rgb, geo, r, c, frac=0.45):
    x, y = geo.cell_xy(r, c)
    hw, hh = geo.tile_w / 2 * frac, geo.tile_h / 2 * frac
    xs, ys = [], []
    n = 6
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            if abs(i) + abs(j) <= n:
                xs.append(int(round(x + i / n * hw)))
                ys.append(int(round(y + j / n * hh)))
    xs = np.clip(xs, 0, rgb.shape[1] - 1)
    ys = np.clip(ys, 0, rgb.shape[0] - 1)
    return np.median(rgb[ys, xs].astype(float), axis=0)


# Dofus 3 : cases translucides, la couleur est franche sur leur pourtour seulement (vidéo de 2025).
PROTO3 = {
    R.YELLOW: (216, 203, 88),
    R.RED: (215, 117, 81),
    R.GREEN: (133, 183, 99),
    R.BLACK: (126, 108, 82),
}


def sample_ring(rgb, geo, r, c):
    x, y = geo.cell_xy(r, c)
    k = np.tile(np.linspace(-1, 1, 13), 8)
    t = np.repeat(np.linspace(0.62, 0.8, 4), 26)
    sgn = np.tile(np.repeat([1, -1], 13), 4)
    px = np.clip(np.round(x + k * t * geo.tile_w / 2).astype(int), 0, rgb.shape[1] - 1)
    py = np.clip(np.round(y + sgn * (1 - np.abs(k)) * t * geo.tile_h / 2).astype(int), 0, rgb.shape[0] - 1)
    return np.median(rgb[py, px].astype(float), axis=0)


def classify3(samples):
    """Comme classify, pour les pourtours de Dofus 3 ; les familles gardent leur étiquette."""
    keys, fams = list(samples), list(PROTO3)
    X = np.array([samples[k] for k in keys], float)
    P = np.array([PROTO3[f] for f in fams], float)
    C = P.copy()
    for _ in range(10):
        lab = ((X[:, None, :] - C[None, :, :]) ** 2).sum(-1).argmin(1)
        for k in range(4):
            if (lab == k).sum() >= 3:
                m = np.median(X[lab == k], axis=0)
                if np.abs(m - P[k]).max() < 45:
                    C[k] = m
    d = np.sqrt(((X[:, None, :] - C[None, :, :]) ** 2).sum(-1))
    lab, ds = d.argmin(1), np.sort(d, 1)
    margin = np.where(ds[:, 0] > 60, 0.0, (ds[:, 1] - ds[:, 0]) / (ds[:, 1] + 1e-6))
    return ({k: fams[int(l)] for k, l in zip(keys, lab)}, {k: float(m) for k, m in zip(keys, margin)},
            {fams[k]: tuple(int(v) for v in C[k]) for k in range(4)})


def is_new_look(centers):
    return sum(centers[R.BLACK]) < 390


def _hue(c):
    r, g, b = [v / 255 for v in c]
    mx, mn = max(r, g, b), min(r, g, b)
    if mx == mn:
        return 0.0
    if mx == r:
        h = ((g - b) / (mx - mn)) % 6
    elif mx == g:
        h = (b - r) / (mx - mn) + 2
    else:
        h = (r - g) / (mx - mn) + 4
    return h * 60


def _sat(c):
    mx, mn = max(c), min(c)
    return 0 if mx == 0 else (mx - mn) / mx


def classify(samples):
    """samples : {index: rgb}. Renvoie ({index: famille}, {index: marge}, {famille: centre})."""
    keys = list(samples)
    X = np.array([samples[k] for k in keys], float)
    fams = [R.YELLOW, R.RED, R.GREEN, R.BLACK]
    C = np.array([PROTO[f] for f in fams], float)
    for _ in range(20):
        d = ((X[:, None, :] - C[None, :, :]) ** 2).sum(-1)
        lab = d.argmin(1)
        newC = C.copy()
        for k in range(4):
            if (lab == k).any():
                newC[k] = X[lab == k].mean(0)
        if np.allclose(newC, C):
            break
        C = newC
    # ré-étiquette les groupes : le plus terne/sombre = noir, puis par teinte rouge < jaune < vert
    dull = [(_sat(C[k]) * 0.6 + C[k].max() / 255 * 0.4, k) for k in range(4)]
    black_k = min(dull)[1]
    others = sorted((k for k in range(4) if k != black_k), key=lambda k: _hue(C[k]))
    mapping = {black_k: R.BLACK, others[0]: R.RED, others[1]: R.YELLOW, others[2]: R.GREEN}
    d = np.sqrt(((X[:, None, :] - C[None, :, :]) ** 2).sum(-1))
    lab = d.argmin(1)
    ds = np.sort(d, 1)
    margin = (ds[:, 1] - ds[:, 0]) / (ds[:, 1] + 1e-6)
    # couleur loin de toutes les familles (personnage, curseur, effet) : douteuse quoi qu'il arrive
    spread = np.sqrt(((C[:, None, :] - C[None, :, :]) ** 2).sum(-1))
    far = ds[:, 0] > 0.6 * spread[spread > 0].min()
    margin = np.where(far, 0.0, margin)
    out = {k: mapping[int(l)] for k, l in zip(keys, lab)}
    marg = {k: float(m) for k, m in zip(keys, margin)}
    centers = {mapping[k]: tuple(int(v) for v in C[k]) for k in range(4)}
    return out, marg, centers


def mismatches(rgb, geo, grid, centers, ignore=()):
    """Cases jouables dont la couleur à l'écran n'est pas celle attendue dans grid.

    centers : couleurs des 4 familles mesurées à la lecture du plateau. Les cases vides (centre, coins pris) et
    celles de `ignore` (le joueur et ce qu'il cache) ne comptent pas.
    """
    fams = list(centers)
    C = np.array([centers[f] for f in fams], float)
    bad = []
    for i in R.PLAYABLE:
        if i in ignore or grid[i] not in centers:
            continue
        r, c = divmod(i, R.W)
        s = (sample_ring if is_new_look(centers) else sample_cell)(rgb, geo, r, c)
        seen = fams[int(((C - s) ** 2).sum(1).argmin())]
        if seen != grid[i]:
            bad.append(i)
    return bad


def hidden_by_player(pos):
    """Le personnage cache sa case et un peu celles juste au-dessus à l'écran."""
    r, c = divmod(pos, R.W)
    out = {pos}
    for dr, dc in ((-1, 0), (0, -1), (-1, -1), (1, 0), (0, 1), (-2, -2), (-2, -1), (-1, -2)):
        if 0 <= r + dr < R.H and 0 <= c + dc < R.W:
            out.add((r + dr) * R.W + c + dc)
    return out


def read_board(rgb, geo=None):
    if geo is None:
        geo = find_geometry(rgb)
    samples = {}
    for i in R.PLAYABLE:
        r, c = divmod(i, R.W)
        samples[i] = sample_cell(rgb, geo, r, c)
    rings = {i: sample_ring(rgb, geo, *divmod(i, R.W)) for i in R.PLAYABLE}

    def fit(smp, proto):
        X, P = np.array(list(smp.values())), np.array(list(proto.values()), float)
        return np.median(np.sqrt(((X[:, None] - P[None]) ** 2).sum(-1)).min(1))
    if fit(rings, PROTO3) < fit(samples, PROTO):
        samples = rings
        colors, margin, centers = classify3(samples)
    else:
        colors, margin, centers = classify(samples)
    return Reading(R.initial_grid(colors), geo, colors, margin,
                   {k: tuple(int(v) for v in s) for k, s in samples.items()}, centers)
