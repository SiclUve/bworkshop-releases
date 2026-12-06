"""Le serment de l'ambre (Ocre d'ambre) : carte « Prison d'ambre », ligne de vue et règles du Memory.

Lettres : n / o / s / e = îlots, c = îlot central (le seul où l'on marche), d = perchoir du Malter démoniaque,
# = bloc qui coupe la vue, . = vide.
"""
GRID = (
    "..nnnn..ddd.........",
    ".nnn#nn.............",
    "nnnnnnn.....ee#e....",
    "nn#nn.nn...eeeeee...",
    "n.nnnn#n..e#e.e#ee..",
    "nnnnnnnn..eeeeeeeee.",
    "nnn#nnn......eeee.ee",
    "##.nnn..ccc#.ee#eeee",
    "##.....c#ccc..eeeee.",
    "ooooo..ccc#c...eeee.",
    "oooooo.#ccc.........",
    "oooo#o.ccccc.ssss...",
    "o#oooo.......s#s.s..",
    ".oo..ooo....ssss#ss.",
    ".ooooo#o..s#sssssss.",
    "..o#oooo..ssssssss..",
    "...ooooo..sss.s#ss..",
    "....ooo....ssssss...",
    "............sss.....",
)
H, W = len(GRID), len(GRID[0])
ZONE = {(r, c): z for r, l in enumerate(GRID) for c, z in enumerate(l) if z in "nosecd"}
WALLS = frozenset((r, c) for r, l in enumerate(GRID) for c, z in enumerate(l) if z == "#")
CENTER = frozenset(k for k, z in ZONE.items() if z == "c")
ISLES = {z: tuple(sorted(k for k, v in ZONE.items() if v == z)) for z in "nose"}
NAME = {"n": "nord", "o": "ouest", "s": "sud", "e": "est", "d": "perchoir", "c": "centre"}
PERCH = (0, 9)                     # case du Malter démoniaque aux tours 1 et 2
TYPES = ("bois", "epik", "trio", "zerb")
FR = {"bois": "Malbois", "epik": "Malépik", "trio": "Maltrio", "zerb": "Malzerb"}
PV, PM, LAST_TURN, PER_ISLE, SHIELD_CD = 50, 20, 30, 8, 4      # 20 PA et 20 PM vus sur deux vidéos Dofus 3
MAX_PERCEPTION = 5                 # lancers de Perception par tour cités par le guide
EMPTY = "vide"


def demon_zone(turn):
    """Où se tient le Malter démoniaque : il change de place aux tours impairs, dans le sens anti-horaire."""
    return "dnose"[(turn - 1) // 2 % 5]


def sight(a, b, blocked=frozenset()):
    """Ligne de vue : la droite entre les deux centres ne doit traverser aucun bloc (a et b exclues). Par un coin
    exact, il faut que les deux cases voisines soient bouchées."""
    (r, c), (r1, c1) = a, b
    nr, nc = abs(r1 - r), abs(c1 - c)
    sr, sc = (r1 > r) - (r1 < r), (c1 > c) - (c1 < c)
    ir = ic = 0

    def shut(q):
        return q != b and (q in WALLS or q in blocked)

    while (r, c) != b:
        d = (1 + 2 * ic) * nr - (1 + 2 * ir) * nc       # prochaine frontière traversée
        if d == 0:
            if shut((r + sr, c)) and shut((r, c + sc)):
                return False
            r, c, ir, ic = r + sr, c + sc, ir + 1, ic + 1
        elif d < 0:
            c, ic = c + sc, ic + 1
        else:
            r, ir = r + sr, ir + 1
        if (r, c) != b and shut((r, c)):
            return False
    return True


CELLS = tuple(sorted(c for z in ISLES.values() for c in z))
SEEN = {p: frozenset(c for c in CELLS + tuple(k for k, z in ZONE.items() if z == "d") if sight(p, c)) for p in CENTER}
HIDDEN = frozenset(c for c in CELLS if not any(c in SEEN[p] for p in CENTER))     # jamais visibles


def around(c):
    r, k = c
    return ((r, k), (r - 1, k), (r, k + 1), (r + 1, k), (r, k - 1))


def cross(c):
    """Croix de taille 1 : cases d'îlot touchées."""
    return tuple(q for q in around(c) if ZONE.get(q, "c") in "nose")


def reach(p, pm=PM):
    """{case: pas} sur l'îlot central."""
    out, todo = {p: 0}, [p]
    for q in todo:
        if out[q] < pm:
            for n in around(q)[1:]:
                if n in CENTER and n not in out:
                    out[n] = out[q] + 1
                    todo.append(n)
    return out


DOUBT = frozenset({(1, 1), (6, 16), (15, 2), (16, 3)})     # vues ici d'une ou deux cases ; jamais selon la carte d'un guide
START = (9, 9)
