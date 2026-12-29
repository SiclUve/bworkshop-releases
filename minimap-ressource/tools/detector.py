"""
Détecteur de minimap : retrouve, dans une capture de la fenêtre Dofus, la zone où la
minimap affiche la carte du monde, et la transformation carte -> écran.

Principe :
- pour chaque monde, des points SIFT sont calculés une fois sur la carte assemblée
  (cache/features/<monde>.npz) ;
- sur la capture, on apparie les points SIFT avec ceux des mondes, puis on estime par
  RANSAC une similitude (échelle + translation, rotation ~0) carte -> écran ;
- le rectangle de la minimap = plus grande zone où la capture ressemble à la carte
  projetée (comparaison par blocs) ;
- ensuite on suit : on ne cherche plus que dans le rectangle précédent (élargi) et dans
  la partie de la carte qui y était visible.

Lecture seule : rien n'est envoyé au jeu (ni clic, ni touche), on ne lit que l'écran.

Usage :
  python detector.py --build                 # pré-calcule les points des cartes
  python detector.py --image capture.png     # analyse une image, affiche le JSON
  python detector.py --serve [--interval 0.25]  # boucle : capture la fenêtre Dofus, une ligne JSON par analyse
"""
import argparse
import json
import math
import os
import sys
import time

import cv2
import numpy as np

import gamedata as g
import harvest
import osapi

FEAT_DIR = os.path.join(g.CACHE, "features")
MAPS_DIR = os.path.join(g.CACHE, "worldmaps")
REF_MAX = 4096           # côté max de la carte de référence pour les points SIFT
MIN_INLIERS = 12
BLOCK = 12               # taille des blocs pour délimiter la minimap (px écran)


# ---------------------------------------------------------------- cartes de référence

class World:
    """Points SIFT d'une carte du monde. Chargés au premier usage (démarrage rapide : seul le
    monde affiché est chargé tout de suite)."""

    def __init__(self, wid):
        self.id = wid
        self._gray = None
        self._loaded = False

    def _load(self):
        d = np.load(os.path.join(FEAT_DIR, f"{self.id}.npz"))
        self._pts = d["pts"].astype(np.float32)         # coordonnées carte zoom 1.0
        self._desc = d["desc"].astype(np.float32)
        self._ref_scale = float(d["ref_scale"])
        self._flann = cv2.FlannBasedMatcher({"algorithm": 1, "trees": 4}, {"checks": 48})
        self._flann.add([self._desc])
        self._flann.train()
        self._loaded = True

    def __getattr__(self, name):
        if name in ("pts", "desc", "ref_scale", "flann"):
            if not self.__dict__.get("_loaded"):
                self._load()
            return self.__dict__["_" + name]
        raise AttributeError(name)

    def gray(self):
        """Carte en niveaux de gris à l'échelle de référence (pour délimiter la minimap)."""
        if self._gray is None:
            img = cv2.imread(os.path.join(MAPS_DIR, f"{self.id}.png"), cv2.IMREAD_GRAYSCALE)
            self._gray = cv2.resize(img, None, fx=self.ref_scale, fy=self.ref_scale, interpolation=cv2.INTER_AREA)
        return self._gray


def build_features(worlds=None):
    os.makedirs(FEAT_DIR, exist_ok=True)
    index = json.load(open(os.path.join(MAPS_DIR, "index.json")))
    sift = cv2.SIFT_create()
    for wid in worlds or list(index):
        img = cv2.imread(os.path.join(MAPS_DIR, f"{wid}.png"), cv2.IMREAD_GRAYSCALE)
        f = min(1.0, REF_MAX / max(img.shape))
        small = cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA) if f < 1 else img
        kps, desc = sift.detectAndCompute(small, None)
        pts = np.array([k.pt for k in kps], np.float32) / f
        np.savez_compressed(os.path.join(FEAT_DIR, f"{wid}.npz"), pts=pts, desc=desc, ref_scale=f)
        print(f"monde {wid} : {len(kps)} points (référence {small.shape[1]}x{small.shape[0]})")


def load_worlds():
    index = json.load(open(os.path.join(MAPS_DIR, "index.json")))
    return {int(w): World(int(w)) for w in index if os.path.exists(os.path.join(FEAT_DIR, f"{w}.npz"))}


# ---------------------------------------------------------------- détection

def load_cells():
    """Maps ayant des ressources, par monde : là où l'overlay dessine des icônes."""
    try:
        res = json.load(open(os.path.join(g.CACHE, "resources.json"), encoding="utf-8"))
        idx = json.load(open(os.path.join(MAPS_DIR, "index.json")))
    except OSError:
        return {}, {}
    cells = {}
    for m in res["maps"]:
        cells.setdefault(m["world"], set()).add((m["x"], m["y"]))
    return {w: np.array(sorted(v), np.float32) for w, v in cells.items()}, {int(k): v for k, v in idx.items()}


class Detector:
    def __init__(self, worlds, cells=None):
        self.worlds = worlds
        self.sift = cv2.SIFT_create(nfeatures=5000)
        self.last = None                    # dernier résultat valide (pour le suivi)
        self.shown = None                   # état que l'overlay affiche (ses icônes sont dans la capture)
        self.order = [1] + [w for w in worlds if w != 1]
        self.cells, self.proj = cells if cells is not None else load_cells()
        self.clock = time.perf_counter      # remplaçable (banc de test : horloge simulée)
        self.key = None                     # image de référence du glissement en cours

    # -- icônes de l'overlay : elles apparaissent dans la capture, on les gomme avant l'analyse
    # Mesuré au banc (lab.py track, 720 images) : gommer les icônes fait perdre la minimap après
    # un zoom (au zoom rapproché, des cases entières sont masquées), alors que sans gommage les
    # icônes ne gênent presque pas (1 image perdue). Désactivé ; gardé pour de futurs essais.
    USE_MASK = False

    def overlay_mask(self, shape, f=1.0):
        """Masque (255 = pixel utilisable, 0 = icône de l'overlay probable), à l'échelle f."""
        if not self.USE_MASK:
            return None
        st = self.shown if self.shown is not None else self.last
        if not st or not st.get("ok") or st["world"] not in self.cells or st["world"] not in self.proj:
            return None
        P, c = self.proj[st["world"]], self.cells[st["world"]]
        s, tx, ty = st["scale"], st["tx"], st["ty"]
        cw, ch = P["mapW"] * s, P["mapH"] * s
        cx = ((P["originX"] + (c[:, 0] + 0.5) * P["mapW"]) * s + tx) * f
        cy = ((P["originY"] + (c[:, 1] + 0.5) * P["mapH"]) * s + ty) * f
        H, W = shape[:2]
        sel = (cx > -40) & (cx < W + 40) & (cy > -40) & (cy < H + 40)
        if not sel.any():
            return None
        mask = np.full((H, W), 255, np.uint8)
        if cw >= 38:                          # grille d'icônes sur toute la map
            hx, hy = cw * 0.48 * f, ch * 0.48 * f
            for x, y in zip(cx[sel], cy[sel]):
                cv2.rectangle(mask, (int(x - hx), int(y - hy)), (int(x + hx), int(y + hy)), 0, -1)
        else:
            r = (min(14, ch * 0.5) + 3 if cw >= 14 else 6) * f
            for x, y in zip(cx[sel], cy[sel]):
                cv2.circle(mask, (int(x), int(y)), max(1, int(r)), 0, -1)
        return mask

    @staticmethod
    def clean(img, mask):
        """Remplace les pixels masqués par la moyenne de leurs voisins non masqués."""
        if mask is None:
            return img
        m = (mask > 0).astype(np.float32)
        f = img.astype(np.float32)
        num = cv2.blur(f * m, (15, 15))
        den = cv2.blur(m, (15, 15))
        fill = np.where(den > 0.05, num / np.maximum(den, 1e-3), f)
        return np.where(m > 0, f, fill).astype(np.uint8)

    def detect(self, bgr):
        t0 = time.perf_counter()
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY) if bgr.ndim == 3 else bgr
        self._mask = self.overlay_mask(gray.shape)
        res = None
        if self.last:
            res = self._try(gray, self.last, tracking=True)
        if res is None:
            # recherche complète : les icônes affichées sont toujours à l'écran, on garde le masque
            res = self._try(gray, None, tracking=False)
        # cadre stable : on garde l'ancien s'il ne diffère que de quelques px (évite le scintillement)
        if res and self.last and res["world"] == self.last["world"]:
            a, b = res["rect"], self.last["rect"]
            ax1, ay1, bx1, by1 = a[0] + a[2], a[1] + a[3], b[0] + b[2], b[1] + b[3]
            if max(abs(a[0] - b[0]), abs(a[1] - b[1]), abs(ax1 - bx1), abs(ay1 - by1)) <= 8:
                res["rect"] = list(b)
        self.last = res
        if res:
            self.last_world = res["world"]
        out = res.copy() if res else {"ok": False, "reason": "no-minimap"}
        out["ms"] = round((time.perf_counter() - t0) * 1000)
        return out

    def step(self, bgr):
        """Suivi image par image, pour le mode continu.

        - image inchangée autour de la minimap : on renvoie l'état précédent (~2 ms) ;
        - image qui bouge : translation par corrélation de phase avec l'image précédente
          (~5 ms), appliquée tout de suite ;
        - mouvement terminé, ou changement non expliqué par une translation (zoom,
          redimensionnement) : recalage complet sur la carte (SIFT + cadre).
        """
        t0 = time.perf_counter()
        now = self.clock()
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY) if bgr.ndim == 3 else bgr
        small = cv2.resize(gray, (gray.shape[1] // 2, gray.shape[0] // 2), interpolation=cv2.INTER_AREA)
        small = self.clean(small, self.overlay_mask(small.shape, 0.5))   # sans les icônes de l'overlay
        prev, self.prev_small = getattr(self, "prev_small", None), small
        st = self.last

        def full(force=False):
            # recalage complet (SIFT, ~200 ms sur plusieurs cœurs) : en jeu, les petites animations
            # de la minimap en déclencheraient plusieurs par seconde. Tant qu'ils ne changent rien,
            # on les espace (0,3 s, puis ×2 jusqu'à 2 s) ; un grand changement (zoom) passe toujours.
            if not force and now - getattr(self, "full_at", -9) < getattr(self, "full_gap", 0.0):
                out = st.copy() if st else {"ok": False, "reason": "no-minimap"}
                out["ms"] = round((time.perf_counter() - t0) * 1000)
                return out
            self.moving = False
            before = self.last
            r = self.detect(bgr)
            self.full_at = now
            same = (before and self.last and before["world"] == self.last["world"]
                    and abs(before["scale"] / self.last["scale"] - 1) < 1e-3
                    and abs(before["tx"] - self.last["tx"]) < 3 and abs(before["ty"] - self.last["ty"]) < 3)
            # (le cadre n'entre pas en compte : sur la grande carte il varie d'une analyse à l'autre)
            if same:                                 # rien de nouveau : on espace les recalages
                self.full_gap = min(2.0, max(0.3, getattr(self, "full_gap", 0.3)) * 2)
            else:
                self.full_gap = 0.0
            self.key = (small, dict(self.last)) if self.last else None
            return r

        if prev is None or prev.shape != small.shape:
            self.moved_at = 0.0
            return full(force=True)
        if st is None:
            # minimap introuvable : une recherche ratée parcourt tous les mondes (~2,5 s de calcul).
            # On ne réessaie que si l'écran a changé depuis l'échec, avec un délai qui double à chaque
            # échec (0,5 s, 1 s, 2 s, puis 3 s) ; écran inchangé : toutes les 8 s seulement.
            thumb = cv2.resize(small, (96, 50), interpolation=cv2.INTER_AREA)
            ft, since = getattr(self, "fail_thumb", None), now - getattr(self, "full_at", -99)
            same_screen = ft is not None and float(cv2.absdiff(ft, thumb).mean()) < 4
            wait = min(3.0, 0.5 * 2 ** max(0, getattr(self, "fails", 0) - 1)) if ft is not None else 0.0
            if since < wait or (same_screen and since < 8):
                return {"ok": False, "reason": "no-minimap", "ms": round((time.perf_counter() - t0) * 1000)}
            # tous les mondes une fois sur quatre ; sinon le dernier monde vu et le Monde des Douze
            fails = getattr(self, "fails", 0)
            lw = getattr(self, "last_world", None)
            self._only = None if fails % 4 == 0 else list(dict.fromkeys(w for w in (lw, 1) if w in self.worlds))
            try:
                r = full(force=True)
            finally:
                self._only = None
            if self.last:
                self.fail_thumb, self.fails = None, 0
            else:
                self.fail_thumb, self.fails = thumb, getattr(self, "fails", 0) + 1
            return r

        x, y, w, h = [v // 2 for v in st["rect"]]
        H, W = small.shape
        m = max(8, int(0.25 * max(w, h)))                      # marge : redimensionnement du cadre
        ex0, ey0, ex1, ey1 = max(0, x - m), max(0, y - m), min(W, x + w + m), min(H, y + h + m)
        diff = cv2.absdiff(prev[ey0:ey1, ex0:ex1], small[ey0:ey1, ex0:ex1])
        changed = float((diff > 18).mean())

        def keep():
            # petit changement (curseur, animation, infobulle) : l'état reste valable ; après un
            # mouvement, un recalage précis une fois l'image calmée corrige la dérive et le cadre
            if getattr(self, "moving", False) and now - self.moved_at > 0.25:
                return full(force=True)                        # fin de mouvement : recalage tout de suite
            out = st.copy()
            out["ms"] = round((time.perf_counter() - t0) * 1000)
            return out

        if changed < 0.004:
            return keep()
        if self.key is None or self.key[0].shape != small.shape:
            self.key = (prev, dict(st))
        # translation depuis l'image de référence (et non depuis la précédente : pas de dérive)
        kimg, kst = self.key
        kx, ky, kw, kh = [v // 2 for v in kst["rect"]]
        a = kimg[ky:ky + kh, kx:kx + kw].astype(np.float32)
        b = small[ky:ky + kh, kx:kx + kw].astype(np.float32)
        if a.shape[0] <= 16 or a.shape[1] <= 16 or a.shape != b.shape:
            return full(force=True)
        if getattr(self, "_win_shape", None) != a.shape:
            self._win = cv2.createHanningWindow((a.shape[1], a.shape[0]), cv2.CV_32F)
            self._win_shape = a.shape
        (dx, dy), resp = cv2.phaseCorrelate(a, b, self._win)
        ok, before = self._shift_ok(a, b, dx, dy)
        if ok and resp > 0.1 and abs(dx) < kw / 2.5 and abs(dy) < kh / 2.5:
            st = dict(kst)
            st["tx"] = kst["tx"] + 2 * dx
            st["ty"] = kst["ty"] + 2 * dy
            st["rect"] = self.last["rect"]
            st["tracking"] = "pan"
            self.last = st
            self.moving, self.moved_at = True, now
            if abs(dx) > kw / 5 or abs(dy) > kh / 5:          # recouvrement qui diminue : nouvelle référence
                self.key = (small, dict(st))
            out = st.copy()
            out["ms"] = round((time.perf_counter() - t0) * 1000)
            return out
        if before < 6 and abs(dx) < 1 and abs(dy) < 1:
            # intérieur presque inchangé : animation, ou bord du cadre qui bouge (redimensionnement)
            if changed > 0.02:                                 # assez pour être un redimensionnement
                self.moving, self.moved_at = True, now
            return keep()
        return full(force=True)                                # zoom ou changement de vue

    @staticmethod
    def _shift_ok(a, b, dx, dy):
        """La translation explique-t-elle vraiment le changement ? (écart résiduel nettement réduit)"""
        before_all = float(np.abs(a - b).mean())
        if abs(dx) < 0.5 and abs(dy) < 0.5:
            return False, before_all           # rien n'a glissé
        M = np.float32([[1, 0, dx], [0, 1, dy]])
        h, w = a.shape
        moved = cv2.warpAffine(a, M, (w, h), flags=cv2.INTER_LINEAR, borderValue=-1)
        mask = moved >= 0
        if mask.mean() < 0.5:
            return False, before_all
        before = np.abs(a - b)[mask].mean()
        after = np.abs(moved - b)[mask].mean()
        return bool(after < 0.65 * before and after < 14), before_all

    def _try(self, gray, prev, tracking):
        H, W = gray.shape
        # zone de recherche
        if tracking:
            x, y, w, h = prev["rect"]
            m = 0.3
            x0, y0 = max(0, int(x - w * m)), max(0, int(y - h * m))
            x1, y1 = min(W, int(x + w * (1 + m))), min(H, int(y + h * (1 + m)))
        else:
            x0, y0, x1, y1 = 0, 0, W, H
        roi = gray[y0:y1, x0:x1]
        if roi.size == 0:
            return None
        mask = getattr(self, "_mask", None)
        kps, desc = self.sift.detectAndCompute(roi, None if mask is None else mask[y0:y1, x0:x1])
        if desc is None or len(kps) < MIN_INLIERS:
            return None
        spts = np.array([k.pt for k in kps], np.float32) + (x0, y0)

        worlds = [prev["world"]] if tracking else (getattr(self, "_only", None) or self.order)
        best = None
        for wid in worlds:
            wd = self.worlds.get(wid)
            if wd is None:
                continue
            r = self._match(wd, spts, desc)
            if r and (best is None or r["inliers"] > best["inliers"]):
                best = r
                if r["inliers"] >= 60:
                    break
        if not best:
            return None
        rect = self._extent(gray, best)
        if rect is None:
            return None
        best["rect"] = rect
        best["ok"] = True
        best["tracking"] = tracking
        return best

    def _match(self, wd, spts, desc):
        pairs = wd.flann.knnMatch(desc, k=2)
        good = [p[0] for p in pairs if len(p) == 2 and p[0].distance < 0.75 * p[1].distance]
        if len(good) < MIN_INLIERS:
            return None
        src = np.float32([wd.pts[m.trainIdx] for m in good])     # carte
        dst = np.float32([spts[m.queryIdx] for m in good])       # écran
        M, inl = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC,
                                             ransacReprojThreshold=4.0, maxIters=4000, confidence=0.995)
        if M is None:
            return None
        n = int(inl.sum())
        a, b = M[0, 0], M[1, 0]
        scale, rot = math.hypot(a, b), math.degrees(math.atan2(b, a))
        if n < MIN_INLIERS or abs(rot) > 3 or not 0.03 < scale < 6:
            return None
        inl_pts = dst[inl.ravel() == 1]
        return {"world": wd.id, "inliers": n, "scale": float(scale),
                "tx": float(M[0, 2]), "ty": float(M[1, 2]),
                "_inl": inl_pts}

    def _extent(self, gray, r):
        """Rectangle de la minimap : plus grande zone de blocs où capture et carte projetée concordent."""
        wd = self.worlds[r["world"]]
        H, W = gray.shape
        s, tx, ty = r["scale"], r["tx"], r["ty"]
        # carte de référence (échelle ref_scale) -> écran : écran = s/ref * ref + t
        k = s / wd.ref_scale
        M = np.float32([[k, 0, tx], [0, k, ty]])
        warped = cv2.warpAffine(wd.gray(), M, (W, H), flags=cv2.INTER_AREA, borderValue=0)
        valid = cv2.warpAffine(np.full(wd.gray().shape, 255, np.uint8), M, (W, H), flags=cv2.INTER_NEAREST, borderValue=0)

        a = cv2.GaussianBlur(gray, (3, 3), 0).astype(np.float32)
        b = cv2.GaussianBlur(warped, (3, 3), 0).astype(np.float32)

        # 1) cœur : boîte des points retenus par RANSAC (ils sont tous dans la minimap)
        inl = r.pop("_inl")
        x0, y0 = np.percentile(inl, 2, axis=0).astype(int)
        x1, y1 = np.percentile(inl, 98, axis=0).astype(int) + 1
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
        self.debug_core = [int(x0), int(y0), int(x1), int(y1)]
        if x1 - x0 < 20 or y1 - y0 < 20:
            return None

        # 2) bords : recalage de luminosité (écran ~ alpha * carte + beta) sur le cœur, puis
        #    concordance locale pixel par pixel (fenêtre 9x9) :
        #    zone texturée -> corrélation ; zone unie -> luminosité recalée proche
        sel = (slice(y0, y1), slice(x0, x1))
        pa, pb = a[sel].ravel()[::7], b[sel].ravel()[::7]
        alpha, beta = np.polyfit(pb, pa, 1) if pb.std() > 1 else (1.0, float(pa.mean() - pb.mean()))
        bn = alpha * b + beta
        k = (9, 9)
        mu_a, mu_b = cv2.boxFilter(a, -1, k), cv2.boxFilter(bn, -1, k)
        va = np.maximum(cv2.boxFilter(a * a, -1, k) - mu_a ** 2, 0)
        vb = np.maximum(cv2.boxFilter(bn * bn, -1, k) - mu_b ** 2, 0)
        cov = cv2.boxFilter(a * bn, -1, k) - mu_a * mu_b
        sa_, sb_ = np.sqrt(va), np.sqrt(vb)
        ncc_px = cov / (sa_ * sb_ + 1e-6)
        tex = (sa_ > 5) & (sb_ > 5)
        flat = (sa_ < 5) & (sb_ < 5)
        ok = ((tex & (ncc_px > 0.5)) | (flat & (np.abs(mu_a - mu_b) < 14))) & (valid > 0)
        gx = np.abs(cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3))
        gy = np.abs(cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3))
        self.debug_ok = ok
        return self._grow([x0, y0, x1, y1], ok, gx, gy, W, H)

    @staticmethod
    def _grow(box, ok, gx, gy, W, H):
        """Repousse chaque côté du cœur tant que la colonne (ou ligne) concorde avec la carte,
        puis cale le bord sur une ligne nette proche (le cadre), s'il y en a une."""
        x0, y0, x1, y1 = box

        def profile(name, p):
            if name in ("left", "right"):
                return ok[y0:y1, p].mean(), gx[y0:y1, p]
            return ok[p, x0:x1].mean(), gy[p, x0:x1]

        def side(name):
            if name == "left":
                start, stop, step = x0, -1, -1
            elif name == "right":
                start, stop, step = x1 - 1, W, 1
            elif name == "top":
                start, stop, step = y0, -1, -1
            else:
                start, stop, step = y1 - 1, H, 1
            last, misses = start, 0
            for p in range(start, stop, step):
                frac, _ = profile(name, p)
                if frac >= 0.5:
                    last, misses = p, 0
                else:
                    misses += 1
                    if misses >= 5:
                        break
            # calage sur le cadre : ligne la plus nette à ±6 px
            best, best_score = last, 0.0
            for p in range(last - 6, last + 7):
                if 0 <= p < (W if name in ("left", "right") else H):
                    _, edge = profile(name, p)
                    s = float((edge > 40).mean())
                    if s > best_score:
                        best, best_score = p, s
            if best_score >= 0.5:
                # bord intérieur du cadre : un px vers l'intérieur de la ligne nette
                last = best + (1 if name in ("left", "top") else -1)
            return last

        def frame_line(name, lo, hi):
            """Première ligne droite nette (le cadre du panneau) en partant du cœur vers l'extérieur."""
            if name == "left":
                cand = range(x0, -1, -1)
            elif name == "right":
                cand = range(x1 - 1, W)
            elif name == "top":
                cand = range(y0, -1, -1)
            else:
                cand = range(y1 - 1, H)
            for p in cand:
                edge = gx[lo:hi, p] if name in ("left", "right") else gy[p, lo:hi]
                if edge.size and float((edge > 40).mean()) >= 0.8:
                    return p + (1 if name in ("left", "top") else -1)
            return None

        # 1) cadre du panneau : deux passes (la 2e avec l'étendue trouvée à la 1re)
        core = (x0, y0, x1, y1)
        fl = ft = fr = fb = None
        for _ in range(2):
            mx, my = (x1 - x0) // 10, (y1 - y0) // 10
            fl = frame_line("left", y0 + my, y1 - my)
            fr = frame_line("right", y0 + my, y1 - my)
            ft = frame_line("top", x0 + mx, x1 - mx)
            fb = frame_line("bottom", x0 + mx, x1 - mx)
            x0 = fl if fl is not None else x0
            x1 = fr + 1 if fr is not None else x1
            y0 = ft if ft is not None else y0
            y1 = fb + 1 if fb is not None else y1
        if None not in (fl, fr, ft, fb):
            if x1 - x0 < 40 or y1 - y0 < 40:
                return None
            return [int(x0), int(y0), int(x1 - x0), int(y1 - y0)]

        # 2) pas de cadre net de tous les côtés : extension par concordance avec la carte
        x0, y0, x1, y1 = core
        l = side("left") if fl is None else fl
        r_ = side("right") if fr is None else fr - 0
        t = side("top") if ft is None else ft
        b = side("bottom") if fb is None else fb
        x0, x1, y0, y1 = l, r_ + 1, t, b + 1
        if x1 - x0 < 40 or y1 - y0 < 40:
            return None
        return [int(x0), int(y0), int(x1 - x0), int(y1 - y0)]


# ---------------------------------------------------------------- fenêtre, capture, souris : voir osapi.py

dofus_window = osapi.game_window
Grabber = osapi.Grabber


class DragFollower:
    """Glissement de la carte à la souris : la carte suit le curseur, donc l'overlay aussi, sans
    attendre l'image suivante. Lecture passive de la position du curseur et de l'état du bouton
    gauche (GetCursorPos / GetAsyncKeyState), comme n'importe quel logiciel : aucun crochet, rien
    n'est envoyé au jeu.

    Le rapport carte/curseur est vérifié à chaque glissement (mesuré par l'image) : le suivi du
    curseur ne s'active qu'une fois confirmé, et se désactive s'il ne colle plus."""

    def __init__(self):
        self.drag = None          # glissement en cours
        self.k = 1.0              # déplacement de la carte / déplacement du curseur
        self.trust = 0            # nombre de glissements confirmés d'affilée
        self.pending = None       # glissement terminé, à vérifier après le recalage

    scale = 1.0                   # px de capture par unité d'écran (macOS Retina : 2)

    def cursor(self):
        x, y, down = osapi.cursor()
        return x * self.scale, y * self.scale, down

    def update(self, det, win):
        """Renvoie un état prédit pendant un glissement de confiance, sinon None."""
        cx, cy, down = self.cursor()
        st = det.last
        if not (win and st and st.get("ok")):
            self.drag = None
            return None
        wx, wy = win[2][0] * self.scale, win[2][1] * self.scale
        px, py = cx - wx, cy - wy                       # curseur en coordonnées client
        if down and self.drag is None:
            x, y, w, h = st["rect"]
            if win[3] and x + 4 <= px < x + w - 4 and y + 4 <= py < y + h - 4:
                self.drag = {"px": px, "py": py, "tx": st["tx"], "ty": st["ty"],
                             "scale": st["scale"], "world": st["world"], "bad": False,
                             "hist": [(time.perf_counter(), px, py)]}
        if self.drag is not None and down:
            h_ = self.drag["hist"]
            if h_[-1][1:] != (px, py):
                h_.append((time.perf_counter(), px, py))
                if len(h_) > 200:
                    del h_[:100]
        elif not down and self.drag is not None:
            d, self.drag = self.drag, None
            if abs(px - d["px"]) + abs(py - d["py"]) > 40:
                self.pending = (d, px, py, time.perf_counter())   # à vérifier quand l'image sera calée
        if (self.pending and time.perf_counter() - self.pending[3] > 0.4
                and not getattr(det, "moving", False) and st["world"] == self.pending[0]["world"]):
            d, ex, ey, _ = self.pending
            self.pending = None
            dc = np.hypot(ex - d["px"], ey - d["py"])
            dm = np.hypot(st["tx"] - d["tx"], st["ty"] - d["ty"])
            ratio = dm / dc if dc else 0.0
            if 0.8 < ratio < 1.25 and abs(st["scale"] / d["scale"] - 1) < 1e-3:
                self.k = 0.5 * self.k + 0.5 * ratio
                self.trust += 1
            else:
                self.trust = 0                          # la carte ne suit pas la souris ici
        d = self.drag
        if (d is None or d["bad"] or self.trust < 1 or st["world"] != d["world"]
                or abs(st["scale"] / d["scale"] - 1) > 1e-3):
            return None
        out = dict(st)
        out["tx"] = d["tx"] + self.k * (px - d["px"])
        out["ty"] = d["ty"] + self.k * (py - d["py"])
        out["tracking"] = "drag"
        return out

    def check(self, st):
        """Contrôle par l'image pendant un glissement : la carte vue à l'écran doit correspondre à
        une position récente du curseur (l'image a un peu de retard). Sinon on abandonne le suivi du
        curseur pour ce glissement et on retire la confiance (ex. : curseur bloqué par le jeu)."""
        d = self.drag
        if d is None or d["bad"] or not (st and st.get("ok")):
            return
        if st["world"] != d["world"] or abs(st["scale"] / d["scale"] - 1) > 1e-3:
            d["bad"] = True                         # zoom pendant le glissement
            return
        mx, my = st["tx"] - d["tx"], st["ty"] - d["ty"]
        now = time.perf_counter()
        recent = [(px, py) for t, px, py in d["hist"] if now - t < 0.25] or [d["hist"][-1][1:]]
        err = min(np.hypot(mx - self.k * (px - d["px"]), my - self.k * (py - d["py"])) for px, py in recent)
        if err > 10 + 0.1 * np.hypot(mx, my):
            d["bad"] = True
            self.trust = 0


def serve(interval):
    osapi.setup_process()
    cv2.setNumThreads(2)                             # laisse les autres cœurs au jeu
    det = Detector(load_worlds())
    grabber = Grabber()
    follower = DragFollower()
    # détection automatique des récoltes (infobulles) : nécessite les données du cache,
    # sinon la fonctionnalité est simplement désactivée
    try:
        _proj, _maps, _names = harvest.load_data()
        watcher = harvest.HarvestWatcher(_proj, _maps, _names) if _proj and _maps else None
        if watcher is None:
            harvest._log("watcher désactivé : données du cache illisibles")
    except Exception as e:
        watcher = None
        harvest._log("watcher désactivé : %r" % (e,))
    # dernière position connue : au démarrage, on cherche d'abord là (~0,2 s au lieu de 2-3 s)
    # dossier modifiable (les données embarquées sont en lecture seule)
    state_file = os.path.join(os.environ.get("MR_STATE") or g.CACHE, "last_state.json")

    def load_state():
        try:
            s = json.load(open(state_file))
            follower.k, follower.trust = s.pop("k", 1.0), min(1, s.pop("trust", 0))
            return dict(s, ok=True, tracking=False)
        except (OSError, ValueError):
            return None

    def save_state(st):
        try:
            keep = {k: st[k] for k in ("world", "scale", "tx", "ty", "rect", "inliers")}
            json.dump(dict(keep, k=follower.k, trust=follower.trust), open(state_file, "w"))
        except (OSError, KeyError):
            pass

    det.last = load_state()
    saved_at = 0.0
    tip_at = 0.0
    prev_down, click_at, click_pos, click_perf = False, 0.0, None, 0.0
    print(json.dumps({"ok": False, "reason": "ready", "worlds": sorted(det.worlds)}), flush=True)
    win, win_at, frame, frame_at, drag_sent, frame_win = None, 0.0, None, 0.0, None, None

    def emit(out):
        key = json.dumps({k: v for k, v in out.items() if k != "ms"})
        if key != getattr(serve, "_last", None) or time.perf_counter() - getattr(serve, "_sent", 0) > 1:
            serve._last, serve._sent = key, time.perf_counter()
            out["t"] = time.time() * 1000
            print(json.dumps(out), flush=True)

    while True:
        now = time.perf_counter()
        if now - win_at > 0.25:                      # la fenêtre ne bouge pas souvent
            win, win_at = dofus_window(), now
        # glissement à la souris : la position suit le curseur, sans attendre l'image
        pred = follower.update(det, win) if win else None
        if pred is not None:
            pos = (round(pred["tx"], 1), round(pred["ty"], 1))
            if pos != drag_sent:
                drag_sent = pos
                pred["window"], pred["focused"] = win[2], win[3]
                emit(pred)
        else:
            drag_sent = None
        if not win or win[2][2] < 100 or win[2][3] < 100:
            if frame is not None:                    # le jeu vient de disparaître : on repartira de la
                det.last = load_state()              # dernière position enregistrée
            frame = None
            out = {"ok": False, "reason": "no-window"}
            if win:
                out["window"], out["focused"] = win[2], win[3]
        else:
            hwnd, title, (x, y, w, h), focused = win
            shot = grabber.grab(x, y, w, h)
            if shot is not None and shot.shape[1] >= w and shot.shape[0] >= h:
                frame, frame_at, frame_win = shot, now, (w, h)
                follower.scale = shot.shape[1] / w        # 1 sous Windows, 2 sur écran Retina
            elif frame is None or frame_win != (w, h) or now - frame_at < 0.05:
                time.sleep(0.002)                    # pas de nouvelle image : on attend la suivante
                continue
            else:
                frame_at = now                       # écran figé : on repasse l'image pour finir le recalage
            out = det.step(frame)
            out["window"] = [x, y, w, h]
            out["focused"] = focused
            # position curseur + bouton gauche (lecture passive) à chaque image : un clic est
            # bref alors que l'observation d'infobulle est plus lente — on mémorise son
            # horodatage et sa position (repère image, comme le curseur passé à observe)
            cx, cy, down = follower.cursor()
            if down and not prev_down:
                click_at = time.time() * 1000
                click_pos = (cx - x * follower.scale, cy - y * follower.scale)
                click_perf = now
            prev_down = down
            # récoltes automatiques : infobulle de ressource près du curseur (~2,5 fois/s) ;
            # l'horodatage du dernier clic est transmis à chaque observation : le clic est
            # bref et fait souvent disparaître l'infobulle avant l'observation suivante.
            # Juste après un clic, rafale (~8 fois/s pendant 1,5 s) : une récolte cliquée
            # directement n'affiche l'infobulle que très brièvement.
            tip_gap = 0.12 if click_perf and now - click_perf < 1.5 else 0.4
            if watcher and follower.drag is None and out.get("ok") and focused and now - tip_at > tip_gap:
                tip_at = now
                ev = watcher.observe(frame, (cx - x * follower.scale, cy - y * follower.scale), out,
                                     click_ms=click_at or None, click_pos=click_pos)
                if ev:
                    print(json.dumps(ev), flush=True)
            # changement de map : ressources laissées sans récolte -> considérées déjà récoltées
            # (appelé même sans verrouillage : l'écran de chargement ne doit pas casser le suivi)
            # Pendant un drag, la position est curseur (non fiable pour map_at) : on passe
            # ok=False pour accumuler lost_ms sans calculer de fausse cellule. Au lâcher,
            # si la map a changé, lost_ms élevé confirme le changement plus vite.
            if watcher and focused:
                track_state = {**out, "ok": False} if follower.drag is not None else out
                for ev in watcher.track_map(track_state):
                    print(json.dumps(ev), flush=True)
            if out.get("ok") and out.get("tracking") != "pan" and now - saved_at > 5:
                save_state(out)                      # position confirmée par un recalage complet
                saved_at = now
            if follower.drag is not None:
                follower.check(det.last)
                if follower.trust >= 1 and not follower.drag["bad"] and out.get("ok"):
                    continue                         # glissement confirmé par l'image : le curseur fait foi
        # n'envoie que ce qui change (l'overlay redessine à chaque message)
        emit(out)
        # jeu en arrière-plan ou fermé : on ralentit pour ne pas consommer de processeur
        if not (win and win[3]):
            time.sleep(0.3)
        elif follower.drag is None and not getattr(det, "moving", False):
            time.sleep(0.03)                         # rien ne bouge : ~25 analyses/s suffisent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--image")
    ap.add_argument("--serve", action="store_true")
    ap.add_argument("--interval", type=float, default=0.25)
    a = ap.parse_args()
    if a.build:
        build_features()
    elif a.image:
        det = Detector(load_worlds())
        img = cv2.imread(a.image)
        print(json.dumps(det.detect(img)))
    elif a.serve:
        serve(a.interval)
    else:
        ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
