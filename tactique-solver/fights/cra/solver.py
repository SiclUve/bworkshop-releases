"""Choix du prochain Contrôle : on essaie les meilleurs coups sur des suites de déplacements possibles, et on garde celui
qui gagne le plus souvent (puis le plus vite). Les parties simulées avancent toutes ensemble (numpy)."""
import random
import time

import numpy as np

from . import rules as C

FAR = 40
R, Q = C.ROWS, C.COLS


def dists(grid):
    """grid (N, 96) -> (N, 4) : échanges qu'il manque à chaque élément pour relier le joueur à la ligne rouge."""
    g = grid.reshape(-1, R, Q)
    e = np.arange(4, dtype=np.int8).reshape(1, 4, 1, 1)
    cost = np.where(g[:, None] == e, 0, np.where(g[:, None] >= 4, FAR, 1)).astype(np.int8)
    cost[:, :, 0] = np.minimum(cost[:, :, 0], 1)          # ligne rouge : un éteint peut en être retiré
    v = None
    for r in range(R - 1, -1, -1):
        k = cost[:, :, r]
        if v is None:
            v = k.copy()
        else:
            m = v.copy()
            np.minimum(m[..., 1:], v[..., :-1], out=m[..., 1:])
            np.minimum(m[..., :-1], v[..., 1:], out=m[..., :-1])
            v = np.minimum(m + k, FAR).astype(np.int8)
        for _ in range(3):
            np.minimum(v[..., 1:], v[..., :-1] + k[..., 1:], out=v[..., 1:])
            np.minimum(v[..., :-1], v[..., 1:] + k[..., :-1], out=v[..., :-1])
    return v.min(axis=2)


def fire(grid, e):
    """Éteint ce qu'une Flèche de l'élément e traverse (toutes colonnes à la fois : approximation des simulations)."""
    same = (grid.reshape(-1, R, Q) == e)
    hit = np.zeros_like(same)
    hit[:, R - 1] = same[:, R - 1]
    while True:
        p = np.pad(hit, ((0, 0), (1, 1), (1, 1)))
        p[:, 1] = False                                    # la ligne rouge ne propage pas
        n = np.zeros_like(hit)
        for a in (0, 1, 2):
            for b in (0, 1, 2):
                n |= p[:, a:a + R, b:b + Q]
        n |= hit
        n &= same
        if (n == hit).all():
            return np.where(hit.reshape(len(grid), -1), grid + 4, grid).astype(np.int8)
        hit = n


def arrows(grid, pv, done):
    """Tire les Flèches utiles : à 5 PV ou moins, ou quand tout ce qui reste est prêt."""
    for _ in range(4):
        d = dists(grid)
        ok = (d == 0) & ~done
        allr = (ok | done).all(axis=1)
        go = ok.any(axis=1) & ((pv <= 5) | allr)
        if not go.any():
            break
        first = np.argmax(ok, axis=1)
        for e in range(4):                                 # une Flèche par partie et par passage
            sel = np.nonzero(go & (first == e))[0]
            if len(sel):
                grid[sel] = fire(grid[sel], e)
                done[sel, e] = True
                pv[sel] = np.minimum(C.PV, pv[sel] + 5)


def children(grid, boss, reach):
    """Tous les Contrôles permis : (indice de partie, case, damier obtenu)."""
    rows = np.arange(96) // Q
    ok = (grid < 4) & (13 - rows[None] <= reach[:, None]) & (rows[None] >= 1)
    who, cell = np.nonzero(ok)
    new = grid[who].copy()
    i = np.arange(len(who))
    b = boss[who]
    new[i, cell], new[i, b] = grid[who, b], grid[who, cell]
    return who, cell, new


def value(new, done):
    """Plus petit = mieux : échanges qui manquent, puis utilité des élémentaires posés sur la ligne rouge."""
    d = np.where(done, 0, dists(new)).astype(float)
    red = new[:, :Q]
    need = np.zeros(len(new))
    for e in range(4):
        need += (red == e).sum(axis=1) * np.where(done[:, e], 0.0, np.minimum(d[:, e], 3))
    return d.sum(axis=1) - 0.03 * need


def rollouts(grid, pv, reach, done, seqs, rng):
    """Joue chaque partie au mieux à court terme. Renvoie (gagnée, Contrôles joués, échanges qui manquaient)."""
    n = len(grid)
    won, casts = np.zeros(n, bool), np.full(n, 99)
    left = np.full(n, 0.0)
    live = np.arange(n)
    for t in range(seqs.shape[1]):
        g, p, dn = grid[live], pv[live], done[live]
        arrows(g, p, dn)
        grid[live], pv[live], done[live] = g, p, dn
        w = dn.all(axis=1)
        won[live[w]], casts[live[w]] = True, t
        dead = ~w & (p <= 1)
        if dead.any():
            left[live[dead]] = np.where(dn[dead], 0, dists(g[dead])).sum(axis=1)
        live = live[~w & ~dead]
        if not len(live):
            break
        who, cell, new = children(grid[live], seqs[live, t], reach[live])
        v = value(new, done[live][who]) + rng.random(len(who)) * 0.02
        order = np.lexsort((v, who))
        first = order[np.r_[True, who[order][1:] != who[order][:-1]]]
        idx = live[who[first]]
        grid[idx] = new[first]
        pv[idx] -= 1
        reach[idx] = np.minimum(C.CAP, reach[idx] + 1)
        live = idx
    return won, casts, left


def futures(s, n, length, rng):
    """n suites de colonnes possibles : la position actuelle, puis celles d'après."""
    out = []
    for _ in range(n):
        seq, t, k = [s.boss], s.tour, rng.choice(s.orders) if s.orders else None
        while len(seq) < length:
            t = (t + 1) % 8
            if s.orders and t == 0:
                k = rng.randrange(24)
            seq.append(C.CYCLES[k][t] if k is not None else rng.randrange(Q))
        out.append(seq)
    return out


def arrow_now(s):
    """Colonne d'une Flèche à tirer tout de suite, ou None."""
    cols = {}
    for c in range(Q):
        e = C.ready(s, c)
        if e is not None:
            cols.setdefault(e, []).append(c)
    if not cols or (s.pv > 5 and len(cols) + len(s.done) < 4):
        return None
    best = None
    for cs in cols.values():                               # celle qui gêne le moins la suite
        for c in cs:
            n = C.arrow(s, c)
            d = dists(np.array([n.grid], np.int8))[0]
            v = (sum(int(d[x]) for x in range(4) if x not in n.done), abs(c - s.me))
            if best is None or v < best[0]:
                best = (v, c)
    return best[1]


def best_control(s, budget=1.5, seed=0, width=10, per=16):
    """((rangée, colonne), part de parties simulées gagnées) ou None."""
    rng, nrng, t0 = random.Random(seed), np.random.default_rng(seed), time.time()
    grid = np.array([s.grid], np.int8)
    done = np.array([[e in s.done for e in range(4)]])
    _, cell, new = children(grid, np.array([s.boss]), np.array([s.reach]))
    if not len(cell):
        return None
    v = value(new, np.repeat(done, len(new), axis=0))
    top = np.argsort(v, kind="stable")[:width]
    wins, score, tot = np.zeros(len(top)), np.zeros(len(top)), 0
    cur = np.arange(len(top))
    while True:
        seqs = np.array(futures(s, per, 40, rng), np.int8)[:, 1:]
        k = len(cur)
        g = np.repeat(new[top[cur]], per, axis=0)
        n = len(g)
        w, c, left = rollouts(g, np.full(n, s.pv - 1), np.full(n, min(C.CAP, s.reach + 1)), np.repeat(done, n, axis=0),
                              np.tile(seqs, (k, 1)), nrng)
        sc = np.where(w, 1 - 0.01 * c, -0.02 * np.minimum(left, 20)).reshape(k, per).mean(axis=1)
        wins[cur] += w.reshape(k, per).mean(axis=1)
        score[cur] += sc
        tot += 1
        if time.time() - t0 > budget or tot >= 12:
            break
        if tot in (2, 5) and len(cur) > 3:                 # on garde la moitié la plus prometteuse
            cur = cur[np.argsort(-score[cur], kind="stable")[:max(3, len(cur) // 2)]]
    b = cur[int(np.argmax(score[cur]))]
    return divmod(int(cell[top[b]]), Q), wins[b] / tot
