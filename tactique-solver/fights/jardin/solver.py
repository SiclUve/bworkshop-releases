"""Recherche en faisceau : le moins de PV perdus et de tours pour rendre tous les souffles d'une même couleur.

Dans la recherche, une case est un numéro et un ensemble de cases un entier (un bit par case).
"""
import random
import time

from . import rules as J

MIN_PV = 3
TOUR = 1                                # un tour de plus « coûte » autant qu'un PV : 50 PV suffisent largement
N = J.H * J.W


def num(q):
    return q[0] * J.W + q[1]


def cell(i):
    return divmod(i, J.W)


def bits(cells):
    return sum(1 << num(q) for q in cells)


LINE = [0] * N                          # cases en ligne (elle-même exclue)
NEAR = [()] * N                         # cases à 2-5 de distance
for _i in range(N):
    _r, _c = cell(_i)
    LINE[_i] = bits({(_r, x) for x in range(J.W)} ^ {(x, _c) for x in range(J.H)})
    NEAR[_i] = bits((a, b) for a in range(J.H) for b in range(J.W) if 2 <= abs(a - _r) + abs(b - _c) <= 5)


def rays(walls):
    """{case: [(direction, cases visibles dans l'ordre)]} et sol praticable"""
    stop = J.ROCKS | walls
    out = {}
    for q in J.FLOOR - walls:
        ds = []
        for d in J.DIRS:
            seq, (r, c) = [], q
            while True:
                r, c = r + d[0], c + d[1]
                if (r, c) in stop or not (0 <= r < J.H and 0 <= c < J.W):
                    break
                seq.append(num((r, c)))
            ds.append((d, d[0] * J.W + d[1], seq))
        out[num(q)] = ds
    return out, bits(J.FLOOR - walls)


def moves(s, ray, floor):
    """[(action, état)] ; état = (me, noirs, blancs, pv, pa, pm, cd, tour)"""
    me, b, w, pv, pa, pm, cd, turn = s
    occ, out = b | w, []
    for d, step, seq in ray[me]:
        if pm and seq:
            t = seq[0]
            if floor >> t & 1 and not occ >> t & 1:
                out.append((("walk", d), (t, b, w, pv, pa, pm - 1, cd, turn)))
        if pa:
            for t in seq:
                if occ >> t & 1:
                    black = b >> t & 1
                    u = t + (step if black else -step)
                    if not floor >> u & 1 or (occ >> u & 1) or u == me:
                        u = t
                    B, W, L = b & ~(1 << t), w & ~(1 << t), LINE[u]
                    nb, nw = B & ~L | W & L, W & ~L | B & L
                    if black:
                        nw |= 1 << u
                    else:
                        nb |= 1 << u
                    out.append((("vib", t, d), (me, nb, nw, pv - 1, pa - 1, pm, cd, turn)))
                    break
    if pa >= 2 and not cd:
        m, L = occ & NEAR[me], LINE[me]
        while m:
            low = m & -m
            m ^= low
            B, W = b & ~low, w & ~low
            nb, nw = B & ~L | W & L, W & ~L | B & L
            if b & low:
                nw |= 1 << me
            else:
                nb |= 1 << me
            out.append((("swap", low.bit_length() - 1), (low.bit_length() - 1, nb, nw, pv - 3, pa - 2, pm, 2, turn)))
    out.append((("end",), (me, b, w, pv - 1, J.PA, J.PM, max(0, cd - 1), turn + 1)))
    return out


def beam(s0, ray, floor, color, width, rng, noise, stop, best_v):
    """Meilleure suite trouvée (état, chemin) ou None. `best_pv` : on ne garde que mieux."""
    layer, seen, best = [(0, s0, None)], {s0}, None
    for _ in range(60):
        kids = []
        for _, s, path in layer:
            for a, t in moves(s, ray, floor):
                val = t[3] - TOUR * t[7]
                if val <= best_v or t[3] < MIN_PV or t in seen:
                    continue
                seen.add(t)
                p = (path, a)
                if not t[1] or not t[2]:
                    best_v, best = val, (t, p)
                    continue
                nb, nw = t[1].bit_count(), t[2].bit_count()
                v = nb if color == J.BLANC else nw if color == J.NOIR else min(nb, nw)
                kids.append((v + (J.PV - val) * 0.12 + rng.random() * noise, len(kids), t, p))
            if time.time() > stop:
                return best
        if not kids:
            break
        kids.sort(key=lambda x: x[:2])
        layer = [(v, t, p) for v, _, t, p in kids[:width]]
    return best


def unroll(p):
    out = []
    while p:
        p, a = p
        out.append(("vib", cell(a[1]), a[2]) if a[0] == "vib" else ("swap", cell(a[1])) if a[0] == "swap" else a)
    return out[::-1]


def solve(s, color=None, budget=3.0, seed=0, progress=None):
    """(actions, état final) ou None. Relances de plus en plus larges jusqu'au bout du temps."""
    rng, t0, best, best_v = random.Random(seed), time.time(), None, -999
    ray, floor = rays(s.walls)
    s0 = (num(s.me), bits(s.blacks), bits(s.whites), s.pv, s.pa, s.pm, s.cd, s.turn)
    colors = [color] if color else [None, J.BLANC, J.NOIR]
    width, k = 100, 0
    end = t0 + budget
    while time.time() < end and width < 60000:
        r = beam(s0, ray, floor, colors[k % len(colors)], width, rng, 0.0 if k < len(colors) else 0.6, end, best_v)
        if r:
            best, best_v = r, r[0][3] - TOUR * r[0][7]
            if progress:
                progress(f"Solution trouvée ({r[0][3]} PV restants), recherche d'une meilleure…")
        elif not best and time.time() >= end and end - t0 < 4 * budget:
            end += budget                          # position difficile : on insiste
        k += 1
        if k % len(colors) == 0:
            width *= 2
    if not best:
        return None
    acts, end = unroll(best[1]), s
    for a in acts:
        end = J.play(end, a)
    return acts, end
