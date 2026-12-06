"""Une âme en colère (Furye, Dofus Turquoise) : accès au moteur C (engine.c), qui contient les règles."""
import ctypes
import sys
import threading
from pathlib import Path

ROWS, COLS = 10, 5
CYANOG, GOEMUS, KELPE, NORIE, VERAK, GLOBE, VENTRUE, DEVORANTE, PIQUANTE, OSSEUSE, FURYE = range(11)
RAPPEL, SOURCE, AFFAIBLIR, COMPRESSION, LARME = range(5, 10)
NAMES = ("Cyanog", "Goémus", "Kelpe", "Norie", "Verak", "Globe", "Ventrue", "Dévorante", "Piquante", "Osseuse", "Furye")
SPELLS = ("Cyanog", "Goémus", "Kelpe", "Norie", "Verak", "Rappel de l'Esprit", "Source de Puissance", "Affaiblir", "Compression Temporelle",
          "Larme du Destin")
COST = (3, 4, 3, 3, 4, 1, 2, 3, 4, 1)
HP = (50, 50, 30, 1, 100, 100, 20, 40, 80, 200, 500)
GLOBES = (GOEMUS, NORIE, KELPE, CYANOG, VERAK)
WAVES = ((6,), (6,), (6, 7), (6, 7), (6, 6, 7), (8, 6), (6, 7), (7, 8), (7, 7), (7, 7, 8), (9, 7), (7, 8), (8, 9), (8, 8), (8, 8, 9), (10,))
MAXU = 60


class Unit(ctypes.Structure):
    _fields_ = [(n, ctypes.c_int8) for n in ("type", "imp", "cell", "sub")] + [("hp", ctypes.c_int16)] + [
        (n, ctypes.c_int8) for n in ("ttl", "weak", "slow", "born")]

    @property
    def rc(self):
        return divmod(self.cell, COLS)

    @property
    def foe(self):
        return self.type >= VENTRUE


class State(ctypes.Structure):
    _fields_ = [(n, ctypes.c_int16) for n in ("turn", "pa", "n", "over")] + [
        ("ready", ctypes.c_int8 * 10), ("pad", ctypes.c_int8 * 2), ("u", Unit * MAXU)]

    def copy(self):
        return State.from_buffer_copy(self)

    def units(self):
        return [u for u in self.u[:self.n] if u.hp > 0]

    def at(self, cell):
        return next((u for u in self.units() if u.cell == cell), None)

    def wave(self):
        return WAVES[(self.turn - 1) // 2] if self.turn % 2 and self.turn <= 31 else ()


ref = ctypes.byref
_lib = None
_lock = threading.Lock()


def lib():
    global _lib
    with _lock:
        if _lib is None:
            base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2])) / "engines"
            lb = ctypes.CDLL(str(base / ("fu_engine" + {"win32": ".dll", "darwin": ".dylib"}.get(sys.platform, ".so"))))
            lb.fu_value.restype = ctypes.c_float
            assert lb.fu_size() == ctypes.sizeof(State)
            for f in ("fu_finish",):
                getattr(lb, f).argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_uint64]
            lb.fu_spawn.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
            lb.fu_play.argtypes = [ctypes.c_void_p] + [ctypes.c_int] * 4 + [ctypes.c_uint64]
            lb.fu_plan.argtypes = [ctypes.c_void_p] + [ctypes.c_int] * 3 + [ctypes.c_uint64, ctypes.c_void_p, ctypes.c_void_p]
            lb.fu_outcome.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_uint64, ctypes.c_void_p,
                                      ctypes.c_void_p]
            _lib = lb
    return _lib


def start():
    s = State()
    lib().fu_start(ref(s))
    return s


def plan(s, beam=16, samples=16, rounds=3, seed=1):
    """Sorts à lancer ce tour-ci : [(sort, case)]."""
    out, v = (ctypes.c_int8 * 16)(), ctypes.c_float()
    n = lib().fu_plan(ref(s), beam, samples, rounds, seed, out, ref(v))
    return [(out[2 * i], out[2 * i + 1]) for i in range(n)]


def cast(s, spell, cell):
    """État après le sort, ou None s'il n'est pas permis."""
    s = s.copy()
    return s if lib().fu_cast(ref(s), spell, cell) else None


def outcome(s, mode, want, n=3000, seed=1):
    """(état le plus probable au prochain tour, % de monstre par case, cases en écart). want : {case: code}."""
    w = (ctypes.c_int8 * 50)(*([-1] * 50))
    for c, v in want.items():
        w[c] = v
    best, prob = State(), (ctypes.c_uint8 * 50)()
    bad = lib().fu_outcome(ref(s), mode, w, n, seed, ref(best), prob)
    return best, list(prob), bad


def odds(s, games=24):
    """Part de combats simulés gagnés à partir de s, avec un joueur rapide (donc moins bon que plan())."""
    from concurrent.futures import ThreadPoolExecutor
    def one(k):
        t = s.copy()
        return lib().fu_play(ref(t), 3, 3, 3, 4, 500 + k) == 1
    with ThreadPoolExecutor(6) as ex:
        return sum(ex.map(one, range(games))) / games


def remove(s, cell):
    for u in s.units():
        if u.cell == cell:
            u.hp = 0


def put(s, cell, kind, hp=None):
    """Pose une unité sur une case (retire celle qui y est)."""
    remove(s, cell)
    i = next((i for i in range(MAXU) if i >= s.n or s.u[i].hp <= 0), None)
    if i is None:
        return
    u = Unit()
    u.type, u.cell, u.hp, u.born = kind, cell, hp or HP[kind], s.turn
    if kind == GLOBE:
        u.sub = GLOBES[cell % COLS]
    s.u[i] = u
    s.n = max(s.n, i + 1)
