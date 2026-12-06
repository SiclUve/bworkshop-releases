"""En ce jardin qui nous unit (Dofus Tacheté) : carte « Jardin paradoxal » et règles des souffles.

Carte relevée case par case sur deux vidéos Dofus 3 (novembre 2025 et octobre 2026), repérée depuis la case de départ :
ligne -> colonnes praticables, puis les rochers (bloquent la vue) et les trous (la vue passe).
"""
from dataclasses import dataclass, replace

ROWS = {-9: "0:2", -8: "-9:-8 0:4", -7: "-9:-7 0:4", -6: "-9:5", -5: "-9:5", -4: "-9:7", -3: "-9:9", -2: "-9:9", -1: "-10:9",
        0: "-10:9", 1: "-10:9", 2: "-9:8", 3: "-7:7", 4: "-7:7", 5: "-7:6", 6: "-5:5", 7: "-5:3", 8: "0:3"}
_ROCKS = {(-8, -1), (-8, 5), (-7, -1), (-7, 5), (-4, 8), (-4, 9), (-3, -10), (-2, -10), (1, -5), (1, -4), (1, -3), (2, -5),
          (2, -4), (2, -3), (2, 3), (2, 4), (3, -9), (3, -8), (3, -5), (3, -4), (3, 3), (3, 4), (7, -1), (8, -2), (8, -1)}
_HOLES = {(-3, -1), (-3, 0), (-3, 1), (-1, 7), (1, -2), (2, 5), (6, -1)}
START = (11, 11)                        # décalage : une rangée vide tout autour


def rel(*q):
    """(ligne, colonne) comptées depuis la case de départ -> case de la grille"""
    return START[0] + q[0], START[1] + q[1]


ROCKS = frozenset(rel(*q) for q in _ROCKS)
HOLES = frozenset(rel(*q) for q in _HOLES)
FLOOR = frozenset(rel(r, c) for r, t in ROWS.items() for p in t.split()
                  for c in range(int(p.split(":")[0]), int(p.split(":")[1]) + 1)) - ROCKS - HOLES
ALL = FLOOR | ROCKS | HOLES
H = max(r for r, _ in ALL) + 2
W = max(c for _, c in ALL) + 2
REFLET = rel(-2, -8)
DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))
DIR_FR = {(1, 0): "bas-gauche", (-1, 0): "haut-droite", (0, 1): "bas-droite", (0, -1): "haut-gauche"}
PV, PA, PM = 50, 10, 1
NOIR, BLANC = "N", "B"
FR = {NOIR: "noir", BLANC: "blanc"}


@dataclass(frozen=True)
class State:
    me: tuple
    blacks: frozenset
    whites: frozenset
    pv: int = PV
    pa: int = PA
    pm: int = PM
    cd: int = 0                         # tours avant de relancer Réciprocité
    turn: int = 1
    walls: frozenset = frozenset({REFLET})      # cases occupées qui ne sont pas des souffles

    def won(self):
        return not self.blacks or not self.whites


def aligned(q, p):
    return (q[0] == p[0]) != (q[1] == p[1])


def flip(s, cell, arrive):
    """Le souffle en `cell` arrive en `arrive` : il change de couleur, ainsi que tous ceux en ligne d'`arrive`."""
    nb, nw = set(), set()
    for q in s.blacks:
        if q == cell:
            nw.add(arrive)
        else:
            (nw if aligned(q, arrive) else nb).add(q)
    for q in s.whites:
        if q == cell:
            nb.add(arrive)
        else:
            (nb if aligned(q, arrive) else nw).add(q)
    return frozenset(nb), frozenset(nw)


def targets(s):
    """Vibration : premier souffle visible dans chaque direction, [(case, direction)]"""
    out = []
    for d in DIRS:
        r, c = s.me
        while True:
            r, c = r + d[0], c + d[1]
            q = (r, c)
            if q in s.blacks or q in s.whites:
                out.append((q, d))
                break
            if q in ROCKS or q in s.walls or not (0 <= r < H and 0 <= c < W):
                break
    return out


def arrival(s, q, d):
    k = 1 if q in s.blacks else -1
    t = (q[0] + k * d[0], q[1] + k * d[1])
    ok = t in FLOOR and t not in s.blacks and t not in s.whites and t not in s.walls and t != s.me
    return t if ok else q


def vibrate(s, q, d):
    b, w = flip(s, q, arrival(s, q, d))
    return replace(s, blacks=b, whites=w, pv=s.pv - 1, pa=s.pa - 1)


def swap(s, q):
    b, w = flip(s, q, s.me)
    return replace(s, me=q, blacks=b, whites=w, pv=s.pv - 3, pa=s.pa - 2, cd=2)


def swap_targets(s):
    return [q for q in s.blacks | s.whites if 2 <= abs(q[0] - s.me[0]) + abs(q[1] - s.me[1]) <= 5]


def walk(s, d):
    return replace(s, me=(s.me[0] + d[0], s.me[1] + d[1]), pm=s.pm - 1)


def free(s, q):
    return q in FLOOR and q not in s.blacks and q not in s.whites and q not in s.walls


def end_turn(s):
    return replace(s, pa=PA, pm=PM, cd=max(0, s.cd - 1), turn=s.turn + 1, pv=s.pv - 1)


def play(s, a):
    k = a[0]
    if k == "vib":
        return vibrate(s, a[1], a[2])
    if k == "swap":
        return swap(s, a[1])
    if k == "walk":
        return walk(s, a[1])
    return end_turn(s)


def actions(s):
    out = []
    if s.pa >= 1:
        out += [("vib", q, d) for q, d in targets(s)]
    if s.pa >= 2 and not s.cd:
        out += [("swap", q) for q in swap_targets(s)]
    if s.pm:
        out += [("walk", d) for d in DIRS if free(s, (s.me[0] + d[0], s.me[1] + d[1]))]
    return out
