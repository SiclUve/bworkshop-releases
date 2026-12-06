"""Grougalorasalar (quête « Un nouvel héritier ») : choisir la meilleure fin de tour.

Les piliers et le motif central changent chaque tour de façon imprévisible : on optimise le tour en cours, en gardant
le plus de lancers possible pour la suite.

Règles (guide communautaire + infobulles des sorts) :
  - le motif noir et blanc autour du centre de la carte est reporté autour du joueur en fin de tour ;
  - un noir sur un pilier : le dragon avance (8 cases = perdu) ; sinon Crocoburio avance (14 cases = gagné) ;
  - un blanc sur un pilier recharge de 1 le sort de ce pilier ;
  - interdit de finir sur la case de début de tour ou sur une case noire du centre ;
  - finir sur une case blanche du centre recharge les 4 sorts de 1.
  - Rejet (sort 11569, « recule de 3 ») : 3 cases en ligne, 2 en diagonale (MÀJ 2.32 : une diagonale compte double,
    un nombre impair est arrondi au pair supérieur ; vu aussi en vidéo sur Dofus 3). Rejet et Attrait (« avance de 3 »)
    s'arrêtent devant un obstacle, comme tout recul ou avance du jeu.
Confirmé en vidéo Dofus 3 : la recharge maximale est de 4 (jauges de 4 cases au sol).
Non vérifié en jeu : si deux piliers du même sort touchés rechargent 1 ou 2 (supposé : 2).
"""
from collections import namedtuple

N = 27                        # grille de saisie ; le centre de la carte est la case CENTER
CENTER = (13, 13)             # (r, c)
SPELLS = ("T", "V", "J", "R")
NAME = {"T": "Indécision", "V": "Reflet", "J": "Rejet", "R": "Attrait"}
COLOR_FR = {"T": "bleu-vert", "V": "vert", "J": "jaune", "R": "rouge"}
ORTHO = ((0, 1), (0, -1), (1, 0), (-1, 0))
DIAG = ((1, 1), (1, -1), (-1, 1), (-1, -1))
MAX_CHARGE = 4

Cast = namedtuple("Cast", "spell target dest short")      # short : déplacement arrêté par un obstacle
End = namedtuple("End", "cell casts black white center_white charges score")


# Forme de la salle relevée case par case sur la capture du guide, en coordonnées d'écran comptées depuis le centre :
# v (c + r, vers le bas) -> intervalles de u (c - r, vers la droite, de 2 en 2).
_SURE = {
    -11: ((-7, -7), (-1, 1), (9, 11)),
    -10: ((-10, -6), (-2, 12)),
    -9: ((-9, 11),),
    -8: ((-10, 10),),
    -7: ((-9, 11),),
    -6: ((-8, 10),),
    -5: ((-9, 11),),
    -4: ((-10, 10),),
    -3: ((-11, 11),),
    -2: ((-10, 12),),
    -1: ((-11, 11),),
    0: ((-10, 12),),
    1: ((-11, 11),),
    2: ((-10, 12),),
    3: ((-9, 11),),
    4: ((-10, 10),),
    5: ((-9, 11),),
    6: ((-10, 10),),
    7: ((-11, 11),),
    8: ((-10, 12),),
    9: ((-9, 11),),
    10: ((-10, 10),),
    11: ((-9, -7), (-1, 9)),
    12: ((-10, -10), (0, 0), (4, 4)),
}
# cases du bord à moitié cachées par les murets : un pilier peut s'y trouver, mais on n'y atterrit pas
_EDGE = {
    -11: ((-9, -9),),
    -9: ((-11, -11),),
    -8: ((12, 12),),
    -7: ((-11, -11),),
    -6: ((-10, -10), (12, 12)),
    -4: ((12, 12),),
    -2: ((-12, -12),),
    -1: ((13, 13),),
    0: ((-12, -12),),
    1: ((13, 13),),
    2: ((-12, -12),),
    3: ((-11, -11),),
    4: ((12, 12),),
    6: ((12, 12),),
    9: ((-11, -11),),
    10: ((12, 12),),
    11: ((-11, -11), (-5, -3), (11, 11)),
    12: ((-8, -6), (-2, -2), (2, 2), (6, 10)),
    13: ((-1, -1), (5, 5)),             # piliers vus là sur des vidéos de Dofus 3
}


def _cells(d):
    out = set()
    for v, runs in d.items():
        for a, b in runs:
            for u in range(a, b + 1, 2):
                out.add((CENTER[0] + (v - u) // 2, CENTER[1] + (v + u) // 2))
    return frozenset(out)


ALL = _cells(_SURE) | _cells(_EDGE)
EDGE = _cells(_EDGE) | {p for p in ALL if p[0] + p[1] == sum(CENTER) + 12}     # rangée du bas : au pied du muret
SURE = ALL - EDGE


def in_room(p):
    """Case visible de la salle (bords compris)."""
    return p in ALL


def can_stand(p, blocked=frozenset()):
    return p in SURE and p not in blocked


def slide(p, d, k, stop):
    n = 0
    while n < k:
        q = (p[0] + d[0], p[1] + d[1])
        if stop(q):
            break
        p, n = q, n + 1
    return p, n


def casts(p, pillars, charges, blocked):
    """Lancers possibles depuis p. pillars : {case: sort}."""
    def stop(q):
        return q in pillars or not can_stand(q, blocked)
    out = []
    if charges.get("T", 0):
        for d in ORTHO:
            q = (p[0] + d[0], p[1] + d[1])
            if not stop(q):
                out.append(Cast("T", q, q, False))
    if charges.get("V", 0):
        for dr in range(-2, 3):
            for dc in range(-2, 3):
                t = (p[0] + dr, p[1] + dc)
                q = (p[0] + 2 * dr, p[1] + 2 * dc)
                if abs(dr) + abs(dc) == 2 and t in pillars and not stop(q):
                    out.append(Cast("V", t, q, False))
    if charges.get("J", 0):
        for d in ORTHO + DIAG:
            diag = d in DIAG
            # portée 2 : une diagonale compte déjà 2 ; reculer de 3 en diagonale = 2 cases (règle officielle MÀJ 2.32 :
            # un nombre impair de cases en diagonale est arrondi au pair supérieur)
            far = 2 if diag else 3
            for k in ((1,) if diag else (1, 2)):
                t = (p[0] + d[0] * k, p[1] + d[1] * k)
                if k == 2 and ((p[0] + d[0], p[1] + d[1]) in pillars or (p[0] + d[0], p[1] + d[1]) in blocked):
                    continue                  # pas de ligne de vue
                if t in pillars:
                    q, n = slide(p, (-d[0], -d[1]), far, stop)
                    if n:
                        out.append(Cast("J", t, q, n < far))
    if charges.get("R", 0):
        for d in ORTHO:
            for k in range(1, 7):
                t = (p[0] + d[0] * k, p[1] + d[1] * k)
                if t in pillars:
                    q, n = slide(p, d, 3, stop)
                    if n:
                        out.append(Cast("R", t, q, n < 3))
                    break                     # un pilier coupe la ligne de vue (prudent)
                if not in_room(t) or t in blocked:
                    break
    return out


def value(charges):
    """Des lancers équilibrés valent mieux qu'un sort plein et un autre vide."""
    return sum((0, 4, 7, 9, 10)[min(4, c)] for c in charges.values())


def solve(pos, pillars, black, white, charges, pa=10, blocked=frozenset(), max_charge=MAX_CHARGE):
    """Fins de tour triées, la meilleure d'abord. black / white : décalages (dr, dc) autour du centre."""
    start = tuple(min(max_charge, charges.get(s, 0)) for s in SPELLS)
    seen = {(pos, start): ()}
    frontier = [(pos, start)]
    for _ in range(min(pa, sum(start))):
        nxt = []
        for p, ch in frontier:
            path = seen[p, ch]
            for cs in casts(p, pillars, dict(zip(SPELLS, ch)), blocked):
                k = SPELLS.index(cs.spell)
                key = cs.dest, ch[:k] + (ch[k] - 1,) + ch[k + 1:]
                old = seen.get(key)
                if old is None or (len(old) == len(path) + 1 and
                                   sum(x.short for x in old) > sum(x.short for x in path) + cs.short):
                    if old is None:
                        nxt.append(key)
                    seen[key] = path + (cs,)
        frontier = nxt
    ends = []
    for (p, ch), path in seen.items():
        if p == pos:
            continue
        rel = p[0] - CENTER[0], p[1] - CENTER[1]
        hit = [q for q in ((p[0] + a, p[1] + b) for a, b in black) if q in pillars]
        if hit or rel in black:
            continue
        rech = [q for q in ((p[0] + a, p[1] + b) for a, b in white) if q in pillars]
        after = dict(zip(SPELLS, ch))
        for q in rech:
            after[pillars[q]] = min(max_charge, after[pillars[q]] + 1)
        cw = rel in white
        if cw:
            after = {s: min(max_charge, v + 1) for s, v in after.items()}
        score = value(after) - 0.1 * len(path) - 0.01 * (abs(rel[0]) + abs(rel[1]))
        ends.append(End(p, path, hit, rech, cw, after, score))
    ends.sort(key=lambda e: -e.score)
    return ends


def complete_pattern(seen, hidden):
    """Cases du motif cachées (pilier, personnage) : on reprend la couleur de leurs symétriques si elles sont
    d'accord. seen : {(dr, dc): "N" ou "B" ou ""} ; renvoie ({...}, cases déduites, cases inconnues)."""
    out, guess, unknown = dict(seen), [], []
    for (a, b) in hidden:
        sym = {(a, b), (-a, -b), (a, -b), (-a, b), (b, a), (-b, -a), (b, -a), (-b, a)} - {(a, b)}
        vals = {seen[s] for s in sym if s in seen}
        if len(vals) == 1:
            v = vals.pop()
            out[a, b] = v
            if v:
                guess.append((a, b))
        else:
            unknown.append((a, b))
    return out, guess, unknown
