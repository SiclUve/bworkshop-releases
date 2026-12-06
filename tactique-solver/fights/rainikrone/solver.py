"""Recherche de la suite de bonds la plus courte.

Utilise le moteur C (rk_engine.dll, .dylib sur Mac) s'il est là, sinon la même recherche en Python (plus lente).
Chaque solution est rejouée avec rules.py avant d'être rendue : une solution affichée gagne toujours.
"""
import ctypes
import heapq
import sys
import os
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from . import rules as R


def _base_dir():
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent.parent)) / "engines"


_DLL = None


def _dll():
    global _DLL
    if _DLL is None:
        p = _base_dir() / ("rk_engine" + {"win32": ".dll", "darwin": ".dylib"}.get(sys.platform, ".so"))
        try:
            lib = ctypes.CDLL(str(p))
            lib.rk_solve.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int,
                                     ctypes.POINTER(ctypes.c_uint8), ctypes.POINTER(ctypes.c_int64),
                                     ctypes.c_uint64]
            lib.rk_solve.restype = ctypes.c_int
            lib.rk_solve_from.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                          ctypes.POINTER(ctypes.c_uint8), ctypes.POINTER(ctypes.c_int64),
                                          ctypes.c_uint64]
            lib.rk_solve_from.restype = ctypes.c_int
            _DLL = lib
        except OSError:
            _DLL = False
    return _DLL or None


@dataclass
class Result:
    moves: list = field(default_factory=list)   # directions 0..3
    ok: bool = False
    nodes: int = 0
    seconds: float = 0.0
    width: int = 0
    engine: str = ""


def _solve_c(state, width, max_depth, seed=0):
    lib = _dll()
    buf = (ctypes.c_uint8 * 256)()
    stats = (ctypes.c_int64 * 2)()
    n = lib.rk_solve_from(bytes(state.grid), bytes(state.traj), len(state.traj), width, max_depth, buf, stats, seed)
    if n == -2:
        raise MemoryError("faisceau trop large pour la mémoire")
    return (list(buf[:n]) if n >= 0 else None), stats[0]


def _score(s):
    # même critère que le moteur C : coins restants, puis tournée la plus courte par les coins restants
    return s.pinks * 1000 + _tour(s)


_DIST = None


def _dist():
    global _DIST
    if _DIST is None:
        _DIST = {}
        for s in range(R.N):
            if s in R.WALL:
                continue
            d = {s: 0}
            q = [s]
            for u in q:
                for v in R.NEIGH[u]:
                    if v not in d:
                        d[v] = d[u] + 1
                        q.append(v)
            _DIST[s] = d
    return _DIST


def _tour(s):
    from itertools import permutations
    left = [c for c in R.CORNERS if s.grid[c] == R.PINK]
    D = _dist()
    best = 0 if not left else min(
        sum(D[a][b] for a, b in zip((s.pos,) + p, p)) for p in permutations(left))
    return best


def _solve_py(state, width, max_depth):
    beam = [(state, [])]
    nodes = 0
    for _ in range(max_depth):
        kids = {}
        for s, path in beam:
            for d in range(4):
                n = R.jump(s, d)
                if n is None:
                    continue
                nodes += 1
                if n.pinks == 0:
                    return path + [d], nodes
                kids.setdefault((n.grid, n.traj), (n, path + [d]))
        if not kids:
            break
        beam = heapq.nsmallest(width, kids.values(), key=lambda t: (_score(t[0]), hash(t[0].grid) & 63))
    return None, nodes


def _as_state(start):
    return start if isinstance(start, R.State) else R.start_state(start)


def check(start, moves):
    s = _as_state(start)
    for d in moves:
        s = R.jump(s, d)
        if s is None:
            return False
    return s.pinks == 0


def solve(start, budget_s=8.0, widths=(2000, 20000, 100000), max_depth=200, progress=None, threads=None):
    """Faisceaux de plus en plus larges, plusieurs graines en parallèle ; garde la plus courte solution."""
    """start : grille de départ (bytes) ou État en cours de combat."""
    t0 = time.perf_counter()
    state = _as_state(start)
    if state.pinks == 0:
        return Result(ok=True, engine="-")
    use_c = _dll() is not None
    best = Result(engine="C" if use_c else "Python")
    if not use_c:
        widths = (300,)
        threads = 1
    if threads is None:
        threads = max(1, min(8, (os.cpu_count() or 2) - 1))
    for w in widths:
        if use_c:
            # mémoire ~ 4 x largeur x 250 o par recherche : on limite les recherches simultanées des gros faisceaux
            n = max(1, min(threads, int(2.5e8 // (w * 1000))))
            with ThreadPoolExecutor(n) as ex:
                found = list(ex.map(lambda sd: _solve_c(state, w, max_depth, sd), range(1, n + 1)))
        else:
            found = [_solve_py(state, w, max_depth)]
        for moves, nodes in found:
            best.nodes += nodes
            if moves is not None and check(state, moves) and (not best.ok or len(moves) < len(best.moves)):
                best.moves, best.ok, best.width = moves, True, w
        if progress:
            progress(w, best)
        # le palier suivant prend ~10x plus longtemps : on s'arrête s'il ne tient pas dans le temps restant
        if best.ok and (time.perf_counter() - t0) * 11 > budget_s:
            break
    best.seconds = time.perf_counter() - t0
    return best


def states_along(start, moves):
    """[(état avant le bond, journal des effets du bond)] puis l'état final ; sert à l'affichage pas à pas."""
    s = _as_state(start)
    out = []
    for d in moves:
        n, log = R.jump(s, d, with_log=True)
        out.append((s, d, log))
        s = n
    return out, s
