"""
Textes du jeu (lecture seule) : Content/I18n/<langue>.bin

Format observé : 1 octet de version, 2 octets de langue ("fr"), uint32 nombre d'entrées,
puis N paires (uint32 id, uint32 offset) ; à l'offset, une chaîne UTF-8 préfixée par
sa longueur au format .NET (entier 7 bits).
"""
import os
import struct

import gamedata as g


class Texts:
    def __init__(self, lang="fr"):
        self.raw = open(os.path.join(g.CONTENT, "I18n", f"{lang}.bin"), "rb").read()
        count = struct.unpack_from("<I", self.raw, 3)[0]
        self.index = {}
        for i in range(count):
            tid, off = struct.unpack_from("<II", self.raw, 7 + i * 8)
            self.index[tid] = off

    def get(self, tid, default=None):
        off = self.index.get(tid)
        if off is None:
            return default
        n, shift = 0, 0
        while True:                      # longueur .NET (7 bits par octet)
            b = self.raw[off]
            off += 1
            n |= (b & 0x7F) << shift
            if not b & 0x80:
                break
            shift += 7
        return self.raw[off:off + n].decode("utf-8", "replace")
