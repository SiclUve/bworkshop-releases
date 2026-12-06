"""Esprit de Bolgrot (quête « Extinction des feux ») : manger tous les feux. Référence lisible du moteur C.

Cases : index = gy * W + gx (gx vers le bas-droite de l'écran, gy vers le bas-gauche).
Règles : guide communautaire, données des sorts et comportements relevés en jeu (ordre d'attirance,
coins diagonaux, situations mortelles). Les situations seulement SUSPECTES sont interdites par prudence.
Le code et la recherche sont originaux.
"""
import math
from dataclasses import dataclass

# par ligne gy : première case jouable et nombre de cases (la salle est d'un seul tenant)
_SPANS = ((12, 2), (11, 4), (10, 6), (9, 8), (8, 10), (7, 12), (6, 14), (5, 16), (4, 18), (3, 20), (2, 22), (1, 24),
          (0, 26), (0, 27), (0, 28), (1, 28), (2, 28), (3, 28), (4, 27), (5, 26), (6, 25), (7, 24), (8, 22), (9, 20),
          (10, 18), (11, 16), (12, 14), (13, 12), (14, 10), (15, 8), (16, 6))
W = H = 31
PLAYER0 = 14 * W + 15
BOLGROT = 9 * W + 20
OPEN = frozenset(gy * W + x0 + k for gy, (x0, n) in enumerate(_SPANS) for k in range(n)) - {BOLGROT}
ORTHO = ((1, 0), (-1, 0), (0, 1), (0, -1))
DIAG = ((1, 1), (-1, -1), (1, -1), (-1, 1))
PA, PV_MAX = 10, 40                     # PV prudents par défaut : le total réel dépend du personnage, il se saisit
WAVES, WAVE = 6, 6                      # 6 vagues de 6 glyphes, aux tours 1 à 6 (vu sur des vidéos de Dofus 3)
END = 12                                # actions : 0-3 astral, 4-7 double, 8-11 immobilisme, 12 fin de tour


def xy(i):
    return i % W, i // W


def sgn(v):
    return (v > 0) - (v < 0)


@dataclass(frozen=True)
class State:
    player: int
    fires: frozenset
    glyphs: frozenset
    pv: int = PV_MAX
    pa: int = PA
    doubles: int = 0
    turn: int = 6


def won(s):
    return not s.fires and not s.glyphs


def shift(i, dx, dy):
    x, y = xy(i)
    x, y = x + dx, y + dy
    return y * W + x if 0 <= x < W and 0 <= y < H and y * W + x in OPEN else None


def pull(f, t):
    """Pas d'un feu attiré vers t : diagonale si |dx| = |dy|, sinon l'axe le plus long."""
    (fx, fy), (tx, ty) = xy(f), xy(t)
    dx, dy = tx - fx, ty - fy
    if abs(dx) == abs(dy):
        return sgn(dx), sgn(dy)
    return (sgn(dx), 0) if abs(dx) > abs(dy) else (0, sgn(dy))


def dest(f, t):
    st = pull(f, t)
    return None if st == (0, 0) else shift(f, *st)


def order_key(f, t, immo):
    (fx, fy), (tx, ty) = xy(f), xy(t)
    man, diff = abs(fx - tx) + abs(fy - ty), fx - fy
    ang = math.atan2(diff - (tx - ty), -((fx + fy) - (tx + ty)) * 0.5)
    if ang < 0:
        ang += 2 * math.pi
    if immo:
        dx, dy = fx - tx, fy - ty
        quad = (1 if dy < 0 else 2) if dx >= 0 else (3 if dy >= 0 else 0)
        return man, quad, diff, ang, f
    return (man, ang, diff, f) if tx < fx else (man, diff, ang, f)


def attract(fires, t, player, immo, pushed=()):
    occ = set(fires)
    for f in sorted(fires, key=lambda f: (f not in pushed, order_key(f, t, immo))):
        dx, dy = pull(f, t)
        d = dest(f, t)
        if d is None or d == player or d in occ:
            continue
        if dx and dy:
            sides = shift(f, dx, 0), shift(f, 0, dy)
            if any(c is None or c in occ or c == player for c in sides):
                continue
        occ.remove(f)
        occ.add(d)
    return frozenset(occ)


def near(a, b):
    (ax, ay), (bx, by) = xy(a), xy(b)
    return max(abs(ax - bx), abs(ay - by)) == 1


def push_away(fires, k, p0, p1):
    """Feux voisins du feu mangé k repoussés d'une case ; None = collision mortelle. Sinon (feux, [(origine, arrivée)])."""
    kx, ky = xy(k)
    moves = []
    for f in fires:
        if near(f, k):
            x, y = xy(f)
            d = shift(f, sgn(x - kx), sgn(y - ky))
            if d is None or d in (p0, p1):
                return None
            moves.append((f, d))
    src, dst = {m[0] for m in moves}, [m[1] for m in moves]
    if len(set(dst)) < len(dst) or any(d in fires and d not in src for d in dst):
        return None
    return (frozenset(fires) - src) | set(dst), moves


def step(s, a):
    """État suivant, ou None si l'action est impossible, mortelle ou jugée trop risquée."""
    if a == END:
        pv = s.pv - (s.turn >= WAVES)            # la fin de tour ne coûte un PV qu'à partir du tour 6
        if pv <= 0:
            return None
        return State(s.player, s.fires | (s.glyphs - {s.player}), frozenset(), pv, PA, 0, s.turn + 1)
    if a >= 8:
        if s.pa < 1 or s.pv <= 5:
            return None
        t = shift(s.player, *DIAG[a - 8])
        if t is None:
            return None
        return State(s.player, attract(s.fires, t, s.player, True), s.glyphs, s.pv - 5, s.pa - 1, s.doubles, s.turn)
    dx, dy = ORTHO[a % 4]
    dbl = a >= 4
    if s.pa < 1 + dbl or (dbl and s.doubles >= 2):
        return None
    mid = shift(s.player, dx, dy)
    if mid is None or (dbl and mid in s.fires):
        return None
    t = shift(mid, dx, dy) if dbl else mid
    if t is None:
        return None
    eat = t in s.fires
    if not eat and any(near(f, t) for f in s.fires):      # atterrir à côté d'un feu sans le manger : mort
        return None
    fires, pv, moves = s.fires, s.pv - 1, []
    if eat:
        fires, pv = fires - {t}, pv + 1
        if fires:
            r = push_away(fires, t, s.player, t)
            if r is None:
                return None
            fires, moves = r
    if pv <= 0:
        return None
    claims = {}
    for f in fires:
        d = dest(f, t)
        if d is not None:
            claims[d] = claims.get(d, 0) + 1
    if eat and not dbl and any(n >= 2 and (d == t or near(d, t)) for d, n in claims.items()):
        return None
    if any(claims.get(o, 0) >= 2 and dest(d, t) == o for o, d in moves):
        return None
    for f in fires:
        if dest(f, t) == t:
            if claims.get(f, 0):                          # un feu pousse derrière celui qui vise le joueur
                return None
            px, py = pull(f, t)
            if dbl and px and py and mid in (shift(f, px, 0), shift(f, 0, py)):
                return None
    fires = attract(fires, t, t, False, {m[1] for m in moves})
    return State(t, fires, s.glyphs, pv, s.pa - 1 - dbl, s.doubles + dbl, s.turn)


def risky(s):
    """Cases où un bond serait permis par le jeu mais mortel ou jugé trop risqué."""
    out = set()
    for a in range(8):
        dbl = a >= 4
        if s.pa < 1 + dbl or (dbl and s.doubles >= 2):
            continue
        t = mid = shift(s.player, *ORTHO[a % 4])
        if mid is None or (dbl and mid in s.fires):
            continue
        if dbl:
            t = shift(mid, *ORTHO[a % 4])
        if t is not None and step(s, a) is None:
            out.add(t)
    return out


def target(s, a):
    """Case à cliquer pour l'action."""
    if a == END:
        return None
    dx, dy = DIAG[a - 8] if a >= 8 else ORTHO[a % 4]
    k = 2 if 4 <= a < 8 else 1
    x, y = xy(s.player)
    return (y + k * dy) * W + x + k * dx
