"""Mémoire du combat et choix du tour. Rien d'aléatoire : mêmes observations, mêmes conseils."""
from dataclasses import dataclass, field

from . import rules as R

MALTER, EMPTY = "malter", R.EMPTY           # Malter de type inconnu ; case vide ; sinon un des R.TYPES


@dataclass
class State:
    turn: int = 1
    pv: int = R.PV
    me: tuple = R.START
    pm: int = R.PM
    demon: tuple = R.PERCH
    cd: int = 2                             # tours avant de pouvoir lancer Bouclier (relance initiale de 2 : dès le tour 3)
    shield: bool = False
    obs: dict = field(default_factory=dict)       # ce que le joueur a vu : case -> MALTER / EMPTY / type
    know: dict = field(default_factory=dict)      # obs + déductions
    dead: frozenset = frozenset()
    shown: frozenset = frozenset()          # révélés, pas encore appairés
    now: tuple = ()                         # Malters révélés ce tour-ci
    intuition: bool = False                 # déjà lancée ce tour
    prescience: bool = False
    casts: int = 0                          # Perceptions ce tour
    noted: frozenset = frozenset()          # îlots dont le survol est fini
    hover: bool = True                      # repérage au survol (sinon Prescience)
    by_isle: bool = True                    # 2 Malters de chaque type par îlot

    def copy(self, **kw):
        s = State(**{**self.__dict__, "obs": dict(self.obs), "know": dict(self.know)})
        for k, v in kw.items():
            setattr(s, k, v)
        return s

    # -- ce qu'on sait
    def learn(self, cell, what):
        """Note une observation (None : oublie la case)."""
        if what is None:
            self.obs.pop(cell, None)
        else:
            self.obs[cell] = what
        self.rebuild()

    def rebuild(self):
        """Refait les déductions. Trop de Malters d'un type sur un îlot : l'hypothèse « par îlot » tombe."""
        n = {}
        for c, v in self.obs.items():
            if v in R.TYPES:
                n[R.ZONE[c], v] = n.get((R.ZONE[c], v), 0) + 1
        if max(n.values(), default=0) > 2:
            self.by_isle = False
        self.know = dict(self.obs)
        for z in R.ISLES:
            unk, miss = self.unknown(z), self.missing(z)
            if unk and (miss <= 0 or len(unk) == miss):
                for c in unk:
                    self.know[c] = EMPTY if miss <= 0 else MALTER
        for z in R.ISLES:
            left = self.left(z)
            kinds = [t for t in R.TYPES if left[t]]
            if len(kinds) == 1:
                for c in self.found(z):
                    if self.know[c] == MALTER:
                        self.know[c] = kinds[0]

    def found(self, z):
        return [c for c in R.ISLES[z] if self.know.get(c, EMPTY) != EMPTY]

    def unknown(self, z):
        return [c for c in R.ISLES[z] if c not in self.know]

    def missing(self, z):
        return R.PER_ISLE - len(self.found(z))

    def left(self, z):
        """{type: combien de Malters restent à identifier}, sur l'îlot ou sur toute la carte"""
        zone = {z} if self.by_isle else set("nose")
        n = {t: 2 if self.by_isle else 8 for t in R.TYPES}
        for c, v in self.know.items():
            if v in n and R.ZONE[c] in zone:
                n[v] -= 1
        return {t: max(0, v) for t, v in n.items()}

    def p_malter(self, z):
        unk = len(self.unknown(z))
        return max(0, self.missing(z)) / unk if unk else 0.0

    def p_types(self, cell):
        v = self.know.get(cell)
        if v in R.TYPES:
            return {t: float(t == v) for t in R.TYPES}
        n = self.left(R.ZONE[cell])
        tot = sum(n.values()) or 1
        return {t: k / tot for t, k in n.items()}

    def alive(self, what=None):
        return [c for c, v in self.know.items() if v != EMPTY and c not in self.dead and (what is None or v == what)]

    def dying(self):
        """Les deux Malters qui mourront en fin de tour."""
        return set(self.now) if len(self.now) == 2 and len({self.know[c] for c in self.now}) == 1 else set()

    def won(self):
        return len(self.dead) == 32


# -- actions (elles renvoient un nouvel état)
def perceive(s, cell, what):
    s = s.copy(casts=s.casts + 1)
    if what == EMPTY:
        s.pv -= not s.shield
    else:
        s.now += (cell,)
        s.shown |= {cell}
    s.learn(cell, what)
    return s


def end_turn(s):
    """Fin de tour : la paire meurt, les visibles frappent, on passe au tour suivant."""
    s = s.copy()
    if s.dying():
        s.dead |= s.dying()
        s.shown -= set(s.now)
        s.pv = min(R.PV, s.pv + 2)
        s.now = ()
    if not s.shield and not s.won():
        s.pv -= round(damage(s, s.me))
    s.turn += 1
    if R.demon_zone(s.turn) != R.demon_zone(s.turn - 1):
        s.demon = R.PERCH if R.demon_zone(s.turn) == "d" else None
    s.pm, s.now, s.casts, s.intuition, s.prescience, s.shield = R.PM, (), 0, False, False, False
    s.cd = max(0, s.cd - 1)
    return s


def cast_shield(s):
    return s.copy(shield=True, cd=R.SHIELD_CD, pv=s.pv - 3)


def cast_prescience(s, cell, pm):
    return s.copy(me=cell, pm=pm, prescience=True, pv=s.pv - 2 * (not s.shield))


def move(s, cell):
    return s.copy(me=cell, pm=s.pm - R.reach(s.me, s.pm).get(cell, s.pm))


# -- danger
def damage(s, p):
    """Dégâts subis en finissant le tour en p (un révélé n'est pas compté comme cachant les autres : prudent)."""
    d = sum(c in R.SEEN[p] for c in s.shown - s.dying())
    if s.demon is not None:
        return d + 10 * (s.demon in R.SEEN[p])
    isle = R.ISLES.get(R.demon_zone(s.turn), ())
    return d + (10 * sum(c in R.SEEN[p] for c in isle) / len(isle) if isle else 0)


def shelter(s):
    """Case où finir le tour : (case, dégâts prévus)."""
    nxt = R.demon_zone(s.turn + 1)
    ahead = [R.PERCH] if nxt == "d" else R.ISLES[nxt]
    dist = R.reach(s.me, s.pm)

    def cost(p):
        later = sum(c in R.SEEN[p] for c in ahead) / len(ahead)
        return damage(s, p) + 0.4 * later + 0.01 * dist[p], p
    p = min(dist, key=cost)
    return p, damage(s, p)


def want_shield(s):
    """Bouclier en début de tour : aucun abri sûr à portée."""
    return not (s.shield or s.cd or s.now or s.casts) and s.pv > 3 and shelter(s)[1] >= 4


# -- choix
def hover_isle(s):
    """Prochain îlot à repérer au survol."""
    if not s.hover:
        return None
    todo = [z for z in R.ISLES if z not in s.noted and s.unknown(z)]
    return max(todo, key=lambda z: (len(s.found(z)), -"nose".index(z))) if todo else None


def pairs(s):
    """Paires connues, les meilleures d'abord : même îlot, puis Malters déjà visibles (ils frappent)."""
    out = []
    for t in R.TYPES:
        cs = sorted(s.alive(t))
        for i, a in enumerate(cs):
            for b in cs[i + 1:]:
                out.append((R.ZONE[a] != R.ZONE[b], -len({a, b} & s.shown), a, b))
    return [(a, b) for *_, a, b in sorted(out)]


def best_intuition(s):
    """(centre de la croix, cases à lire, intérêt)"""
    best = None
    for c in R.CELLS:
        ask, v = [], 0.0
        for q in R.cross(c):
            k = s.know.get(q)
            if k == MALTER:
                ask.append(q)
                v += 1 + 0.15 * any(R.ZONE[x] == R.ZONE[q] and s.know[x] in R.TYPES for x in s.alive())
            elif k is None:
                ask.append(q)
                v += 0.9 * s.p_malter(R.ZONE[q]) + 0.1 + 0.05 * (q in R.HIDDEN)
        if ask and (best is None or v > best[2] + 1e-9):
            best = (c, ask, v)
    return best


def _second(s, t, first):
    """Meilleure case pour accompagner un Malter de type t : (chance, case)."""
    best = (0.0, None)
    for c in sorted(s.alive()) + [x for z in R.ISLES for x in s.unknown(z)]:
        if c == first or c in s.now:
            continue
        p = s.p_types(c)[t] * (1 if c in s.know else s.p_malter(R.ZONE[c]))
        if p and c in s.shown:
            p += 1e-4
        if p > best[0] + 1e-9:
            best = (p, c)
    return best


def next_perception(s):
    """Case à révéler maintenant : (case, chance, raison), ou None"""
    if len(s.now) >= 2 or s.casts >= R.MAX_PERCEPTION:
        return None
    known = pairs(s)
    if len(s.now) == 1:
        a = s.now[0]
        for x, y in known:
            if a in (x, y):
                return (y if x == a else x), 1.0, "Son double est connu."
        p, c = _second(s, s.know[a], a)
        if c is None or (c not in s.know and s.pv <= 6 and not s.shield):
            return None
        return c, p, f"Une chance sur {max(1, round(1 / p))} d'être son double."
    if known:
        return known[0][0], 1.0, "Paire connue."
    singles = {s.know[c] for c in s.alive() if s.know[c] in R.TYPES}
    best = None
    for c in sorted(s.alive(MALTER)):
        v = sum(p * (1.0 if t in singles else 0.2) for t, p in s.p_types(c).items())
        v -= 0.02 * sum(c in R.SEEN[p] for p in R.CENTER) / len(R.CENTER)
        if best is None or v > best[1] + 1e-9:
            best = (c, v)
    if best:
        return best[0], best[1], "Type inconnu : le révéler renseigne aussi le second choix."
    blind = [(s.p_malter(z), c) for z in R.ISLES for c in s.unknown(z)]
    if blind and (s.pv > 8 or s.shield):
        p, c = max(blind, key=lambda x: (x[0], x[1] in R.HIDDEN, x[1]))
        return c, p, f"Au hasard : {p:.0%} de chance d'y trouver un Malter."
    return None


def best_prescience(s):
    """Sans survol : (case, PM restants, Malters espérés), ou None."""
    if s.prescience or s.hover or (s.pv <= 12 and not s.shield):
        return None
    best = None
    for p, d in R.reach(s.me, s.pm).items():
        gain = sum(s.p_malter(R.ZONE[c]) for c in R.SEEN[p] if R.ZONE[c] in "nose" and c not in s.know)
        if gain < 1:
            continue
        safe = 0 if s.shield else shelter(s.copy(me=p, pm=s.pm - d))[1]
        v = gain - safe * 0.5 - 0.02 * d
        if best is None or v > best[3]:
            best = (p, s.pm - d, gain, v)
    return best[:3] if best else None


def glyph_cells(s, cell):
    """Cases où un glyphe peut apparaître en lançant Prescience depuis `cell` : encore inconnues."""
    return [c for c in R.CELLS if c in R.SEEN[cell] and c not in s.know]


def glyphs(s, cell, marked):
    """Prescience lancée en `cell` : `marked` a un glyphe, le reste de ce qu'on voit est vide."""
    s = s.copy()
    for c in glyph_cells(s, cell):
        if c in marked:
            s.obs[c] = MALTER
        elif c not in R.DOUBT:
            s.obs[c] = EMPTY
    s.rebuild()
    return s
