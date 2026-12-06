"""Choix du prochain essai : celui qui laissera le moins de codes possibles, quelle que soit la lecture des ronds noirs."""
import numpy as np

from . import rules as V


def alive(history):
    """(possibles [lecture, code], fiable) d'après les essais [(essai, blancs, noirs)] ; fiable = les noirs ont pu servir."""
    ok = np.ones((3, 256), bool)
    for g, w, b in history:
        ok &= V.REPLY[:, V.INDEX[g]] == 5 * w + b
    if ok.any():
        return ok, True
    ok[:] = True                                    # noirs contradictoires : on ne croit plus que les blancs
    for g, w, _ in history:
        ok &= V.WHITE[V.INDEX[g]] == w
    return ok, False


def best(history):
    """(essai, nombre de codes possibles, noirs fiables) ; essai None si les blancs eux-mêmes se contredisent."""
    ok, sure = alive(history)
    codes = np.flatnonzero(ok.any(0))
    if not len(codes):
        return None, 0, sure
    if len(codes) == 1:
        return V.CODES[codes[0]], 1, sure
    if not history:
        return (0, 0, 1, 1), 256, True              # résultat du calcul ci-dessous, mémorisé
    return V.CODES[int(scores(ok, sure).argmin())], len(codes), sure


def scores(ok, sure):
    out = np.full(256, np.inf)
    cand = ok.any(0)
    codes = np.flatnonzero(cand)
    sub = ok[:, codes]
    w = V.WEIGHT[:, None] * sub
    w = w / w.sum()
    for g in range(256):
        r = V.REPLY[:, g, codes] if sure else np.broadcast_to(V.WHITE[g, codes] * 5, sub.shape)
        seen = np.zeros((25, len(codes)), bool)
        seen[r[sub], np.nonzero(sub)[1]] = True
        mass = np.bincount(r[sub], w[sub], 25)
        left = seen.sum(1)
        left[20] = 0                                # 4 blancs : fini
        out[g] = (mass * np.log1p(left * 1.0)).sum() - 1e-6 * cand[g]
    return out
