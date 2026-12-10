"""
Accès en lecture seule aux données du jeu (bundles Unity de Dofus 3).
Aucun fichier du jeu n'est jamais écrit.

Dossier du jeu : variable DOFUS_DIR, sinon l'emplacement d'installation habituel.
"""
import os
import sys
import warnings

warnings.filterwarnings("ignore")


def default_game_dirs():
    home = os.path.expanduser("~")
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.join(home, "AppData", "Local")
        return [os.path.join(base, "Ankama", "Dofus-dofus3"), os.path.join(base, "Ankama", "Dofus 3")]
    if sys.platform == "darwin":
        sup = os.path.join(home, "Library", "Application Support")
        return [os.path.join(sup, "Ankama", "Dofus-dofus3"), os.path.join(sup, "Ankama", "Dofus 3"),
                "/Applications/Dofus.app"]
    return [os.path.join(home, ".local", "share", "Ankama", "Dofus-dofus3")]


def find_content(game_dir):
    """Dossier StreamingAssets/Content dans une installation de Dofus 3 (Windows : Dofus_Data,
    macOS : Dofus.app/Contents/Resources/Data), ou None."""
    if not game_dir or not os.path.isdir(game_dir):
        return None
    rel = [("Dofus_Data",), ("Dofus.app", "Contents", "Resources", "Data"),
           ("Contents", "Resources", "Data"), ()]
    for r in rel:
        p = os.path.join(game_dir, *r, "StreamingAssets", "Content")
        if os.path.isdir(os.path.join(p, "Data")):
            return p
    for root, dirs, _ in os.walk(game_dir):          # installation rangée autrement
        if root.count(os.sep) - game_dir.count(os.sep) > 5:
            dirs[:] = []
            continue
        if os.path.basename(root) == "Content" and os.path.isdir(os.path.join(root, "Data")):
            return root
    return None


def locate_game():
    env = os.environ.get("DOFUS_DIR")
    for d in ([env] if env else []) + default_game_dirs():
        if find_content(d):
            return d
    return env or default_game_dirs()[0]


GAME = locate_game()
CONTENT = find_content(GAME) or os.path.join(GAME, "Dofus_Data", "StreamingAssets", "Content")
DATA = os.path.join(CONTENT, "Data")
# Cache hors du dossier de l'application. MR_CACHE pour le changer.
CACHE = os.environ.get("MR_CACHE") or os.path.join(os.path.expanduser("~"), ".minimap-ressource", "cache")


def unitypy():
    """Lecteur des fichiers du jeu, chargé seulement pour construire les données (pas pendant
    la détection, ni dans l'application installée)."""
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = "6000.3.16f1"
    return UnityPy


def data_root(name: str):
    """Renvoie (typetree, refs) d'une table `data_assets_<name>dataroot.asset.bundle`.

    refs : dict rid -> data des références managées (SerializeReference)."""
    UnityPy = unitypy()
    path = os.path.join(DATA, f"data_assets_{name}dataroot.asset.bundle")
    env = UnityPy.load(path)
    for o in env.objects:
        if o.type.name == "MonoBehaviour":
            d = o.read_typetree()
            refs = {
                r["rid"]: r.get("data")
                for r in (d.get("references") or {}).get("RefIds", [])
            }
            return d, refs
    raise RuntimeError(f"table vide : {path}")


def rows(name: str):
    """Liste des lignes (dicts) d'une table, via objectsById -> références."""
    d, refs = data_root(name)
    obi = d.get("objectsById")
    if obi:
        return [refs.get(v["rid"]) for v in obi["m_values"] if refs.get(v["rid"])]
    return [v for v in refs.values() if v]
