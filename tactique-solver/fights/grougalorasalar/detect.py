"""Lecture du plateau Grougalorasalar : piliers (couleur du dessin sur le dessus) et motif noir / blanc du centre."""
import numpy as np

from . import rules as G


REACH, DARK = 3, 0.815            # case sombre du motif : clarté sous cette part du sol voisin


def _patch(rgb, cx, cy, hw, hh):
    h, w = rgb.shape[:2]
    x0, x1, y0, y1 = int(cx - hw), int(cx + hw) + 1, int(cy - hh), int(cy + hh) + 1
    if x0 < 0 or y0 < 0 or x1 >= w or y1 >= h:
        return None
    ys, xs = np.mgrid[y0:y1 + 1, x0:x1 + 1]
    m = np.abs(xs - cx) / hw + np.abs(ys - cy) / hh <= 1
    return rgb[ys[m], xs[m]].astype(int)


def pillar_at(rgb, geo, cell):
    """(sort, confiance 0..1) ou (None, 0)."""
    x, y = geo.cell_xy(*cell)
    p = _patch(rgb, x, y - 0.235 * geo.tile_w, 0.27 * geo.tile_w, 0.135 * geo.tile_w)
    if p is None or not len(p):
        return None, 0.0
    r, g, b = p.T
    share = {"T": max(((g > r) & (b >= 85) & (g >= b)).mean(), 0.8 * ((g >= r + 8) & (b > 0.6 * r) & (g >= b)).mean()), "V": ((g - r > 25) & (b < 90)).mean(),
             "J": ((r - g < 60) & (r >= g) & (b * 100 < r * 27)).mean(), "R": (r - g > 55).mean()}
    k = max(share, key=share.get)
    need = {"T": 0.14, "V": 0.28, "J": 0.28, "R": 0.28}[k]
    return (k, min(1.0, share[k] / need - 0.5)) if share[k] >= need else (None, 0.0)


def read_pillars(rgb, geo, player):
    out, doubt = {}, []
    for r in range(G.N):
        for c in range(G.N):
            if (r, c) == player or not G.in_room((r, c)):
                continue
            k, conf = pillar_at(rgb, geo, (r, c))
            if k:
                out[r, c] = k
                if conf < 0.7:
                    doubt.append((r, c))
    return out, doubt


def read_pattern(rgb, geo, pillars, player, radius=3):
    """({(dr, dc): N / B}, cases déduites par symétrie, cases inconnues)."""
    def tone(cell):             # (clarté, saturation brun -> gris)
        x, y = geo.cell_xy(*cell)
        p = _patch(rgb, x, y, 0.22 * geo.tile_w, 0.11 * geo.tile_w)
        if p is None:
            return None
        m = np.median(p, axis=0)
        return float(m.sum()), float((m[0] - m[2]) / max(m.sum(), 1))

    def covered(cell):          # pilier sur la case, ou juste devant (il dépasse vers le haut)
        return cell in pillars or (player is not None and (cell == player or cell == (player[0] - 1, player[1] - 1)))

    cr, cc = G.CENTER
    ref = {0: [], 1: []}
    for r in range(G.N):
        for c in range(G.N):
            if not G.in_room((r, c)) or max(abs(r - cr), abs(c - cc)) <= radius or covered((r, c)):
                continue
            v = tone((r, c))
            if v is not None:
                ref[(r + c) % 2].append(v)
    if not ref[0] or not ref[1]:
        return {}, [], []
    lum = {k: float(np.median([x[0] for x in v])) for k, v in ref.items()}
    sat = float(np.median([x[1] for v in ref.values() for x in v]))
    if not sat or not all(lum.values()):        # image noire ou grise
        return {}, [], []
    # Dofus 3 : sol ombré, noirs violets et blancs grisés ; ancien client : sol uni, noirs et blancs selon la clarté
    shaded = np.std([x[0] / lum[k] for k, v in ref.items() for x in v]) > 0.03
    tones = {}                                  # sol voisin de chaque case : l'éclairage varie d'un coin à l'autre
    for a in range(-radius - 3, radius + 4):
        for b in range(-radius - 3, radius + 4):
            cell = cr + a, cc + b
            v = tone(cell) if G.in_room(cell) and not covered(cell) else None
            if v is not None:
                tones[a, b] = v[0], v[1] / sat

    def local(a, b):
        near = [t[0] for (i, j), t in tones.items()
                if t[1] > 0.92 and (i + j - a - b) % 2 == 0 and 0 < max(abs(i - a), abs(j - b)) <= REACH]
        return tones[a, b][0] / float(np.median(near)) if len(near) >= 3 else None

    orbit = {}                                  # le motif est symétrique : on juge ensemble les cases qui se répondent
    for (a, b), (_, q) in tones.items():
        if max(abs(a), abs(b)) <= radius and q < 0.9:
            k = local(a, b)
            if k is not None:
                orbit.setdefault(tuple(sorted((abs(a), abs(b)))), []).append(k)
    dark = {k: float(np.median(v)) < DARK for k, v in orbit.items()}
    seen, hidden = {}, []
    for a in range(-radius, radius + 1):
        for b in range(-radius, radius + 1):
            if (a, b) == (0, 0):
                continue
            cell = cr + a, cc + b
            v = tone(cell)
            if v is None or covered(cell):
                hidden.append((a, b))
                continue
            k, q = v[0] / lum[(cell[0] + cell[1]) % 2], v[1] / sat
            if shaded:
                o = dark.get(tuple(sorted((abs(a), abs(b)))), False)
                seen[a, b] = "N" if q < 0.63 or (q < 0.9 and o) else "B" if q < 0.885 else ""
            else:
                seen[a, b] = "N" if k < 0.93 else "B" if k > 1.02 else ""
    for a, b in [k for k, v in seen.items() if shaded and v]:           # couleur isolée, sans aucune symétrique : reflet ou curseur
        sym = {(-a, -b), (a, -b), (-a, b), (b, a), (-b, -a), (b, -a), (-b, a)} - {(a, b)}
        vals = [seen[q] for q in sym if q in seen]
        if len(vals) >= 3 and not any(vals):
            seen[a, b] = ""
    for a, b in [k for k, v in seen.items() if shaded and not v]:       # case très pâle dont les symétriques sont toutes lues
        sym = {(-a, -b), (a, -b), (-a, b), (b, a), (-b, -a), (b, -a), (-b, a)} - {(a, b)}
        vals = [seen[q] for q in sym if q in seen]
        if len(vals) >= 2 and len(set(vals)) == 1 and vals[0] and tones.get((a, b), (0, 9))[1] < 0.95:
            seen[a, b] = vals[0]
    full, guess, unknown = G.complete_pattern(seen, hidden)
    return {k: v for k, v in full.items() if v}, guess, unknown


def find_player(rgb, geo, known, pillars):
    """Socle du personnage : bleu-vert sombre dans Dofus 3, anneau rouge dans l'ancien client. On croit la position
    connue si un socle s'y trouve ; sinon on ne cherche que le socle de Dofus 3 (le rouge se confond avec l'interface).
    None si introuvable."""
    r, g, b = (rgb[..., k].astype(int) for k in range(3))
    red = (r > 150) & (r - g > 90) & (r - b > 90)
    teal = (g > r + 15) & (b > r + 5) & (r + g + b < 360)

    def share(mask, cell, dx, up, down):
        x, y = geo.cell_xy(*cell)
        x0, x1 = int(x - dx * geo.tile_w), int(x + dx * geo.tile_w) + 1
        y0, y1 = int(y - up * geo.tile_w), int(y + down * geo.tile_w) + 1
        if x0 < 0 or y0 < 0 or y1 >= rgb.shape[0] or x1 >= rgb.shape[1]:
            return 0.0
        return float(mask[y0:y1, x0:x1].mean())

    def base(cell):
        return share(teal, cell, 0.25, 0.1, 0.12)

    if base(known) > 0.2 or share(red, known, 0.3, 0.05, 0.2) > 0.04:
        return known
    best = sorted(((base((i, j)), (i, j)) for i in range(G.N) for j in range(G.N)
                   if G.in_room((i, j)) and pillars.get((i, j)) in (None, "J")), reverse=True)[:2]
    return best[0][1] if len(best) > 1 and best[0][0] > 0.25 and best[0][0] > 1.5 * best[1][0] else None
