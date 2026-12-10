"""
Point d'entrée unique du moteur d'analyse (empaqueté en exécutable pour l'application).

  engine locate                     -> {"game": dossier trouvé ou null}
  engine check --game DIR           -> {"ok": bool, "content": ...}
  engine setup --game DIR           -> prépare le cache depuis le jeu ; une ligne JSON par étape
  engine serve                      -> détecteur en continu (voir detector.py)
  engine image FICHIER              -> analyse une capture (démo)

Les lignes JSON vont sur la sortie standard ; les messages de travail sur la sortie d'erreur.
"""
import contextlib
import json
import os
import sys
import time
import traceback

SETUP_VERSION = 2     # à augmenter quand le contenu du cache change


def out(obj):
    print(json.dumps(obj, ensure_ascii=False), flush=True)


def set_game(game):
    if game:
        os.environ["DOFUS_DIR"] = game


def cmd_locate():
    import gamedata as g
    out({"game": g.GAME if g.find_content(g.GAME) else None})


def cmd_check(game):
    import gamedata as g
    c = g.find_content(game)
    ok = bool(c) and os.path.exists(os.path.join(c, "Picto", "Worldmaps", "worldmap_assets_.bundle"))
    out({"ok": ok, "content": c})


def cmd_setup(game):
    set_game(game)
    import gamedata as g
    if not g.find_content(g.GAME):
        out({"error": "game-not-found"})
        return 1
    steps = [
        ("tiles", lambda: __import__("extract_worldmap_tiles").main()),
        ("catalog", lambda: __import__("worldmap_catalog").main()),
        ("names", lambda: __import__("build_resources").main()),
        ("assemble", lambda: __import__("assemble_worldmap").main()),
        ("icons", lambda: __import__("extract_icons").main()),
        ("features", lambda: __import__("detector").build_features()),
    ]
    keep = "--keep-tiles" in sys.argv
    sys.argv = sys.argv[:1]            # certains scripts lisent leurs propres arguments
    os.makedirs(g.CACHE, exist_ok=True)
    for i, (name, run) in enumerate(steps):
        out({"step": name, "index": i, "total": len(steps)})
        t = time.time()
        try:
            with contextlib.redirect_stdout(sys.stderr):
                rc = run()
            if rc:
                raise RuntimeError(f"code {rc}")
        except Exception as e:
            traceback.print_exc()
            out({"error": f"{name}: {e}"})
            return 1
        print(f"[{name}] {time.time() - t:.1f} s", file=sys.stderr, flush=True)
    # les tuiles brutes (~900 Mo) ne servent qu'à l'assemblage
    if not keep:
        import shutil
        shutil.rmtree(os.path.join(g.CACHE, "worldmap"), ignore_errors=True)
    with open(os.path.join(g.CACHE, "setup.json"), "w", encoding="utf-8") as f:
        json.dump({"version": SETUP_VERSION, "game": g.GAME, "at": time.strftime("%Y-%m-%d %H:%M")}, f)
    out({"done": True, "total": len(steps)})
    return 0


def main() -> int:
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 0
    cmd, rest = args[0], args[1:]
    game = rest[rest.index("--game") + 1] if "--game" in rest else None
    if cmd == "locate":
        cmd_locate()
    elif cmd == "check":
        cmd_check(game)
    elif cmd == "setup":
        return cmd_setup(game)
    elif cmd in ("serve", "image", "build"):
        set_game(game)
        import detector
        sys.argv = ["detector", {"serve": "--serve", "image": "--image", "build": "--build"}[cmd]] + \
            [a for a in rest if a != "--game" and a != game]
        if cmd == "serve":
            sys.argv += ["--interval", "0.033"]
        return detector.main()
    else:
        print(f"commande inconnue : {cmd}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
