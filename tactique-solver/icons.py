"""Icônes : images peintes de assets/ui/app quand elles existent, sinon dessins en traits simples (carré de 24 x 24).
Aucune image du jeu."""
import sys
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

INK = "#10181c"
# clé : couleur de la pastille
TILE = {"astral": "#6fd3ff", "double": "#b79cff", "immo": "#ffb45e", "bond": "#6fd3ff", "walk": "#d9e2d0",
        "run": "#8dffb0", "push": "#ffb055", "calm": "#8fd0e8", "T": "#35c4c0", "V": "#5fd05f", "J": "#f2cf3a",
        "R": "#f2705f", "pass": "#e9e2cf", "read": "#e9e2cf", "stay": "#d9e2d0", "win": "#8dffb0",
        "shield": "#ffb45e", "sense": "#b9e08a", "cross": "#b79cff", "reveal": "#6fd3ff", "swap": "#b79cff", "arrow": "#6fd3ff",
        "air": "#9ff0c8", "fire": "#ff8a3c", "water": "#5db4ff", "earth": "#d19a5c",
        "cyanog": "#6fd3ff", "goemus": "#9fb8ff", "kelpe": "#8dffb0", "norie": "#ff8a3c", "verak": "#ffb45e", "recall": "#d9e2d0",
        "boost": "#f2cf3a", "weaken": "#f2705f", "clock": "#b79cff", "tear": "#5db4ff", "vib": "#f2705f", "recip": "#b79cff"}
ARROWS = {"bas-droite": "↘", "haut-gauche": "↖", "bas-gauche": "↙", "haut-droite": "↗",
          "bas": "↓", "haut": "↑", "droite": "→", "gauche": "←"}

VEC = {"↘": (1, 0.5), "↖": (-1, -0.5), "↙": (-1, 0.5), "↗": (1, -0.5), "↓": (0, 1), "↑": (0, -1), "→": (1, 0), "←": (-1, 0)}


def arrow(p, ch, x, y, size, col):
    """Flèche dans l'axe des cases à l'écran, centrée en (x, y)."""
    dx, dy = VEC[ch]
    n = (dx * dx + dy * dy) ** 0.5
    ux, uy, k = dx / n, dy / n, size / 2
    p.setPen(QPen(QColor(col), max(1.6, size / 8), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    tip = (x + ux * k, y + uy * k)
    _line(p, (x - ux * k, y - uy * k), tip)
    h = k * 0.8
    _line(p, (tip[0] - ux * h - uy * h, tip[1] - uy * h + ux * h), tip, (tip[0] - ux * h + uy * h, tip[1] - uy * h - ux * h))


def _line(p, *pts):
    p.drawPolyline(QPolygonF([QPointF(x, y) for x, y in pts]))


def _fill(p, *pts):
    p.setBrush(QColor(INK))
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in pts]))
    p.setBrush(Qt.BrushStyle.NoBrush)


def _arc(p, x0, y0, x1, y1, h):
    path = QPainterPath(QPointF(x0, y0))
    path.quadTo(QPointF((x0 + x1) / 2, y0 - h), QPointF(x1, y1))
    p.drawPath(path)


def _bond(p):
    _arc(p, 5, 17, 18, 14, 18)
    _line(p, (13, 13), (18, 15), (20, 9))
    _line(p, (4, 20), (8, 20))


def _double(p):
    _arc(p, 3, 17, 11, 17, 14)
    _arc(p, 11, 17, 19, 15, 14)
    _line(p, (15, 13), (19, 16), (21, 11))


def _immo(p):
    p.drawEllipse(QPointF(12, 12), 3, 3)
    for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        x, y = 12 + 8 * sx, 12 + 8 * sy
        _line(p, (x, y), (12 + 4.5 * sx, 12 + 4.5 * sy))
        _line(p, (12 + 4.5 * sx, 12 + 7.5 * sy), (12 + 4.5 * sx, 12 + 4.5 * sy), (12 + 7.5 * sx, 12 + 4.5 * sy))


def _walk(p):
    _line(p, (4, 12), (19, 12))
    _line(p, (13, 6), (19, 12), (13, 18))


def _run(p):
    _line(p, (5, 6), (11, 12), (5, 18))
    _line(p, (12, 6), (18, 12), (12, 18))


def _push(p):
    p.drawRect(QRectF(12.5, 7, 8, 10))
    _line(p, (3, 12), (10, 12))
    _line(p, (7, 8.5), (10.5, 12), (7, 15.5))


def _calm(p):
    for y in (8, 12, 16):
        path = QPainterPath(QPointF(4, y))
        path.cubicTo(QPointF(8, y - 5), QPointF(8, y + 5), QPointF(12, y))
        path.cubicTo(QPointF(16, y - 5), QPointF(16, y + 5), QPointF(20, y))
        p.drawPath(path)


def _pillar(p, x):
    _fill(p, (x - 2, 5), (x + 2, 5), (x + 2, 19), (x - 2, 19))


def _mirror(p):
    _pillar(p, 12)
    _line(p, (9, 12), (3, 12))
    _line(p, (15, 12), (21, 12))
    _line(p, (18, 9), (21, 12), (18, 15))
    p.drawEllipse(QPointF(4.5, 12), 1.5, 1.5)


def _repel(p):
    _pillar(p, 5)
    _line(p, (9, 12), (20, 12))
    _line(p, (16, 8), (20, 12), (16, 16))


def _pull(p):
    _pillar(p, 19)
    _line(p, (4, 12), (15, 12))
    _line(p, (11, 8), (15, 12), (11, 16))


def _pass(p):
    _line(p, (6, 4), (18, 4))
    _line(p, (6, 20), (18, 20))
    _line(p, (7, 4), (17, 20))
    _line(p, (17, 4), (7, 20))
    _fill(p, (8.5, 19), (15.5, 19), (12, 14))


def _read(p):
    path = QPainterPath(QPointF(3, 12))
    path.quadTo(QPointF(12, 2), QPointF(21, 12))
    path.quadTo(QPointF(12, 22), QPointF(3, 12))
    p.drawPath(path)
    p.setBrush(QColor(INK))
    p.drawEllipse(QPointF(12, 12), 2.5, 2.5)
    p.setBrush(Qt.BrushStyle.NoBrush)


def _stay(p):
    p.drawEllipse(QPointF(12, 12), 7, 7)
    p.setBrush(QColor(INK))
    p.drawEllipse(QPointF(12, 12), 2, 2)
    p.setBrush(Qt.BrushStyle.NoBrush)


def _win(p):
    _line(p, (5, 13), (10, 18), (20, 7))


def _shield(p):
    path = QPainterPath(QPointF(12, 3.5))
    path.lineTo(QPointF(19, 6))
    path.quadTo(QPointF(19, 16), QPointF(12, 20.5))
    path.quadTo(QPointF(5, 16), QPointF(5, 6))
    path.closeSubpath()
    p.drawPath(path)


def _sense(p):
    for x, y in ((12, 6.5), (5.5, 15), (18.5, 15)):
        _line(p, (x - 4, y), (x, y - 2.5), (x + 4, y), (x, y + 2.5), (x - 4, y))


def _cross(p):
    for x, y in ((12, 12), (12, 5.5), (12, 18.5), (5.5, 12), (18.5, 12)):
        p.drawRect(QRectF(x - 2.4, y - 2.4, 4.8, 4.8))


def _reveal(p):
    p.drawEllipse(QPointF(10.5, 10.5), 6, 6)
    _line(p, (15, 15), (20, 20))


def _swap(p):
    _line(p, (4, 8.5), (20, 8.5))
    _line(p, (15.5, 4), (20, 8.5))
    _line(p, (20, 15.5), (4, 15.5))
    _line(p, (8.5, 20), (4, 15.5))


def _arrow(p):
    _line(p, (4, 20), (20, 4))
    _line(p, (12.5, 4), (20, 4), (20, 11.5))
    _line(p, (4, 15), (4, 20), (9, 20))


def _air(p):
    for y, x in ((8, 17), (12, 21), (16, 14)):
        path = QPainterPath(QPointF(3, y))
        path.lineTo(x - 2, y)
        path.cubicTo(QPointF(x + 2, y), QPointF(x + 2, y - 5), QPointF(x - 2, y - 4))
        p.drawPath(path)


def _fire(p):
    path = QPainterPath(QPointF(13, 3))
    path.cubicTo(QPointF(14, 9), QPointF(20, 10), QPointF(18.5, 16))
    path.cubicTo(QPointF(17, 22), QPointF(7, 22), QPointF(5.5, 16))
    path.cubicTo(QPointF(5, 12), QPointF(8, 11), QPointF(8.5, 8))
    path.cubicTo(QPointF(10, 9), QPointF(10.5, 10), QPointF(10.5, 11.5))
    path.cubicTo(QPointF(13, 9), QPointF(13, 6), QPointF(13, 3))
    p.drawPath(path)


def _water(p):
    path = QPainterPath(QPointF(12, 3))
    path.cubicTo(QPointF(14, 8), QPointF(18.5, 11), QPointF(18.5, 15))
    path.cubicTo(QPointF(18.5, 23), QPointF(5.5, 23), QPointF(5.5, 15))
    path.cubicTo(QPointF(5.5, 11), QPointF(10, 8), QPointF(12, 3))
    p.drawPath(path)


def _earth(p):
    _line(p, (2.5, 19), (9, 7), (13, 14), (15.5, 10.5), (21.5, 19), (2.5, 19))


def _cyanog(p):
    p.drawEllipse(QPointF(12, 12), 4, 4)
    for a, b in (((12, 2.5), (12, 8)), ((12, 16), (12, 21.5)), ((2.5, 12), (8, 12)), ((16, 12), (21.5, 12))):
        _line(p, a, b)


def _goemus(p):
    for x, y in ((0, 9), (7.8, 4.5), (7.8, -4.5)):
        _line(p, (12 - x, 12 - y), (12 + x, 12 + y))


def _kelpe(p):
    _fill(p, (14, 2.5), (5, 13.5), (11, 13.5), (9.5, 21.5), (19, 10), (12.5, 10))


def _norie(p):
    p.setBrush(QColor(INK))
    p.drawEllipse(QPointF(10.5, 14), 6, 6)
    p.setBrush(Qt.BrushStyle.NoBrush)
    _arc(p, 14, 9, 19, 5, 3)
    _line(p, (19, 5), (21, 3))


def _recall(p):
    path = QPainterPath(QPointF(6, 18))
    path.lineTo(15, 18)
    path.cubicTo(QPointF(21.5, 18), QPointF(21.5, 8.5), QPointF(15, 8.5))
    path.lineTo(5, 8.5)
    p.drawPath(path)
    _line(p, (9, 4.5), (5, 8.5), (9, 12.5))


def _boost(p):
    _line(p, (5, 12), (12, 5), (19, 12))
    _line(p, (5, 19), (12, 12), (19, 19))


def _weaken(p):
    _line(p, (5, 5), (12, 12), (19, 5))
    _line(p, (5, 12), (12, 19), (19, 12))


def _clock(p):
    p.drawEllipse(QPointF(12, 12), 8.5, 8.5)
    _line(p, (12, 6.5), (12, 12), (16, 14))


DRAW = {"astral": _bond, "bond": _bond, "double": _double, "immo": _immo, "walk": _walk, "run": _run, "push": _push,
        "calm": _calm, "T": _walk, "V": _mirror, "J": _repel, "R": _pull, "pass": _pass, "read": _read, "stay": _stay,
        "win": _win, "shield": _shield, "sense": _sense, "cross": _cross, "reveal": _reveal, "swap": _swap, "arrow": _arrow,
        "air": _air, "fire": _fire, "water": _water, "earth": _earth, "cyanog": _cyanog, "goemus": _goemus,
        "kelpe": _kelpe, "norie": _norie, "verak": _shield, "recall": _recall, "boost": _boost, "weaken": _weaken, "clock": _clock,
        "tear": _water, "vib": _pull, "recip": _swap}


# Icône peinte (assets/ui/app/<nom>.png) ; les clés absentes gardent leur dessin vectoriel ci-dessus.
PNG = {"win": "gagne"}
# Actions : vraies icônes de l'interface du jeu (© Ankama, données publiques du jeu) posées sur une case, assets/ui/app/ui_<clé>.png.
# PM pour marcher, portée pour lire, « return » pour passer.
PNG.update({k: f"ui_{k}" for k in ("walk", "read", "pass")})
# Sorts des combats : vraies icônes du jeu (© Ankama, données publiques du jeu), assets/ui/app/sort_<clé>.png.
# Bolgrot : astral double immo ; Rainikrone : bond ; Crâ : swap arrow ; Jardin : vib (Vibration Paradoxale) recip ; Grougalorasalar : T V J R ;
# Minogolem : run push calm stay (Rester n'est pas un sort : icône de Stabilisation) ; Ocre d'ambre : shield sense reveal cross ;
# Vulbis : air fire water earth (Maître de l'Esprit Aérien, Incandescent, Aquatique, Tellurique) ; Furye : le reste.
PNG.update({k: f"sort_{k}" for k in ("astral", "double", "immo", "bond", "swap", "arrow", "recip", "vib", "T", "V", "J", "R", "run",
                                     "push", "calm", "stay", "shield", "sense", "reveal", "cross", "cyanog", "goemus", "kelpe",
                                     "norie", "verak", "recall", "boost", "weaken", "clock", "tear", "air", "fire", "water", "earth")})
ASSETS = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "assets" / "ui" / "app"
_PIX = {}


def pixmap(name):
    """Image peinte `name` (sans extension), ou None si le fichier manque."""
    if name not in _PIX:
        pm = QPixmap(str(ASSETS / f"{name}.png"))
        _PIX[name] = None if pm.isNull() else pm
    return _PIX[name]


def paint(p, name, rect, radius=None):
    """Dessine l'image peinte `name` dans `rect` (QRectF), coins arrondis. Renvoie False si elle manque."""
    pm = pixmap(name)
    if pm is None:
        return False
    p.save()
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    rr = rect.width() * 0.16 if radius is None else radius
    clip = QPainterPath()
    clip.addRoundedRect(rect, rr, rr)
    p.setClipPath(clip, Qt.ClipOperation.IntersectClip)
    p.drawPixmap(rect, pm, QRectF(pm.rect()))
    p.restore()
    return True


def draw(p, key, x, y, size):
    """Icône de côté `size` centrée en (x, y) : peinte si elle existe, sinon pastille colorée dessinée."""
    if key in PNG and paint(p, PNG[key], QRectF(x - size / 2, y - size / 2, size, size)):
        return
    p.save()
    p.translate(x - size / 2, y - size / 2)
    p.scale(size / 24, size / 24)
    p.setPen(QPen(QColor(INK), 1))
    p.setBrush(QColor(TILE[key]))
    p.drawRoundedRect(QRectF(0, 0, 24, 24), 6, 6)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(INK), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    DRAW[key](p)
    p.restore()
