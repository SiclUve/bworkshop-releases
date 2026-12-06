"""Minogolem séculaire (quête « Une âme en peine ») : sortir du labyrinthe avant de mourir.

Le joueur (momie) : 1 PM, perd 1 PV par tour. Sorts :
  Déplacement rapide : +1 PM ce tour (2 cases), relance 10 tours ;
  Décalage : pousse un mur mobile d'1 case ; le joueur prend sa place, relance 10 tours ;
  Placidité : -1 PV, relances des deux sorts -1 (peut se lancer plusieurs fois).
Les 4 Minogolems (Séculaire = principal, Sang, Sel, Or) sont aux 4 points cardinaux et échangent leur place.
Chaque tour, l'état annoncé (Sang, Sel ou Or) fait échanger le Séculaire avec ce Minogolem ; puis un mur
apparaît collé au joueur, du côté opposé à celui où se trouve le Séculaire (si la case est libre).
Les états se lisent par blocs de 4 dans les enchantements : a, b, puis le troisième, puis b à nouveau.

Règles et labyrinthe recoupés sur des guides communautaires et quatre vidéos Dofus 3 ; la recherche et
l'évaluation de ce fichier sont originales.
"""
from collections import deque
from dataclasses import dataclass
from functools import lru_cache

GRID = (
    "#####################",
    "#G......#.....#######",
    "#.#.#.###.#.#.#######",
    "#.#.......#.....#####",
    "#.#.###.#.###.#.#####",
    "#.............#...###",
    "#.###.#.###.#.#.#.###",
    "#...#.#.....#.......#",
    "###.#.#.###.#.#.###.#",
    "#.......#.....#.#...#",
    "#.###.#.#.###.#.#.#.#",
    "#.....#.....#.......#",
    "#.#.#.#.#.#.#.###.#.#",
    "#...#...#.#.......#.#",
    "###.###.#.###.#.#.#.#",
    "###.................#",
    "#####.#.#.#.#.#.###.#",
    "#####...#.....#.....#",
    "#######.#.###.#.#.#.#",
    "#######............S#",
    "#####################",
)
H, W = len(GRID), len(GRID[0])
START = (19, 19)
START_ALT = (19, 18)
GOAL = (1, 1)
HP0 = 49                      # après le 1er tour passé sans bouger
COOLDOWN = 10
DIRS = {"N": (-1, 0), "S": (1, 0), "O": (0, -1), "E": (0, 1)}
OPP = {"N": "S", "S": "N", "O": "E", "E": "O"}
DIR_FR = {"N": "haut-droite", "S": "bas-gauche", "O": "haut-gauche", "E": "bas-droite"}
STATES = ("Sang", "Sel", "Or")
KIND = {"Sang": "Sa", "Sel": "Se", "Or": "O"}
NAME = {"P": "Séculaire", "Sa": "Sang", "Se": "Sel", "O": "Or"}
ENEMY0 = (("N", "Se"), ("S", "O"), ("O", "P"), ("E", "Sa"))   # disposition au début du combat (deux vidéos Dofus 3)


def fixed_wall(p):
    r, c = p
    return not (0 <= r < H and 0 <= c < W) or GRID[r][c] == "#"


@dataclass(frozen=True)
class State:
    pos: tuple
    hp: int
    cd_move: int          # relance de Déplacement rapide
    cd_push: int          # relance de Décalage
    walls: frozenset      # murs mobiles


def start_state(pos=START):
    return State(pos, HP0, 0, 0, frozenset())


def blocked(p, walls):
    return fixed_wall(p) or p in walls


def add(p, d):
    return p[0] + DIRS[d][0], p[1] + DIRS[d][1]


def third(a, b):
    """Troisième état d'un bloc a, b, ?, b."""
    rest = [s for s in STATES if s not in (a, b)]
    return rest[0] if a != b and len(rest) == 1 else None


def complete_block(a, b):
    z = third(a, b)
    return [a, b, z, b] if z else None


def swap(enemy, info):
    """enemy : tuple ((côté, sorte), ...). Le Séculaire échange sa place avec le Minogolem annoncé."""
    if info not in KIND:
        return enemy
    d = dict(enemy)
    p_side = next(k for k, v in d.items() if v == "P")
    t_side = next(k for k, v in d.items() if v == KIND[info])
    d[p_side], d[t_side] = d[t_side], d[p_side]
    return tuple(sorted(d.items()))


def spawn_cell(pos, enemy):
    p_side = next(k for k, v in enemy if v == "P")
    return add(pos, OPP[p_side])


def spawn_wall(s, enemy):
    t = spawn_cell(s.pos, enemy)
    if blocked(t, s.walls) or t == s.pos:
        return s
    return State(s.pos, s.hp, s.cd_move, s.cd_push, s.walls | {t})


@dataclass(frozen=True)
class Action:
    placid: int = 0          # nombre de Placidité lancées d'abord
    kind: str = "WAIT"       # WAIT, MOVE, MOVE2, PUSH
    dirs: str = ""

    def describe(self):
        parts = []
        if self.placid:
            parts.append(f"Placidité ×{self.placid}")
        if self.kind == "MOVE":
            parts.append(f"avancez d'1 case {DIR_FR[self.dirs]}")
        elif self.kind == "MOVE2":
            parts.append("Déplacement rapide, puis 2 cases : " + " puis ".join(DIR_FR[d] for d in self.dirs))
        elif self.kind == "PUSH":
            parts.append(f"Décalage sur le mur {DIR_FR[self.dirs]} (vous prenez sa place)")
        else:
            parts.append("ne bougez pas")
        return ", ".join(parts)


def tick(s):
    """Début de tour : -1 PV, relances -1."""
    return State(s.pos, s.hp - 1, max(0, s.cd_move - 1), max(0, s.cd_push - 1), s.walls)


def actions(s):
    """Actions possibles d'un tour (après tick). Renvoie [(Action, état après l'action)]."""
    out = []
    for n in sorted({0, s.cd_move, s.cd_push}):
        if n >= s.hp:
            continue
        b = State(s.pos, s.hp - n, max(0, s.cd_move - n), max(0, s.cd_push - n), s.walls)
        out.append((Action(n, "WAIT"), b))
        for d in DIRS:
            p = add(b.pos, d)
            if not blocked(p, b.walls):
                out.append((Action(n, "MOVE", d), State(p, b.hp, b.cd_move, b.cd_push, b.walls)))
        if b.cd_move == 0:
            for d1 in DIRS:
                p1 = add(b.pos, d1)
                if blocked(p1, b.walls):
                    continue
                for d2 in DIRS:
                    p2 = add(p1, d2)
                    if blocked(p2, b.walls) or p2 == b.pos:
                        continue
                    out.append((Action(n, "MOVE2", d1 + d2), State(p2, b.hp, COOLDOWN, b.cd_push, b.walls)))
        if b.cd_push == 0:
            for d in DIRS:
                w = add(b.pos, d)
                if w not in b.walls:
                    continue
                behind = add(w, d)
                if blocked(behind, b.walls):
                    continue
                walls = (b.walls - {w}) | {behind}
                out.append((Action(n, "PUSH", d), State(w, b.hp, b.cd_move, COOLDOWN, walls)))
    return out


def play_turn(s, action, enemy, info):
    """Un tour complet : tick, action, échange annoncé, mur. Renvoie (état, ennemis, case du mur)."""
    s = tick(s)
    for a, n in actions(s):
        if a == action:
            s = n
            break
    else:
        raise ValueError(f"action impossible : {action}")
    enemy = swap(enemy, info)
    wall = spawn_cell(s.pos, enemy)
    if s.pos != GOAL:
        s = spawn_wall(s, enemy)
    return s, enemy, wall


@lru_cache(maxsize=50000)
def _distances(walls):
    """Distance de marche jusqu'à la sortie, pour toutes les cases, avec ces murs mobiles."""
    if GOAL in walls:        # sortie murée
        return {}
    dist = {GOAL: 0}
    q = deque([GOAL])
    while q:
        p = q.popleft()
        for d in DIRS:
            a = add(p, d)
            if a not in dist and not blocked(a, walls):
                dist[a] = dist[p] + 1
                q.append(a)
    return dist


def turns_to_goal(s):
    """Tours minimum pour sortir sans nouveau mur ni Placidité : 1 case par tour, 2 quand Déplacement rapide est prêt."""
    d = _distances(s.walls).get(s.pos)
    if d is None:
        return 999
    first = max(1, s.cd_move)
    t = 0
    while t + (1 + (t - first) // COOLDOWN if t >= first else 0) < d:
        t += 1
    return t


def _cost(pos, walls, cd_move, cd_push):
    t = turns_to_goal(State(pos, 0, cd_move, 0, walls))
    if t >= 999:             # muré : il faudra pousser un mur, au prix de l'attente (ou des Placidités)
        t = turns_to_goal(State(pos, 0, cd_move, 0, frozenset())) + 6 + cd_push
    return t


def value(s):
    """PV estimés à la sortie, moins le risque : ce que coûterait le détour si une des 4 prochaines cases du plus
    court chemin était murée (chaque mur apparaît collé au joueur, donc sur ces cases environ 1 fois sur 4)."""
    if s.pos == GOAL:
        return 1000.0 + s.hp
    if GOAL in s.walls:      # la sortie est dans un angle : ce mur ne se pousse presque jamais
        return -1000.0
    base = _cost(s.pos, s.walls, s.cd_move, s.cd_push)
    v = s.hp - base - 0.1 * s.cd_push
    dist, p, risk = _distances(s.walls), s.pos, 0.25
    if p in dist:
        for _ in range(4):
            if dist[p] <= 1:
                break
            p = next(q for q in (add(p, d) for d in DIRS) if dist.get(q, 999) == dist[p] - 1)
            detour = _cost(s.pos, s.walls | {p}, s.cd_move, s.cd_push) - base
            v -= risk * min(detour, 6 + s.cd_push)
            risk *= 0.8
    return v


def solve(s, enemy, infos, width=200):
    """Meilleure suite d'actions sur les états connus `infos`, positions identiques fusionnées. None si bloqué."""
    layer = {s: []}
    best = None
    for info in infos:
        enemy = swap(enemy, info)
        nxt = {}
        for st, path in layer.items():
            t = tick(st)
            if t.hp <= 0:
                continue
            for a, n in actions(t):
                if n.pos == GOAL:
                    return path + [a]
                n = spawn_wall(n, enemy)
                if n not in nxt:
                    nxt[n] = path + [a]
        if not nxt:
            break
        keep = sorted(nxt, key=value, reverse=True)[:width]
        layer = {n: nxt[n] for n in keep}
        best = layer[keep[0]]
    return best
