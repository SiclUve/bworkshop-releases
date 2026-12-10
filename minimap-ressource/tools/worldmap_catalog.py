"""
Lit (lecture seule) le catalogue Addressables des cartes du monde et produit
cache/worldmap/catalog.json : path_id de texture -> {world, scale, tile}.

Format (Addressables, catalogue binaire) :
- une chaîne est stockée à un offset, précédée de sa longueur (uint32) ;
- un chemin « dynamique » est une liste chaînée de morceaux : nœud = (offset chaîne,
  nœud suivant ou 0xFFFFFFFF), référencé avec le bit 0x40000000 ; les morceaux se lisent
  du dernier au premier : "43/1/6.jpg" -> "worldmaps" donne "worldmaps/43/1/6.jpg" ;
- chaque entrée contient la paire (chemin dynamique, offset du GUID).
Les GUID sont les clés du conteneur du bundle, ce qui donne le path_id de la texture.
"""
import json
import os
import re
import struct
import sys


import gamedata as g

UnityPy = g.unitypy()

CATALOG = os.path.join(g.CONTENT, "Picto", "Worldmaps", "catalog_1.0.bin")
BUNDLE = os.path.join(g.CONTENT, "Picto", "Worldmaps", "worldmap_assets_.bundle")

DYN = 0x40000000
END = 0xFFFFFFFF
GUID = re.compile(rb"^[0-9a-f]{32}$")
PATH = re.compile(r"^worldmaps/(\d+)/([\d.]+)/(\d+)\.jpg$")


def parse_catalog():
    raw = open(CATALOG, "rb").read()
    n = len(raw)
    u32 = lambda o: struct.unpack_from("<I", raw, o)[0]

    def string(off):
        if not 4 <= off < n:
            return None
        ln = u32(off - 4)
        if not 0 < ln < 512 or off + ln > n:
            return None
        try:
            return raw[off:off + ln].decode("ascii")
        except UnicodeDecodeError:
            return None

    def dynamic(node):
        parts, seen = [], set()
        while node != END:
            if node in seen or not 0 <= node < n - 8:
                return None
            seen.add(node)
            s = string(u32(node))
            if s is None:
                return None
            parts.append(s)
            node = u32(node + 4)
        return "/".join(reversed(parts))

    out = {}
    for o in range(0, n - 8):
        a = u32(o)
        if not a & DYN or a & ~(DYN | 0x3FFFFFFF):
            continue
        b = u32(o + 4)
        if not 4 <= b < n - 32 or u32(b - 4) != 32 or not GUID.match(raw[b:b + 32]):
            continue
        path = dynamic(a & 0x3FFFFFFF)
        m = PATH.match(path or "")
        if m:
            out[raw[b:b + 32].decode()] = {"world": int(m[1]), "scale": float(m[2]), "tile": int(m[3])}
    return out


def main() -> int:
    by_guid = parse_catalog()
    env = UnityPy.load(BUNDLE)
    result, missing = {}, 0
    for guid, obj in env.container.items():
        if obj.type.name != "Texture2D":
            continue
        info = by_guid.get(guid)
        if not info:
            missing += 1
            continue
        tex = obj.read()
        if str(info["tile"]) != tex.m_Name:
            missing += 1
            continue
        result[str(obj.path_id)] = info
    path = os.path.join(g.CACHE, "worldmap", "catalog.json")
    with open(path, "w") as f:
        json.dump(result, f)
    worlds = sorted({v["world"] for v in result.values()})
    print(f"{len(result)} tuiles identifiées, {missing} non identifiées, mondes : {worlds}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
