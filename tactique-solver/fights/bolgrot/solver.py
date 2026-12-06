"""Recherche Bolgrot : moteur C, plusieurs réglages en parallèle ; toute solution est rejouée avec rules.py."""
import ctypes
import os
import random
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

from . import rules as B


class CState(ctypes.Structure):
    _fields_ = [(n, ctypes.c_int16) for n in ("player", "nf", "ng", "pv", "pa", "dbl", "turn")] + [
        ("f", ctypes.c_int16 * 48), ("g", ctypes.c_int16 * 12)]


_lib = None


_lock = threading.Lock()


def lib():
    global _lib
    with _lock:             # l'initialisation remplit des tables partagées : jamais deux fils à la fois
        if _lib is None:
            base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2])) / "engines"
            lb = ctypes.CDLL(str(base / ("bg_engine" + {"win32": ".dll", "darwin": ".dylib"}.get(sys.platform, ".so"))))
            lb.bg_init(bytes(i in B.OPEN for i in range(B.W * B.H)))
            P = ctypes.POINTER(ctypes.c_int)
            lb.bg_solve.argtypes = [ctypes.POINTER(CState), ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_float),
                                    ctypes.c_uint64, ctypes.c_char_p, P, P]
            lb.bg_turn.argtypes = [ctypes.POINTER(CState), ctypes.c_int, ctypes.POINTER(ctypes.c_float), ctypes.c_char_p,
                                   ctypes.POINTER(ctypes.c_float)]
            lb.bg_step.argtypes = [ctypes.POINTER(CState), ctypes.c_int, ctypes.POINTER(CState)]
            _lib = lb
    return _lib


def to_c(s):
    if len(s.fires) + len(s.glyphs) > 48 or len(s.glyphs) > 12:
        raise ValueError("trop de feux ou de glyphes (48 au total, 12 glyphes au plus)")
    c = CState(s.player, len(s.fires), len(s.glyphs), s.pv, s.pa, s.doubles, s.turn)
    for k, v in enumerate(sorted(s.fires)):
        c.f[k] = v
    for k, v in enumerate(sorted(s.glyphs)):
        c.g[k] = v
    return c


def from_c(c):
    return B.State(c.player, frozenset(c.f[:c.nf]), frozenset(c.g[:c.ng]), c.pv, c.pa, c.dbl, c.turn)


# poids : PV, PA, doubles, distance moyenne, feux mangeables, sauts sûrs, feu le plus proche, paires de feux collés
WEIGHTS = ((10, 1, 1, 2, 3, 3, 1, 0), (10, 1, 1, 2, 10, 3, 1, 0), (10, 1, 1, 2, 20, 3, 1, 0), (10, 1, 1, 1, 20, 8, 1, 1),
           (10, 1, 1, 2, 10, 3, 1, -3), (10, 1, 1, 5, 10, 3, 0, 0), (10, 1, 1, 2, 40, 3, 1, 0), (10, 1, 1, 1, 10, 10, 1, -1))


def run(s, width, w, seed=0, depth=12, stop=None):
    """(actions ou None, feux restants du meilleur essai)."""
    out, left = ctypes.create_string_buffer(256), ctypes.c_int()
    stop = stop if stop is not None else ctypes.c_int(0)
    n = lib().bg_solve(to_c(s), width, depth, (ctypes.c_float * 10)(*w), seed, out, left, stop)
    if n > 0:
        stop.value = 1
    return (list(out.raw[:n]) if n > 0 else None), left.value


def replay(s, acts):
    states = [s]
    for a in acts:
        s = B.step(s, a)
        if s is None:
            return None
        states.append(s)
    return states if B.won(s) else None


def solve(s, widths=(400, 2000, 6000), progress=None, threads=None):
    """(actions, états, secondes) ; actions None si rien trouvé. S'arrête à la première solution."""
    t0 = time.time()
    if B.won(s):
        return [], [s], 0.0
    lib()
    threads = threads or min(8, os.cpu_count() or 2)
    for k, w in enumerate(widths):
        stop = ctypes.c_int(0)
        with ThreadPoolExecutor(threads) as ex:
            res = list(ex.map(lambda cfg: run(s, w, cfg, k and 77 * k, 12, stop), WEIGHTS))
        for acts, _ in res:
            st = replay(s, acts) if acts else None
            if st:
                return acts, st, time.time() - t0
        if progress:
            progress(f"Faisceau {w} : il reste {min(r[1] for r in res)} feu(x) au mieux…")
    return None, None, time.time() - t0


TURN_W = (8, 9, 8, 4, 1, 6, 20)
# autres façons de jouer le tour : plus de feux mangés, meilleure place...
VARIANTS = (TURN_W, (30, 9, 8, 4, 1, 6, 20), (15, 9, 4, 2, 4, 10, 20), (8, 4, 4, 0, 4, 6, 20), (60, 2, 4, 2, 0.5, 6, 20))


def turn(s, width=1000, w=TURN_W):
    """Meilleures actions d'un seul tour (sans la fin de tour), ou None."""
    out, val = ctypes.create_string_buffer(64), ctypes.c_float()
    n = lib().bg_turn(to_c(s), width, (ctypes.c_float * 7)(*w), out, val)
    return list(out.raw[:n]) if n >= 0 else None


def play_turn(s, acts):
    """État après ces actions et la fin de tour, ou None."""
    for a in acts + [B.END]:
        s = B.step(s, a)
        if s is None:
            return None
        if B.won(s) and s.turn >= B.WAVES:
            return s
    return s


def rollout(s, seed):
    """Fin de combat imaginée avec des vagues au hasard : PV restants, ou une note négative si perdu."""
    rng = random.Random(seed)
    opened = sorted(B.OPEN)
    for _ in range(9):
        if s.turn <= B.WAVES and not s.glyphs:
            free = [i for i in opened if i not in s.fires and i != s.player]
            s = replace(s, glyphs=frozenset(rng.sample(free, B.WAVE)))
        elif B.won(s):
            return s.pv
        acts = turn(s, 80)
        n = play_turn(s, acts) if acts is not None else None
        if n is None:
            break
        s = n
    return s.pv if B.won(s) else -40 - 3 * (len(s.fires) + len(s.glyphs))


def plan(s, widths=(60, 400, 1500), progress=None, rolls=32):
    """(actions, états, secondes). Avant la dernière vague : un tour. Ensuite : tout le reste si possible."""
    t0 = time.time()
    lib()
    if s.turn >= B.WAVES:
        acts, st, _ = solve(s, widths, progress)
        if acts is not None:
            return acts, st, time.time() - t0
    cands, seen = [], set()
    for w in VARIANTS:
        acts = turn(s, w=w)
        n = play_turn(s, acts) if acts is not None else None
        if n is not None and n not in seen:
            seen.add(n)
            cands.append((acts, n))
    if not cands:
        return None, None, time.time() - t0
    if len(cands) > 1 and rolls:
        jobs = [(n, 1000 * s.turn + k) for _, n in cands for k in range(rolls)]
        with ThreadPoolExecutor(min(8, os.cpu_count() or 2)) as ex:
            sc = list(ex.map(lambda j: rollout(*j), jobs))
        tot = [sum(sc[i * rolls:(i + 1) * rolls]) for i in range(len(cands))]
        acts = cands[tot.index(max(tot))][0]
    else:
        acts = cands[0][0]
    acts = acts + [B.END]
    st = [s]
    for a in acts:
        st.append(B.step(st[-1], a))
        if B.won(st[-1]) and s.turn >= B.WAVES:
            break
    return acts[:len(st) - 1], st, time.time() - t0
