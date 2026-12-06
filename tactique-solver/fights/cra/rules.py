"""Le destin de Kalisthe (Malédiction de Crâ) : damier de 12 rangées sur 8 colonnes d'élémentaires.

Règles et placement de départ : effets des sorts 7205, 7208, 7210, 7267, 7298, 7308 et 7312 (données du jeu).
  - Contrôle : 1 PA, -1 PV, en ligne, portée 2-3 puis +1 par lancer (9 fois au plus). La cible (pas éteinte) et
    l'élémentaire devant la Malédiction échangent leurs places, puis la Malédiction se déplace.
  - Flèche : 1 PA, portée 2 : traverse les élémentaires identiques (8 directions) jusqu'à la ligne rouge. Si elle
    l'atteint et que l'élément n'est pas déjà fait : +5 PV, tous les traversés s'éteignent. Sinon, rien. La
    Malédiction ne bouge pas.
  - Déplacements : cycles de 8. Les 4 premiers sont les colonnes 0-3 dans un ordre tiré au sort, les 4 suivants les
    colonnes 4-7 dans le même ordre. Deux des 24 ordres ont un défaut dans les données : elle y reste une fois sur place.
Grille : (r, c), r = 0 ligne rouge, r = 11 rangée la plus proche du joueur ; joueur en r = 13, Malédiction en r = -2.
Ici r est décalé de R0 pour rester positif.
"""
from dataclasses import dataclass, replace
from itertools import permutations

ROWS, COLS = 12, 8
R0, C0 = 3, 1
H, W = ROWS + 2 + R0 + 1, COLS + 2
PV, PA, PM, CAP = 10, 10, 10, 12         # CAP : portée maximale de Contrôle
EAU, FEU, AIR, TERRE = 0, 1, 2, 3
NAMES = ("eau", "feu", "air", "terre")
_CELLS = {
    FEU: (217, 271, 325, 259, 313, 367, 287, 341, 395, 274, 328, 382, 275, 329, 383, 317, 371, 425, 345, 399, 453, 332, 386, 440),
    TERRE: (231, 285, 339, 272, 326, 380, 273, 327, 381, 261, 315, 369, 289, 343, 397, 330, 384, 438, 331, 385, 439, 319, 373, 427),
    EAU: (244, 298, 352, 245, 299, 353, 246, 300, 354, 301, 355, 409, 302, 356, 410, 303, 357, 411, 304, 358, 412, 359, 413, 467),
    AIR: (258, 312, 366, 232, 286, 340, 260, 314, 368, 288, 342, 396, 316, 370, 424, 290, 344, 398, 426, 318, 372, 400, 346, 454)}


def _rc(cell):
    rang, col = divmod(cell, 14)
    e = 2 * col + rang % 2
    return (rang - e) // 2, (rang + e) // 2 - 15


START = [0] * 96
for _e, _cs in _CELLS.items():
    for _q in _cs:
        _r, _c = _rc(_q)
        START[_r * COLS + _c] = _e
START = tuple(START)                     # élément par case ; +4 = éteint

# ordres possibles : colonne visitée (0-3) aux rangs 1 à 4 (None : reste sur place)
ORDERS = [p for p in permutations(range(4)) if p not in ((1, 3, 2, 0), (1, 2, 0, 3))] + [(1, 3, 2, None), (1, 2, None, 3)]


def rc(r, c):
    """Case (rangée, colonne) -> case de la grille affichée."""
    return r + R0, c + C0


def of(cell):
    return cell[0] - R0, cell[1] - C0


def cycle(order):
    """Les 8 colonnes d'un cycle."""
    out = []
    for half in (0, 4):
        for x in order:
            out.append(out[-1] if x is None else x + half)
    return tuple(out)


CYCLES = tuple(cycle(o) for o in ORDERS)
# Les 4 icônes affichées au-dessus d'elle donnent l'ordre : lues de droite à gauche, ce sont les 4 premières colonnes
# (vu sur 3 cycles d'une vidéo Dofus 3 de mai 2026). Texte affiché -> numéro d'ordre.
_ROMAN = ("I", "II", "III", "IV")
_FULL = [{(1, 3, 2, None): (1, 3, 2, 0), (1, 2, None, 3): (1, 2, 0, 3)}.get(o, o) for o in ORDERS]
ICONS = {" ".join(_ROMAN[x] for x in reversed(o)): k for k, o in enumerate(_FULL)}


@dataclass(frozen=True)
class State:
    grid: tuple = START
    boss: int = None                     # colonne de la Malédiction
    me: int = 5
    pv: int = PV
    pa: int = PA
    pm: int = PM
    reach: int = 3
    done: frozenset = frozenset()
    tour: int = 0                        # rang dans le cycle (0 à 7)
    orders: tuple = tuple(range(24))     # cycles encore possibles ; () : modèle contredit, tirage au hasard

    def won(self):
        return len(self.done) == 4


def seen(s, col):
    """La Malédiction est vue en `col` (au rang s.tour)."""
    left = tuple(k for k in s.orders if CYCLES[k][s.tour] == col)
    return replace(s, boss=col, orders=left)


def icons(s, k):
    """L'ordre du cycle est lu sur les icônes : on sait où elle est et où elle ira jusqu'à la fin du cycle."""
    return replace(s, orders=(k,), boss=CYCLES[k][s.tour])


def next_cols(s):
    """Colonnes possibles après le prochain Contrôle : {colonne: poids}"""
    if not s.orders:
        return {c: 1 for c in range(COLS)}
    out, t = {}, (s.tour + 1) % 8
    for k in (range(24) if t == 0 else s.orders):
        c = CYCLES[k][t]
        out[c] = out.get(c, 0) + 1
    return out


def control(s, r, c, boss=None):
    """Contrôle sur (r, c) depuis la colonne c ; `boss` : colonne d'arrivée (None : inconnue)."""
    g, i, j = list(s.grid), r * COLS + c, s.boss
    if g[i] < 4:
        g[i], g[j] = g[j], g[i]
    t = (s.tour + 1) % 8
    n = replace(s, grid=tuple(g), boss=None, me=c, pv=s.pv - 1, pa=s.pa - 1, reach=min(CAP, s.reach + 1), tour=t,
                orders=tuple(range(24)) if t == 0 and s.orders else s.orders)
    return n if boss is None else seen(n, boss)


def flood(grid, c):
    """Cases traversées par une Flèche depuis la colonne c (la ligne rouge arrête la propagation)."""
    a = (ROWS - 1) * COLS + c
    e, out, todo = grid[a] % 4, {a}, [a]
    while todo:
        i = todo.pop()
        r, q = divmod(i, COLS)
        if r == 0:
            continue
        for dr in (-1, 0, 1):
            for dq in (-1, 0, 1):
                x, y = r + dr, q + dq
                j = x * COLS + y
                if 0 <= x < ROWS and 0 <= y < COLS and j not in out and grid[j] % 4 == e:
                    out.add(j)
                    todo.append(j)
    return out


def ready(s, c):
    """Élément que la Flèche de la colonne c valide, ou None."""
    e = s.grid[(ROWS - 1) * COLS + c]
    if e >= 4 or e in s.done:
        return None
    return e if any(i < COLS for i in flood(s.grid, c)) else None


def arrow(s, c):
    e = ready(s, c)
    if e is None:
        return replace(s, me=c, pa=s.pa - 1)
    hit = flood(s.grid, c)
    return replace(s, me=c, pa=s.pa - 1, pv=min(PV, s.pv + 5), done=s.done | {e},
                   grid=tuple(v % 4 + 4 if i in hit else v for i, v in enumerate(s.grid)))
