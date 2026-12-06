"""Passage case de la grille -> point de l'écran, commun à tous les combats.

Toutes les cartes de Dofus sont en iso : une case (r, c) a son centre en
    écran = O + c * U + r * V
avec U le pas d'une colonne (vers le bas-droite) et V le pas d'une ligne (vers le bas-gauche).
Idéalement U = (s, s/2) et V = (-s, s/2), où 2s est la largeur d'une case.
"""
from dataclasses import dataclass


@dataclass
class IsoMap:
    ox: float
    oy: float
    ux: float
    uy: float
    vx: float
    vy: float

    def cell_xy(self, r, c):
        return self.ox + c * self.ux + r * self.vx, self.oy + c * self.uy + r * self.vy

    @property
    def tile_w(self):
        return abs(self.ux - self.vx)

    @property
    def tile_h(self):
        return abs(self.uy + self.vy)

    def cell_at(self, x, y):
        """Case (r, c) sous un point écran (arrondie au plus proche centre)."""
        det = self.ux * self.vy - self.uy * self.vx
        if abs(det) < 1e-9:
            return None
        dx, dy = x - self.ox, y - self.oy
        c = (dx * self.vy - dy * self.vx) / det
        r = (self.ux * dy - self.uy * dx) / det
        return int(round(r)), int(round(c))

    def inside(self, r, c, x, y, k=1.0):
        """Le point (x, y) est-il dans le losange de la case (r, c) ?"""
        cx, cy = self.cell_xy(r, c)
        return abs(x - cx) / (self.tile_w / 2) + abs(y - cy) / (self.tile_h / 2) <= k

    def to_dict(self):
        return dict(ox=self.ox, oy=self.oy, ux=self.ux, uy=self.uy, vx=self.vx, vy=self.vy)

    @staticmethod
    def from_dict(d):
        return IsoMap(**{k: float(d[k]) for k in ("ox", "oy", "ux", "uy", "vx", "vy")})

    @staticmethod
    def from_two_cells(cell1, pt1, cell2, pt2):
        """Calibration à la main : 2 cases connues et leurs points à l'écran (iso 2:1 supposé)."""
        (r1, c1), (r2, c2) = cell1, cell2
        dd = (c2 - r2) - (c1 - r1)          # écart en demi-largeurs
        dk = (c2 + r2) - (c1 + r1)          # écart en demi-hauteurs
        dx, dy = pt2[0] - pt1[0], pt2[1] - pt1[1]
        # écran : x = s * (c - r), y = s/2 * (c + r) ; on cherche s au sens des moindres carrés
        num = dx * dd + dy * dk / 2
        den = dd * dd + (dk / 2) ** 2
        if den == 0:
            raise ValueError("les deux cases doivent être différentes")
        s = num / den
        ux, uy, vx, vy = s, s / 2, -s, s / 2
        ox = pt1[0] - (c1 * ux + r1 * vx)
        oy = pt1[1] - (c1 * uy + r1 * vy)
        return IsoMap(ox, oy, ux, uy, vx, vy)

    @staticmethod
    def from_corners(top, right, bottom, left, n):
        """Grille n x n dont on connaît le centre des 4 cases des coins : (0,0) en haut, (0,n-1) à droite,
        (n-1,n-1) en bas, (n-1,0) à gauche."""
        k = 2.0 * (n - 1)
        ux = ((right[0] - top[0]) + (bottom[0] - left[0])) / k
        uy = ((right[1] - top[1]) + (bottom[1] - left[1])) / k
        vx = ((left[0] - top[0]) + (bottom[0] - right[0])) / k
        vy = ((left[1] - top[1]) + (bottom[1] - right[1])) / k
        return IsoMap(top[0], top[1], ux, uy, vx, vy)

