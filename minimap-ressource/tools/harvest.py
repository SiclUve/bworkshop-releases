"""
Détection automatique des récoltes (lecture seule).

Principe :
- l'infobulle de ressource (tools/tooltip.py) donne l'état : « disponible » (verbe bleu :
  Couper / Faucher / Miner / Cueillir) ou « épuisé » (texte rouge-orange) ; le nom affiché
  est lu par OCR Windows (tooltip.read_name) pour identifier la ressource ;
- la map courante est déduite de la minimap : son centre est la position du joueur, la
  projection (cache/worldmaps/index.json) convertit en coordonnées de map ; l'identification
  tolère un décalage de 1-2 cases (intérieurs où le détecteur se trompe) : la ressource lue
  par OCR est cherchée parmi les cases voisines et attribuée à la case qui la contient :
- un clic gauche pendant qu'une infobulle « disponible » est affichée => récolte immediate
  (événement « click », timer complet dès l'instant du clic) ; le clic est mémorisé même si
  l'infobulle disparaît aussitôt (c'est le cas en jeu) ;
- une observation « disponible » puis « épuisé » de la MÊME ressource sur le MÊME spot =>
  une unité récoltée entre les deux (événement « transition », filet de sécurité si le
  clic a été manqué) ;
- un « épuisé » sans clic ni observation « disponible » récente ne déclenche RIEN : c'est
  le passage sur la carte qui marque les ressources non récoltées comme déjà récoltées
  (événement « skip » au départ, voir track_map).

Les événements portent la ressource (« res ») : les timers par unité sont gérés côté overlay.
L'identification par OCR est exigée dès qu'un texte est lisible (y compris sur les maps à
une seule ressource, pour écarter les faux panneaux : chat, barre de vie, décor) ; si
l'OCR est illisible, repli sur l'id unique des maps mono-ressource.

Lecture seule : l'écran, la position du curseur et l'état du bouton gauche sont lus
passivement (GetCursorPos / GetAsyncKeyState) ; rien n'est envoyé au jeu.
"""
import json
import math
import os
import sys
import tempfile
import time
import unicodedata
from difflib import SequenceMatcher

import cv2

import gamedata as g
import tooltip


def _log(msg):
    """Journal de debug (mr-harvest.log dans le dossier d'état) : diagnostic terrain."""
    try:
        d = os.environ.get("MR_STATE") or tempfile.gettempdir()
        p = os.path.join(d, "mr-harvest.log")
        if os.path.exists(p) and os.path.getsize(p) > 300_000:
            open(p, "w").close()
        with open(p, "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (time.strftime("%H:%M:%S"), msg))
    except OSError:
        pass


def load_data(cache=None):
    """(projection, maps, noms) ou (None, None, None).

    projection : monde -> {originX, originY, mapW, mapH, ...} ;
    maps : monde -> {(x, y): [ids de ressources]} ; noms : id -> [noms FR/EN].
    """
    cache = cache or g.CACHE
    try:
        with open(os.path.join(cache, "worldmaps", "index.json"), encoding="utf-8") as f:
            projection = json.load(f)
        with open(os.path.join(cache, "resources.json"), encoding="utf-8") as f:
            res = json.load(f)
    except (OSError, ValueError):
        return None, None, None
    maps, names = {}, {}
    for m in res.get("maps", []):
        ids = [str(i) for i in (m.get("res") or {})]
        if not ids:
            continue
        # plusieurs maps peuvent partager les mêmes coordonnées (intérieurs de mines, donjons…) :
        # on fusionne leurs ressources au lieu d'écraser (chaque map a son propre mapId, ignoré ici)
        cell = maps.setdefault(str(m.get("world")), {}).setdefault((m.get("x"), m.get("y")), [])
        for i in ids:
            if i not in cell:
                cell.append(i)
    for r in res.get("resources", []):
        ns = [r.get("name")] + list((r.get("names") or {}).values())
        names[str(r.get("id"))] = [n for n in ns if n]
    return projection, maps, names


def map_at(projection, world, scale, tx, ty, rect):
    """Coordonnées (x, y) de la map sous le centre de la minimap (position du joueur), ou None."""
    P = projection.get(str(world)) if projection else None
    if not P or not rect or not scale:
        return None
    rx, ry, rw, rh = rect
    cx, cy = rx + rw / 2.0, ry + rh / 2.0     # centre de la minimap = joueur
    x = math.floor(((cx - tx) / scale - P["originX"]) / P["mapW"])
    y = math.floor(((cy - ty) / scale - P["originY"]) / P["mapH"])
    return x, y


def _norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.lower().split())


def _score(a, b):
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if a in b or b in a:          # « Frêne » contenu dans « Bois de Frêne »
        return 0.9
    return SequenceMatcher(None, a, b).ratio()


def match_resource(text, candidates):
    """candidates : [(id, [noms])] ; renvoie (id, score) du meilleur, (None, score) si < 0.6."""
    best, best_s = None, 0.0
    for rid, names in candidates:
        s = max((_score(text, n) for n in names), default=0.0)
        if s > best_s:
            best, best_s = rid, s
    return (best, best_s) if best_s >= 0.6 else (None, best_s)


class HarvestWatcher:
    """Machine à états des observations d'infobulles ; produit des événements de récolte."""

    FENETRE_DISPO_MS = 15 * 60 * 1000   # une observation « disponible » reste valable 15 min
    COOLDOWN_MS = 60 * 1000             # au plus un événement skip par ressource et par minute
    CROP = 420                          # demi-côté de la zone cherchée autour du curseur (px image)
    CONFIRM_MS = 300                    # stabilité requise pour confirmer un changement de map
                                        # (avec perte de verrou entre-temps : vrai chargement)
    CONFIRM_SLOW_MS = 1500              # sans perte de verrou, un saut adjacent doit persister
                                        # ce délai (les faux recalages des intérieurs flicker ~1 s)
    FAR_LOST_MS = 400                   # perte de verrou minimale pour accepter un saut lointain
                                        # (téléportation, entrée de mine = vrai chargement)
    SUSPECT_MS = 2000                   # au-delà, un saut lointain sans verrou perdu est abandonné
    GAP_MS = 5 * 1000                   # trou de suivi plus long (alt-tab) : on oublie le candidat
                                        # en cours, mais on GARDE la map courante (le joueur n'a
                                        # pas pu bouger pendant l'alt-tab)
    SPOT_PX = 120                       # distance curseur minimale entre deux spots distincts
    CLICK_COOLDOWN_MS = 3 * 1000        # anti double-clic sur un même spot
    CLICK_WINDOW_MS = 2500              # un clic reste utilisable ce délai (l'infobulle peut
                                        # disparaître dès le clic, avant l'observation suivante)
    CLICK_EPUISE_MS = 2000              # clic direct : une infobulle « épuisé » apparaissant
                                        # après le clic sur ce spot attribue la récolte
    CLICK_SKEW_MS = 600                 # tolérance d'échantillonnage (~0,4 s) : le clic doit
                                        # suivre l'observation « disponible », pas la précéder
    DISPO_MEMORY_MS = 4000              # une infobulle « disponible » vue reste utilisable
                                        # pour attribuer un clic dont elle a disparu
    CLICK_POS_PX = 120                  # le clic doit avoir lieu près du survol mémorisé
                                        # (aligné sur SPOT_PX : au-delà, c'est un autre spot)
    REEMIT_MS = 10 * 60 * 1000          # délai au-delà duquel une marque sur un spot est
                                        # considérée expirée (timer forcément terminé)

    def __init__(self, projection, maps, names=None):
        self.projection, self.maps, self.names = projection, maps, names or {}
        self.sightings = {}             # (key, rid, spot) -> ms epoch de la dernière observation « disponible »
        self.skip_emit = {}             # (key, rid) -> ms epoch du dernier événement « skip » (anti-flicker)
        self._tip = {}                  # empreinte du bandeau nom -> rid : l'OCR ne relit pas un panneau inchangé
        self._warned = False
        self.current = None             # clé de la map courante confirmée
        self.lost_ms = float(self.FAR_LOST_MS)  # ms de verrou perdu depuis la dernière confirmation
                                            # (init : premier verrou inconnu -> confirmation rapide)
        self.active_ms = 0.0            # temps actif passé sur la map courante (hors chargements)
        self.candidate = None           # (clé, depuis ms) : changement de map en cours de confirmation
        self.seen_dispo = set()         # rids vus « disponible » pendant la visite courante
        self.last_track = 0.0           # ms epoch du dernier appel à track_map
        self._raw = None                # dernière cellule brute calculée (pour le journal)
        self._beat = 0.0                # dernier battement de journal
        self.spots = {}                 # (key, rid) -> [(x, y)...] positions curseur des spots vus
        self.spot_emit = {}             # (key, rid, spot) -> ms du dernier événement sur ce spot
        self.spot_epuise = {}           # (key, rid, spot) -> ms de la dernière vue « épuisé »
        self.click_at = 0.0             # ms epoch du dernier clic gauche vu (0 = aucun)
        self.click_pos = None           # position (x, y) de ce clic, dans le repère de l'image
        self.last_dispo = None          # dernière infobulle « disponible » : dict skey/key/rid/spot/t/pos
        self._diag_at = {}              # cat -> dernière heure de log de diagnostic (rate-limit)
        _log("watcher init : %d maps à ressources" % sum(len(v) for v in self.maps.values()))

    def _diag(self, cat, msg):
        """Journal de diagnostic rate-limité : une ligne par catégorie toutes les 10 s."""
        t = time.time()
        if t - self._diag_at.get(cat, 0) < 10:
            return
        self._diag_at[cat] = t
        _log("diag [%s] %s" % (cat, msg))

    def _spot(self, key, rid, pos):
        """Index du spot (position du curseur) pour cette ressource ; en crée un si nouveau.
        Deux infobulles assez espacées = deux unités différentes de la même ressource."""
        lst = self.spots.setdefault((key, rid), [])
        for i, (sx, sy) in enumerate(lst):
            if abs(sx - pos[0]) <= self.SPOT_PX and abs(sy - pos[1]) <= self.SPOT_PX:
                return i
        lst.append(pos)
        _log("nouveau spot %s res=%s #%d %s" % (key, rid, len(lst) - 1, pos))
        return len(lst) - 1

    def _identify(self, crop, rect, ids, fallback=None):
        """Id de la ressource affichée : OCR du nom (+ matching flou) contre la liste `ids`.
        Un texte lu qui ne correspond à aucune ressource fait rejeter le panneau (faux
        positifs : chat, notifications, décor). Repli sur `fallback` (ids de la case calculée)
        quand elle n'a qu'une ressource et que l'OCR est illisible ou le nom proche."""
        x, y, w, h = rect
        band = crop[y:y + max(1, int(0.45 * h)), x:x + w]
        # empreinte quantifiée : robuste aux petits déplacements du curseur (sinon l'OCR
        # relit le même panneau — barre de vie, etc. — à chaque observation)
        small = cv2.resize(band, (24, 10), interpolation=cv2.INTER_AREA)
        fp = hash((small // 24).tobytes())
        if fp in self._tip:
            return self._tip[fp]
        text = tooltip.read_name(crop, rect)
        rid, score = None, 0.0
        if text:
            rid, score = match_resource(text, [(i, self.names.get(str(i), [])) for i in ids])
            _log("OCR '%s' -> %s (score %.2f)" % (text, rid, score))
        else:
            self._diag("ocr-none", "OCR illisible sur le panneau %s" % (rect,))
        fb = fallback if fallback is not None else ids
        if rid is None and len(fb) == 1 and (not text or score >= 0.5):
            rid = fb[0]                  # repli : case mono-ressource, OCR illisible ou nom proche
        if rid is None and not text and len(ids) > 1 and not self._warned:
            self._warned = True
            print("récoltes auto : nom d'infobulle illisible (OCR absent ?) — "
                  "maps à plusieurs ressources ignorées", file=sys.stderr, flush=True)
        self._tip[fp] = rid
        if len(self._tip) > 64:          # cache borné
            self._tip.pop(next(iter(self._tip)))
        return rid

    def track_map(self, state, now=None):
        """Suit la map courante (centre de la minimap = joueur) ; renvoie les événements « skip »
        émis quand on quitte une map sans y avoir rien récolté. Appelé à chaque image, y compris
        quand le détecteur n'a pas verrouillé (écran de chargement) : seul un long trou (alt-tab)
        réinitialise le candidat, jamais la map courante.

        Anti faux-sauts : dans les intérieurs (mines…) l'art ne correspond pas aux templates et le
        détecteur calcule des cellules qui flickent. Un changement de cellule n'est confirmé que
        s'il y a eu une PERTE DE VERROU entre-temps (vrai chargement/transition) ; un saut lointain
        sans perte de verrou est ignoré, un saut adjacent sans perte doit persister longuement."""
        now = now if now is not None else time.time() * 1000
        dt = (now - self.last_track) if self.last_track else 0
        if dt > self.GAP_MS:
            self.candidate = None          # alt-tab / long trou : on oublie le candidat en cours
            _log("gap %.1fs" % (dt / 1000))
        self.last_track = now
        if not state or not state.get("ok"):
            if dt > 0:
                self.lost_ms += min(dt, 1000)   # verrou perdu : indice d'un vrai changement de map
            return []
        rect = state.get("rect")
        win = state.get("window")
        if rect and win and rect[2] * rect[3] > 0.3 * win[2] * win[3]:
            return []                     # grande carte ouverte : le centre n'est plus le joueur
        cell = map_at(self.projection, state.get("world"), state.get("scale"),
                      state.get("tx", 0), state.get("ty", 0), rect)
        if cell is None:
            return []
        world = str(state.get("world"))
        ids = self.maps.get(world, {}).get(cell)
        key = "%s:%s,%s" % (world, cell[0], cell[1])
        if key != self._raw:
            self._raw = key
            _log("cellule %s (%s)" % (key, "connue" if ids else "SANS ressources connues"))
        if key == self.current:
            self.candidate = None
            if 0 < dt < 1000:             # temps actif passé sur la map (plafonné par appel)
                self.active_ms += dt
            if now - self._beat > 10_000:
                self._beat = now
                _log("sur %s (actif %.1fs)" % (key, self.active_ms / 1000))
            return []
        # changement candidat, y compris vers une map SANS ressources connues : le départ de
        # l'ancienne map doit être émis dès qu'il est confirmé, quelle que soit la nouvelle
        if not self.candidate or self.candidate[0] != key:
            self.candidate = (key, now)
            return []
        stable = now - self.candidate[1]
        far = False
        if self.current is not None:
            _, _, coord = self.current.partition(":")
            cx, cy = (int(v) for v in coord.split(","))
            far = max(abs(cell[0] - cx), abs(cell[1] - cy)) > 1
        if far and self.lost_ms < self.FAR_LOST_MS:
            # saut lointain sans perte de verrou : mauvais recalage probable (intérieur),
            # on ignore — et on réinitialise le candidat s'il persiste pour recommencer à zéro
            if stable > self.SUSPECT_MS:
                if now - getattr(self, "_suspect_at", 0) > 10_000:
                    self._suspect_at = now
                    _log("saut suspect ignoré %s -> %s (verrou perdu %.0f ms)"
                         % (self.current, key, self.lost_ms))
                self.candidate = None
            return []
        need = self.CONFIRM_MS if self.lost_ms >= self.FAR_LOST_MS else self.CONFIRM_SLOW_MS
        if stable < need:
            return []
        events = self._leave(self.current, now)
        _log("map confirmée %s (précédente %s, %d événements, verrou perdu %.0f ms, inliers %s)"
             % (key, self.current, len(events), self.lost_ms, state.get("inliers")))
        self.current = key
        self.active_ms = 0
        self.lost_ms = 0.0
        self.seen_dispo = set()
        self.candidate = None
        return events

    def _leave(self, old_key, now):
        """Événements « skip » pour la map quittée : toutes les ressources non vues « disponible »
        pendant la visite sont considérées déjà récoltées (règle utilisateur : pas de séjour
        minimum). Le timer raccourci est appliqué côté overlay."""
        if not old_key:
            return []
        _log("départ de %s (actif %.1fs)" % (old_key, self.active_ms / 1000))
        world, _, coord = old_key.partition(":")
        x, y = (int(v) for v in coord.split(","))
        events = []
        for rid in self.maps.get(world, {}).get((x, y)) or []:
            if rid in self.seen_dispo:
                continue                  # vue disponible pendant la visite : on ne marque pas
            skey = (old_key, rid)
            if skey in self.skip_emit and now - self.skip_emit[skey] <= self.COOLDOWN_MS:
                continue
            self.skip_emit[skey] = now
            events.append({"event": "harvest", "key": old_key, "kind": "skip",
                           "res": rid, "t1": round(now)})
        return events

    def _click_memory(self, now, x, y):
        """Clic à attribuer à la dernière infobulle « disponible » vue (le clic sur une
        ressource la fait disparaître aussitôt, avant l'observation suivante). Garde-fous :
        clic récent, postérieur au survol (à la tolérance d'échantillonnage près), et proche
        de la position du survol — sinon le clic ne concerne pas cette ressource."""
        d = self.last_dispo
        if not self.click_at or now - self.click_at > self.CLICK_WINDOW_MS:
            return None
        if not d or now - d["t"] > self.DISPO_MEMORY_MS:
            return None
        if self.click_at < d["t"] - self.CLICK_SKEW_MS:
            return None                     # clic antérieur au survol : il ne le concerne pas
        px, py = self.click_pos or (x, y)
        if abs(d["pos"][0] - px) > self.CLICK_POS_PX or abs(d["pos"][1] - py) > self.CLICK_POS_PX:
            return None
        skey = d["skey"]
        last = self.spot_emit.get(skey)
        if last is not None and now - last <= self.REEMIT_MS:
            return None                     # spot déjà marqué récemment
        t1 = round(self.click_at)
        self.click_at = 0.0
        self.click_pos = None
        self.last_dispo = None
        self.spot_emit[skey] = now
        self.sightings.pop(skey, None)
        _log("event click %s res=%s spot=%d" % (d["key"], d["rid"], d["spot"]))
        return {"event": "harvest", "key": d["key"], "kind": "click", "res": d["rid"],
                "spot": d["spot"], "t1": t1}

    def _click_epuise(self, skey, now, x, y, prev_epuise):
        """Clic direct sur une ressource : l'infobulle « disponible » n'a pas eu le temps de
        s'afficher avant le clic ; seule l'infobulle « épuisé » apparaît après. On attribue le
        clic au spot si le clic est récent et proche, et si le spot n'était pas déjà vu épuisé
        depuis moins d'un délai de repousse (sinon le clic n'a rien récolté, la ressource
        était déjà à terre). Ne se déclenche jamais sur simple survol : un clic est requis."""
        key, rid, spot = skey
        if not self.click_at or now - self.click_at > self.CLICK_EPUISE_MS:
            return None
        if prev_epuise is not None and self.click_at - prev_epuise < self.REEMIT_MS:
            return None                     # déjà vu épuisé récemment : le clic n'a rien récolté
        px, py = self.click_pos or (x, y)
        if abs(px - x) > self.CLICK_POS_PX or abs(py - y) > self.CLICK_POS_PX:
            return None
        last = self.spot_emit.get(skey)
        if last is not None and now - last <= self.REEMIT_MS:
            return None                     # spot déjà marqué récemment
        t1 = round(self.click_at)
        self.click_at = 0.0
        self.click_pos = None
        self.spot_emit[skey] = now
        _log("event click direct %s res=%s spot=%d" % (key, rid, spot))
        return {"event": "harvest", "key": key, "kind": "click", "res": rid,
                "spot": spot, "t1": t1}

    def observe(self, frame, cursor, state, now=None, click_ms=None, click_pos=None):
        """Événement de récolte (dict) ou None.

        frame : image BGR de la zone client du jeu ; cursor : (x, y) du curseur dans cette image ;
        state : dernier état du détecteur (ok, world, scale, tx, ty, rect) ; now : ms epoch ;
        click_ms : horodatage exact (ms epoch) du dernier clic gauche, transmis à chaque
        observation (le clic est bref alors que l'observation est lente, et le clic fait
        souvent disparaître l'infobulle) ; click_pos : position (x, y) de ce clic."""
        now = now if now is not None else time.time() * 1000
        if click_ms:
            if float(click_ms) > self.click_at:
                _log("clic reçu t=%.0f pos=%s" % (float(click_ms), click_pos))
            self.click_at = max(self.click_at, float(click_ms))
            if click_pos:
                self.click_pos = click_pos
        if not state or not state.get("ok"):
            return None
        h, w = frame.shape[:2]
        x, y = cursor
        if not (0 <= x < w and 0 <= y < h):
            return None
        # recherche limitée autour du curseur : coût constant quelle que soit la fenêtre
        x0, y0 = max(0, int(x) - self.CROP), max(0, int(y) - self.CROP)
        x1, y1 = min(w, int(x) + self.CROP), min(h, int(y) + self.CROP)
        crop = frame[y0:y1, x0:x1]
        rects = tooltip.find_tooltips(crop, near=(x - x0, y - y0), radius=self.CROP)
        if not rects:
            self._diag("no-panel", "aucun panneau sombre près du curseur (%d,%d)" % (int(x), int(y)))
            return self._click_memory(now, x, y)
        cell = map_at(self.projection, state.get("world"), state.get("scale"),
                      state.get("tx", 0), state.get("ty", 0), state.get("rect"))
        if cell is None:
            return None
        world = str(state.get("world"))
        wmaps = self.maps.get(world, {})
        # Le détecteur peut être décalé d'1-2 cases (surtout dans les intérieurs — mines… —
        # où l'art ne correspond pas aux templates et où la position flicker) : on cherche la
        # ressource parmi les cases voisines et on retient la case qui la contient vraiment,
        # au lieu d'abandonner quand la case calculée est fausse ou sans ressources.
        rid_cell = {}                   # rid -> (case, distance) la plus proche de la case calculée
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                c = (cell[0] + dx, cell[1] + dy)
                cids = wmaps.get(c)
                if not cids:
                    continue
                d2 = abs(dx) + abs(dy)
                for i in cids:
                    if i not in rid_cell or d2 < rid_cell[i][1]:
                        rid_cell[i] = (c, d2)
        if not rid_cell:
            self._diag("no-res", "aucune ressource connue dans un rayon de 2 cases autour de %s" % (cell,))
            return self._click_memory(now, x, y)
        ids = list(rid_cell)
        # plusieurs panneaux sombres peuvent être proches du curseur (chat, notifications,
        # décor) : on prend le premier qui a une ligne d'état lisible ET un nom identifié
        rect = st = rid = None
        diag = None
        for cand in rects:
            s = tooltip.bottom_state(crop, cand)
            if s is None:
                diag = diag or "panneau %s : ligne d'état illisible (couleurs)" % (cand,)
                continue
            r = self._identify(crop, cand, ids, fallback=wmaps.get(cell))
            if r is None:
                diag = diag or "panneau %s : nom non identifié" % (cand,)
                continue
            rect, st, rid = cand, s, r
            break
        if rect is None:
            if diag:
                self._diag("no-ident", "%s (%d ressources voisines)" % (diag, len(ids)))
            return self._click_memory(now, x, y)
        cell = rid_cell[rid][0]         # case réelle de la ressource identifiée
        key = "%s:%s,%s" % (world, cell[0], cell[1])
        # spot = position du curseur : deux infobulles assez espacées = deux unités différentes
        spot = self._spot(key, rid, (int(x), int(y)))
        skey = (key, rid, spot)
        last = self.spot_emit.get(skey)
        if st == "disponible":
            if last is not None and now - last <= self.REEMIT_MS:
                return None                 # spot déjà marqué récolté récemment : on ignore
            self.sightings[skey] = now
            self.seen_dispo.add(rid)
            self.last_dispo = {"skey": skey, "key": key, "rid": rid, "spot": spot,
                               "t": now, "pos": (int(x), int(y))}
            # clic récent sur ce spot = récolte en cours : timer complet dès l'instant du
            # clic (que l'infobulle soit encore visible ou déjà disparue)
            return self._click_memory(now, x, y)
        # « épuisé » : plus d'événement « déjà récolté » au survol — c'est le skip (départ de
        # la carte) qui marque les ressources non récoltées. Restent un clic récent sur CE
        # spot (timer complet dès le clic), la transition disponible -> épuisé (récolte
        # entre deux observations), et le clic direct (infobulle « épuisé » apparaissant
        # après un clic récent sur un spot pas déjà vu épuisé).
        prev_epuise = self.spot_epuise.get(skey)
        self.spot_epuise[skey] = now
        if self.last_dispo and self.last_dispo["skey"] == skey:
            ev = self._click_memory(now, x, y)
            if ev is not None:
                return ev
        t0 = self.sightings.pop(skey, None)
        if t0 is not None and 0 < now - t0 < self.FENETRE_DISPO_MS \
                and (last is None or now - last > self.CLICK_COOLDOWN_MS):
            # vu « disponible » puis « épuisé » sur le MÊME spot : récolte entre les deux
            self.spot_emit[skey] = now
            _log("event transition %s res=%s spot=%d" % (key, rid, spot))
            return {"event": "harvest", "key": key, "kind": "transition", "res": rid,
                    "spot": spot, "t0": round(t0), "t1": round(now)}
        ev = self._click_epuise(skey, now, x, y, prev_epuise)
        if ev is not None:
            return ev
        return None
