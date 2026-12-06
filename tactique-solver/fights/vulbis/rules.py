"""Le temps des secrets (Dofus Vulbis) : code de 4 sorts élémentaires, tiré au hasard, un même sort pouvant revenir.

Le jeu répond par des ronds blancs (bien placés) et noirs (mal placés). Ses données donnent ces ronds par des centaines de
conditions d'états écrites une par une, avec des oublis : les blancs sont toujours justes, mais il manque ou se rajoute
parfois un rond noir par rapport au Mastermind classique. On garde donc 3 lectures possibles des noirs :
  0  conditions évaluées au lancement du sort (la plus plausible : 8 % de réponses différentes du Mastermind classique)
  1  conditions évaluées effet après effet (26 %)
  2  Mastermind classique
"""
import base64
import zlib
from collections import Counter
from itertools import product

import numpy as np

from . import table

NAMES = ("Aérien", "Incandescent", "Aquatique", "Tellurique")
ELEM = ("air", "feu", "eau", "terre")
CODES = list(product(range(4), repeat=4))
INDEX = {c: i for i, c in enumerate(CODES)}
WEIGHT = np.array([0.74, 0.25, 0.01])       # une vidéo Dofus 3 (mars 2025) contredit la lecture 2
COST = 8                    # PA d'un essai : 4 sorts à 2 PA


def classic(code, g):
    w = sum(a == b for a, b in zip(code, g))
    return w, sum((Counter(code) & Counter(g)).values()) - w


def _tables():
    n = len(CODES)
    std = np.array([classic(c, g) for g in CODES for c in CODES], np.uint8).reshape(n, n, 2)
    white, blacks = std[:, :, 0], []
    for t in (table.GAME, table.ALT):
        blacks.append(np.frombuffer(zlib.decompress(base64.b85decode(t)), np.uint8).reshape(n, n))
    blacks.append(std[:, :, 1])
    return white, np.array([white * 5 + b for b in blacks], np.uint8)


WHITE, REPLY = _tables()    # [essai, code] et [lecture, essai, code] -> 5 * blancs + noirs


def reply(model, g, code):
    return divmod(int(REPLY[model, INDEX[g], INDEX[code]]), 5)
