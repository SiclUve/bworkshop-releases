"""Règles du combat tactique de Rainikrone (quête « Le bonheur est dans le spray »).

Aucune dépendance graphique : tout se teste sans le jeu.

Plateau : 11 x 11 cases en losange, vu en iso. (r, c) = (ligne, colonne) ; r vers le bas-gauche, c vers le
bas-droite à l'écran (voir detect.py). Le joueur part du centre (5, 5), sans glyphe. Les 4 coins sont les glyphes
roses à activer. Le joueur a un seul sort utile : un bond d'une case (N, S, E, O).

Effet d'un glyphe quand on atterrit dessus (les effets s'enchaînent) :
  JAUNE -> devient ROUGE, on avance encore d'une case dans le même sens ;
  VERT  -> devient JAUNE, on revient sur la case précédente du trajet ;
  ROUGE -> devient VERT, les 4 voisines tournent JAUNE -> ROUGE -> VERT -> NOIR -> JAUNE, on s'arrête ;
  NOIR  -> devient ROUGE, on revient sur la dernière case sans glyphe visitée (centre ou coin déjà pris) ;
  ROSE  -> devient vide, Rainikrone perd 1 PV.
Le trajet (« trajectory ») est une pile : un bond ou une avance empile, un VERT dépile.
Ce modèle suit la description officielle du sort (Pirouette majestueuse) et les guides, et des bonds de deux vidéos
Dofus 3 (2025) sont reproduits sans écart.
"""
from dataclasses import dataclass

EMPTY, YELLOW, RED, GREEN, BLACK, PINK = 0, 1, 2, 3, 4, 5
NAMES = {EMPTY: "vide", YELLOW: "jaune", RED: "rouge", GREEN: "vert", BLACK: "noir", PINK: "rose"}
LETTER = {EMPTY: ".", YELLOW: "J", RED: "R", GREEN: "V", BLACK: "N", PINK: "P", -1: "#"}
FROM_LETTER = {"J": YELLOW, "R": RED, "V": GREEN, "N": BLACK, "P": PINK, ".": EMPTY,
               "Y": YELLOW, "G": GREEN, "B": BLACK}

# # = hors plateau, G = coin rose, S = départ, . = glyphe de couleur
LAYOUT = (
    "G....#....G",
    ".....#.....",
    "...........",
    "...........",
    "...........",
    "##...S...##",
    "...........",
    "...........",
    "...........",
    ".....#.....",
    "G....#....G",
)
H = len(LAYOUT)
W = len(LAYOUT[0])
N = W * H
WALL = frozenset(r * W + c for r in range(H) for c in range(W) if LAYOUT[r][c] == "#")
CORNERS = tuple(r * W + c for r in range(H) for c in range(W) if LAYOUT[r][c] == "G")
START = next(r * W + c for r in range(H) for c in range(W) if LAYOUT[r][c] == "S")
PLAYABLE = tuple(i for i in range(N) if i not in WALL and i not in CORNERS and i != START)

DIRS = (("N", -1, 0), ("S", 1, 0), ("O", 0, -1), ("E", 0, 1))
DIR_FR = {"N": "haut-droite", "S": "bas-gauche", "O": "haut-gauche", "E": "bas-droite"}

# Voisins orthogonaux sur le plateau, précalculés.
NEIGH = []
for _i in range(N):
    _r, _c = divmod(_i, W)
    NEIGH.append(tuple(
        (_r + dr) * W + (_c + dc) for _, dr, dc in DIRS
        if 0 <= _r + dr < H and 0 <= _c + dc < W and (_r + dr) * W + (_c + dc) not in WALL))
STEP = {}
for _i in range(N):
    _r, _c = divmod(_i, W)
    for _d, (_, dr, dc) in enumerate(DIRS):
        nr, nc = _r + dr, _c + dc
        STEP[_i, _d] = nr * W + nc if 0 <= nr < H and 0 <= nc < W and nr * W + nc not in WALL else -1
CYCLE = bytes([0, 2, 3, 4, 1, 5])  # jaune->rouge->vert->noir->jaune ; vide et rose ne bougent pas


def initial_grid(colors):
    """colors : dict {index: couleur} pour les cases jouables (les absentes sont jaunes)."""
    g = bytearray(N)
    for i in PLAYABLE:
        g[i] = colors.get(i, YELLOW)
    for i in CORNERS:
        g[i] = PINK
    return bytes(g)


def parse(text):
    """Grille texte 11 lignes (J R V N, # / P / . ignorés à leur place) -> grille."""
    rows = [ln.strip().replace(" ", "") for ln in text.strip().splitlines() if ln.strip()]
    if len(rows) != H or any(len(r) != W for r in rows):
        raise ValueError(f"il faut {H} lignes de {W} caractères")
    colors = {}
    for i in PLAYABLE:
        r, c = divmod(i, W)
        ch = rows[r][c].upper()
        if ch not in FROM_LETTER or FROM_LETTER[ch] in (EMPTY, PINK):
            raise ValueError(f"case ({r},{c}) : '{ch}' n'est pas J/R/V/N")
        colors[i] = FROM_LETTER[ch]
    return initial_grid(colors)


def show(grid, player=None):
    out = []
    for r in range(H):
        row = ""
        for c in range(W):
            i = r * W + c
            row += "@" if i == player else ("#" if i in WALL else LETTER[grid[i]])
        out.append(row)
    return "\n".join(out)


@dataclass(frozen=True)
class State:
    grid: bytes        # couleur de chaque case
    traj: tuple        # pile du trajet, la case du joueur en dernier
    pinks: int         # coins roses restants

    @property
    def pos(self):
        return self.traj[-1]


def start_state(grid):
    return State(grid, (START,), sum(1 for i in CORNERS if grid[i] == PINK))


def _resolve(g, traj, d_r, d_c):
    """Enchaîne les effets à partir de traj[-1]. Modifie g et traj. Renvoie (rose prise ?, journal)."""
    seen = set()
    log = []
    while True:
        idx = traj[-1]
        col = g[idx]
        if col == EMPTY:
            return False, log
        key = idx * 8 + col
        if key in seen:  # sécurité anti-boucle
            return False, log
        seen.add(key)
        r, c = divmod(idx, W)
        if col == YELLOW:
            g[idx] = RED
            nr, nc = r + d_r, c + d_c
            log.append(("jaune", idx))
            if not (0 <= nr < H and 0 <= nc < W) or nr * W + nc in WALL:
                return False, log
            traj.append(nr * W + nc)
        elif col == GREEN:
            g[idx] = YELLOW
            log.append(("vert", idx))
            if len(traj) < 2:
                return False, log
            traj.pop()
            p = traj[-1]
            pr, pc = divmod(p, W)
            d_r, d_c = pr - r, pc - c
        elif col == RED:
            g[idx] = GREEN
            for n in NEIGH[idx]:
                g[n] = CYCLE[g[n]]
            log.append(("rouge", idx))
            return False, log
        elif col == BLACK:
            g[idx] = RED
            log.append(("noir", idx))
            for k in range(len(traj) - 2, -1, -1):
                if g[traj[k]] == EMPTY:
                    if traj[k] != idx:
                        traj.append(traj[k])
                    break
            return False, log
        else:  # PINK
            g[idx] = EMPTY
            log.append(("rose", idx))
            return True, log


def jump(state, d, with_log=False):
    """Bond dans la direction d (0..3). None si impossible."""
    t = STEP[state.pos, d]
    if t < 0:
        return None
    traj = list(state.traj)
    traj.append(t)
    if state.grid[t] == EMPTY:
        ns = State(state.grid, _trim(state.grid, traj), state.pinks)
        return (ns, []) if with_log else ns
    g = bytearray(state.grid)
    _, dr, dc = DIRS[d]
    took, log = _resolve(g, traj, dr, dc)
    ns = State(bytes(g), _trim(g, traj), state.pinks - took)
    return (ns, log) if with_log else ns


def _trim(g, traj):
    """Coupe le bas de la pile sous la dernière case vide (centre / coin pris).

    Une case vide le reste pour toujours. Un retour en arrière (VERT) s'arrête dessus et un NOIR n'y va pas plus bas :
    ce qui est dessous ne servira plus jamais. Ne change donc rien au jeu, mais rend les états comparables.
    """
    for k in range(len(traj) - 1, -1, -1):
        if g[traj[k]] == EMPTY:
            return tuple(traj[k:])
    return tuple(traj)


def replay(grid, moves):
    """Rejoue une suite de directions ; renvoie la liste des (état, journal) après chaque bond."""
    s = start_state(grid)
    out = []
    for d in moves:
        s, log = jump(s, d, with_log=True)
        out.append((s, log))
    return out
