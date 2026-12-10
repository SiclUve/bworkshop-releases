"""
Construit le fichier des ressources récoltables : cache/resources.json

- Quelles ressources sur quelles maps (et en quelle quantité) : liste fournie avec
  l'application, `overlay/data/harvest-maps.json` (variable MR_HARVEST_DATA pour en donner
  une autre). Le client du jeu connaît la case des éléments récoltables mais pas leur type.
- Tout le reste vient de l'installation locale du jeu (lecture seule) : noms des ressources
  en français et en anglais, icônes, métiers, niveaux, noms des mondes.

Aucun accès réseau.
"""
import json
import os
import sys
import time

import gamedata as g
import i18n

HERE = os.path.dirname(os.path.abspath(__file__))
LANGS = ("fr", "en")


def harvest_data_path():
    cands = [os.environ.get("MR_HARVEST_DATA"),
             os.path.join(HERE, "..", "overlay", "data", "harvest-maps.json"),   # développement
             os.path.join(HERE, "data", "harvest-maps.json")]                    # application installée
    for p in cands:
        if p and os.path.exists(p):
            return p
    raise FileNotFoundError("harvest-maps.json introuvable")


def main() -> int:
    with open(harvest_data_path(), encoding="utf-8") as f:
        snap = json.load(f)
    texts = {lang: i18n.Texts(lang) for lang in LANGS}
    name = lambda tid, lang: texts[lang].get(tid) or texts["fr"].get(tid)

    # compétences de récolte : objet récolté -> métier, niveau
    by_item = {}
    for s in g.rows("skills"):
        it = s.get("gatheredRessourceItem", -1)
        if it > 0 and (it not in by_item or s["levelMin"] < by_item[it]["level"]):
            by_item[it] = {"job": s["parentJobId"], "level": s["levelMin"]}
    jobs = {j["id"]: j for j in g.rows("jobs")}

    wanted = {int(i) for m in snap["maps"] for i in m["r"]}
    resources = {}
    for it in g.rows("items"):
        iid = it.get("id")
        if iid not in wanted:
            continue
        meta = by_item.get(iid, {})
        job = jobs.get(meta.get("job"))
        resources[iid] = {
            "id": iid,
            "name": name(it["nameId"], "fr"),
            "names": {lang: name(it["nameId"], lang) for lang in LANGS},
            "iconId": it.get("iconId"),
            # nom français du métier = clé interne (couleurs, délais) ; libellé traduit par l'appli
            "job": name(job["nameId"], "fr") if job else "Autre",
            "jobId": meta.get("job"),
            "level": meta.get("level", it.get("level")),
        }

    # positions : celles de la liste fournie (déjà vérifiées sur les cartes du monde)
    maps = []
    for m in snap["maps"]:
        res = {int(i): q for i, q in m["r"].items() if int(i) in resources}
        if res and m["w"] and m["w"] > 0:
            maps.append({"mapId": m["m"], "world": m["w"], "x": m["x"], "y": m["y"], "res": res})

    name_ids = {w["id"]: w["nameId"] for w in g.rows("worldmaps")}
    worlds = sorted({m["world"] for m in maps})
    world_names = {lang: {w: name(name_ids.get(w), lang) or f"{w}" for w in worlds} for lang in LANGS}

    os.makedirs(g.CACHE, exist_ok=True)
    out = os.path.join(g.CACHE, "resources.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({
            "built": time.strftime("%Y-%m-%d"),
            "worlds": world_names["fr"],
            "worldNames": world_names,
            "resources": list(resources.values()),
            "maps": maps,
        }, f, ensure_ascii=False)
    print(f"{len(resources)} ressources, {len(maps)} maps, {len(worlds)} mondes -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
