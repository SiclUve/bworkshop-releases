"""Tactique Solver : assistant pour les combats tactiques de Dofus (un sélecteur, plusieurs combats).

Ne touche jamais au jeu : pas de clic, pas de touche envoyée, pas de lecture mémoire, pas de réseau. Il lit l'écran
(quand on demande de lire ou de vérifier le plateau), la position de la souris et les touches de raccourci.
"""
import json
import math
import os
import sys
import time
import traceback
from pathlib import Path

# numpy ne sert qu'à des calculs simples : un seul fil OpenBLAS (sinon ~500 Mo de mémoire réservée pour rien).
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np  # noqa: E402
from PyQt6.QtCore import QEvent, QObject, QPointF, QRectF, QSize, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import (QColor, QCursor, QFont, QFontMetricsF, QGuiApplication, QIcon, QImage, QLinearGradient, QPainter,
                         QPainterPath, QPen, QPolygonF, QRadialGradient)
from PyQt6.QtWidgets import (QAbstractSpinBox, QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
                             QFormLayout, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizeGrip,
                             QVBoxLayout, QWidget)

import calib
import hud
import i18n
import icons
from fights import base
from fights.ambre import Ambre
from fights.bolgrot import Bolgrot
from fights.cra import Cra
from fights.grougalorasalar import Grougalorasalar
from fights.jardin import Jardin
from fights.minogolem import Minogolem
from fights.rainikrone import Rainikrone
from fights.vulbis import Vulbis
from fights.furye import Furye
from geometry import IsoMap

APP = "Tactique Solver"
VERSION = "3.1.1-beta"
FIGHTS = (Bolgrot, Minogolem, Rainikrone, Grougalorasalar, Ambre, Jardin, Cra, Vulbis, Furye)

CONF_DIR = Path(os.environ.get("TS_CONF_DIR") or Path(os.environ.get("APPDATA", Path.home())) / "TactiqueSolver")
CONF_FILE = CONF_DIR / "config.json"
DEFAULT_CONF = {
    "screen": 0, "fight": "rainikrone",
    "geometry": {},              # calibration par combat
    "auto_follow": True,         # avance tout seul quand on clique la case visée
    "auto_verify": True,         # vérifie le plateau après chaque action (combats qui le permettent)
    "budget_s": 12, "groug_blocked": [], "jardin_walls": [],
    "hotkeys": {"read": "<f6>", "next": "<f7>", "prev": "<f5>", "verify": "<f9>", "toggle": "<f8>", "edit": "<f10>",
                "compact": "<f11>"},
    "panel_pos": None,
    "panel_size": None,
    "mode": "detail", "why": True,   # affichage sur le jeu
    "sound": False,                  # bip discret en fin de calcul long ou sur écart F9
    "dofus_focus": True,             # raccourcis et suivi actifs uniquement sur Dofus ou l'appli
    "lang": "fr",                    # langue de l'interface ("fr" ou "en")
    "hud_pos": {},                   # place de la bande, par écran (fractions : centre x, haut y)
}
ACCENT, PINK, INK, CREAM, WARN, OK = "#5ef0ff", "#ff7ad9", "#151311", "#f3f1ef", "#ff8a7a", "#8dffb0"
MARK = {  # bord, remplissage (r, g, b, alpha), épaisseur, pointillés, taille
    base.ME: ("#ffffff", (255, 255, 255, 40), 2.5, False, 0.9),
    base.TARGET: (ACCENT, (94, 240, 255, 90), 3.5, False, 1.0),
    base.LAND: (PINK, (255, 122, 217, 60), 2.5, False, 0.75),
    base.NEXT: ("#ff7ad9", (0, 0, 0, 0), 2.0, True, 0.65),
    base.DANGER: (WARN, (255, 80, 60, 70), 2.5, True, 0.8),
    base.INFO: ("#ffffff", (0, 0, 0, 0), 1.5, True, 0.8),
    base.FIRE: ("#ff8a2b", (255, 138, 43, 90), 2.0, False, 0.7),
    base.GLYPH: ("#c06ad8", (160, 80, 190, 90), 2.0, False, 0.7),
    base.WALL: ("#ffb055", (255, 176, 85, 80), 2.5, True, 0.8),
    base.GOAL: (OK, (141, 255, 176, 70), 2.5, False, 0.85),
    base.PILLAR: ("#ffffff", (0, 0, 0, 0), 2.0, False, 0.8),
    base.MEMO: ("#181614", (0, 0, 0, 0), 1.0, False, 0.5),
}
UI_BG0, UI_BG1, UI_BD, UI_HI, UI_BTN0, UI_BTN1 = "#1f1e1d", "#141312", "#3a3634", "#6b6460", "#3d3a38", "#2b2927"   # palette Dofus 3
THEMES = {
    # key: (badge, bg0, bg1, border, btn0, btn1, pri0, pri1, pri_bd, sub_col, step_col, accent, tile0, tile1)
    "bolgrot":         ("Dofus Turquoise · Extinction des feux",      UI_BG0, UI_BG1, UI_BD, UI_BTN0, UI_BTN1, "#158f96", "#0b5159", "#7cf7ff", "#6cebf2", "#6ef7ff", "#2de2eb", "#20393b", "#284649"),
    "minogolem":       ("Dofus Pourpre · Labyrinthe du Minotoror",    UI_BG0, UI_BG1, UI_BD, UI_BTN0, UI_BTN1, "#b5223e", "#691022", "#ff889f", "#f57890", "#ff829a", "#e63556", "#2b2522", "#362e2a"),
    "rainikrone":      ("Dofus Ivoire · Le bonheur est dans le spray", UI_BG0, UI_BG1, UI_BD, UI_BTN0, UI_BTN1, "#c74e8e", "#782452", "#fff4e0", "#f5e6cf", "#ffc4e4", "#f075b6", "#2e2a2e", "#383338"),
    "grougalorasalar": ("Dofus Ébène · Archipel des Écailles",        UI_BG0, UI_BG1, UI_BD, UI_BTN0, UI_BTN1, "#464b59", "#242730", "#dcdfe8", "#cfd4e0", "#e4e8f2", "#b8becf", "#3b3326", "#473d2e"),
    "ambre":           ("Dofus Ivoire · Le serment de l'ambre",       UI_BG0, UI_BG1, UI_BD, UI_BTN0, UI_BTN1, "#c4451c", "#70210a", "#ffb085", "#f59564", "#ffa070", "#eb5c28", "#38251e", "#452e25"),
    "jardin":          ("Dofus Tacheté · En ce jardin qui nous unit", UI_BG0, UI_BG1, UI_BD, UI_BTN0, UI_BTN1, "#4f5561", "#2a2d36", "#f7f1e3", "#ebe4d3", "#f7f1e3", "#e8e0cf", "#36342e", "#424039"),
    "cra":             ("Dofus Ivoire · Le destin de Kalisthe",       UI_BG0, UI_BG1, UI_BD, UI_BTN0, UI_BTN1, "#548224", "#2e4a10", "#b8eb6c", "#9ed656", "#ace364", "#7ec234", "#26301c", "#303b23"),
    "vulbis":          ("Dofus Vulbis · Le temps des secrets",       UI_BG0, UI_BG1, UI_BD, UI_BTN0, UI_BTN1, "#749c14", "#425c07", "#e0ff63", "#c9f23d", "#d6ff4f", "#b5e622", "#292d1c", "#333823"),
    "furye":           ("Dofus Turquoise · Une âme en colère",        UI_BG0, UI_BG1, UI_BD, UI_BTN0, UI_BTN1, "#1b6eb0", "#0d3c66", "#8cd2ff", "#6ec2ff", "#7ac8ff", "#38a3ff", "#302b22", "#3b352a"),
}


def make_qss(key="rainikrone"):
    _, bg0, bg1, bd, b0, b1, p0, p1, pbd, ttl, stp, acc, _t0, _t1 = THEMES.get(key, THEMES["rainikrone"])
    return f"""
QWidget {{ color: #efece6; font-family: "Segoe UI", sans-serif; font-size: 12px; }}
QLabel {{ background: transparent; }}
QLabel#title {{ font-size: 13px; font-weight: 800; color: #f4f1ea; letter-spacing: 1.1px; }}
QLabel#ver {{ font-size: 10px; font-weight: 700; color: #82807e; }}
QWidget#tray {{
    background: rgba(14, 12, 10, 175); border: 1px solid #312f2d;
    border-radius: 7px;
}}
QLabel#step {{ font-size: 13px; font-weight: 700; color: {stp}; }}
QLabel#muted {{ color: #a7a5a3; }}
QLabel#status {{
    color: {ttl}; font-size: 11.5px; font-weight: 600;
    background: rgba(13, 11, 9, 160); border: 1px solid #383634;
    border-radius: 5px; padding: 3px 8px;
}}
QLabel#hint {{ color: #949290; font-size: 11px; }}
QDialog {{ background: {bg1}; color: #efece6; border: 2px solid {bd}; }}
QPushButton {{
    padding: 5px 10px; border-radius: 6px; border: 1px solid {bd}; font-weight: 600;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {b0}, stop:1 {b1});
    color: #ebe8e1;
}}
QPushButton:hover {{ border-color: #747270; background: #363432; color: #ffffff; }}
QPushButton:pressed {{ background: #181614; }}
QPushButton#nav_next {{
    border: 1px solid {acc}; font-weight: 700; color: #ffffff;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {p0}, stop:1 {p1});
}}
QPushButton#nav_next:hover {{ border-color: {pbd}; background: {p0}; color: #ffffff; }}
QPushButton:checked {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {p0}, stop:1 {p1});
    border: 1.5px solid {pbd}; color: #ffffff; font-weight: 700;
}}
QPushButton:disabled {{ color: #5d5b59; border-color: #2a2826; background: rgba(20, 18, 16, 120); }}
QComboBox {{
    background: #12100e; border: 1px solid {bd}; border-radius: 5px;
    padding: 3px 20px 3px 7px; color: #f4f1ea; font-weight: 600; min-height: 22px; min-width: 36px;
}}
QSpinBox {{
    background: #12100e; border: 1px solid {bd}; border-radius: 5px;
    padding: 2px 3px 2px 6px; color: #f4f1ea; font-weight: 600; min-height: 22px; min-width: 38px;
}}
QComboBox:hover, QSpinBox:hover {{ border-color: #747270; }}
QComboBox::drop-down {{ border: none; width: 20px; background: transparent; }}
QComboBox::down-arrow {{ image: none; width: 0; height: 0; }}
QSpinBox::up-button, QSpinBox::down-button {{
    background: #201e1c; border-left: 1px solid #33312f; width: 17px;
}}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background: #363432; }}
QSpinBox::up-arrow, QSpinBox::down-arrow {{ image: none; width: 0; height: 0; }}
QComboBox QAbstractItemView {{
    background: #181614; border: 1px solid #4f4d4b; selection-background-color: {p1}; color: #f4f1ea;
    outline: none; padding: 2px;
}}
QCheckBox {{ spacing: 7px; color: #dfdcd5; }}
QCheckBox::indicator {{
    width: 15px; height: 15px; border: 1px solid #4a4846; border-radius: 4px; background: #12100e;
}}
QCheckBox::indicator:checked {{ background: {p0}; border-color: {pbd}; }}
QScrollBar:vertical {{ background: transparent; width: 5px; margin: 2px 0; }}
QScrollBar::handle:vertical {{ background: #4a4846; border-radius: 2px; min-height: 24px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QToolTip {{ background: #171513; color: #f4f1ea; border: 1px solid #5d5b59; padding: 5px 8px; border-radius: 4px; }}
"""


QSS = make_qss("rainikrone")


def log_error(text=None):
    try:
        CONF_DIR.mkdir(parents=True, exist_ok=True)
        with open(CONF_DIR / "erreurs.log", "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + (text or traceback.format_exc()) + "\n")
    except OSError:
        pass


def number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def pairs(v, kind=number):
    """Les couples de nombres valables d'une liste."""
    ok = isinstance(v, (list, tuple))
    return [list(x) for x in v if isinstance(x, (list, tuple)) and len(x) == 2 and all(map(kind, x))] if ok else []


def clean_conf(conf):
    """Un réglage illisible (fichier abîmé ou retouché) reprend sa valeur d'origine."""
    for k, v in DEFAULT_CONF.items():
        good = number(conf[k]) if k in ("screen", "budget_s") else v is None or type(conf[k]) is type(v)
        if not good:
            conf[k] = json.loads(json.dumps(v))
    conf["screen"] = int(conf["screen"])
    conf["budget_s"] = min(120, max(1, conf["budget_s"]))
    for k in ("groug_blocked", "jardin_walls"):
        conf[k] = pairs(conf[k], lambda x: type(x) is int)
    conf["panel_pos"] = next(iter(pairs([conf["panel_pos"]])), None)
    conf["panel_size"] = next(iter(pairs([conf["panel_size"]])), None)
    conf["hud_pos"] = {k: v for k, v in conf["hud_pos"].items() if pairs([v])}
    conf["geometry"] = {k: v for k, v in conf["geometry"].items() if isinstance(v, dict)}
    return conf


def load_conf():
    conf = json.loads(json.dumps(DEFAULT_CONF))
    try:
        saved = json.loads(CONF_FILE.read_text(encoding="utf-8"))
        for k, v in saved.items():
            if isinstance(conf.get(k), dict) and isinstance(v, dict):
                conf[k].update(v)
            elif k in conf:
                conf[k] = v
    except (OSError, ValueError, AttributeError):
        pass
    return clean_conf(conf)


def save_conf(conf):
    try:
        CONF_DIR.mkdir(parents=True, exist_ok=True)
        tmp = CONF_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(conf, indent=2), encoding="utf-8")
        tmp.replace(CONF_FILE)
    except OSError:
        pass


def diamond(cx, cy, w, h, k=1.0):
    return QPolygonF([QPointF(cx, cy - h / 2 * k), QPointF(cx + w / 2 * k, cy), QPointF(cx, cy + h / 2 * k),
                      QPointF(cx - w / 2 * k, cy)])


def draw_mark(p, m, x, y, tw, th, small=False):
    col, fill, width, dash, k = MARK[m.kind]
    p.setPen(QPen(QColor(col), width * (0.7 if small else 1),
                  Qt.PenStyle.DashLine if dash else Qt.PenStyle.SolidLine))
    p.setBrush(QColor(*fill))
    p.drawPolygon(diamond(x, y, tw, th, k))


class SolveThread(QThread):
    done = pyqtSignal(object)            # (étapes, message)
    note = pyqtSignal(str)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self):
        try:
            res = self.fn(self.note.emit)
        except Exception as exc:
            log_error()
            res = [], f"Erreur pendant le calcul ({exc}), détail dans erreurs.log"
        self.done.emit(res)


def dofus_focused():
    """Vrai si la fenêtre active est Dofus (processus Dofus.exe ou titre) ou l'assistant lui-même."""
    if os.environ.get("TS_TEST_IMAGE") or sys.platform != "win32":
        return True
    if QApplication.activeWindow() is not None:
        return True
    try:
        import ctypes
        u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
        hwnd = u32.GetForegroundWindow()
        if not hwnd:
            return False
        pid = ctypes.c_ulong(0)
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value:
            h = k32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
            if h:
                try:
                    sz = ctypes.c_ulong(512)
                    buf = ctypes.create_unicode_buffer(512)
                    if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(sz)):
                        exe = Path(buf.value).name.lower()
                        if "dofus" in exe or "ankama" in exe:
                            return True
                finally:
                    k32.CloseHandle(h)
        n = u32.GetWindowTextLengthW(hwnd)
        if n <= 0:
            return False
        buf = ctypes.create_unicode_buffer(n + 1)
        u32.GetWindowTextW(hwnd, buf, n + 1)
        title = buf.value.lower()
        return "dofus" in title or "ankama" in title
    except Exception:
        return True


class Hotkeys(QObject):
    fired = pyqtSignal(str)

    def __init__(self, mapping):
        super().__init__()
        self.listener = self.error = None
        try:
            from pynput import keyboard
            table = {}
            for name, combo in mapping.items():
                try:
                    keyboard.HotKey.parse(combo)
                except (ValueError, TypeError):
                    continue
                table[combo] = (lambda n=name: self.fired.emit(n))
            self.listener = keyboard.GlobalHotKeys(table)
            self.listener.start()
        except Exception as exc:
            self.error = str(exc) or exc.__class__.__name__

    def stop(self):
        if self.listener:
            self.listener.stop()


class MouseClicks(QObject):
    """Clics gauches n'importe où (pour suivre les actions jouées). Ne lit que le fait qu'on a cliqué."""
    clicked = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.listener = None
        try:
            from pynput import mouse

            def on_click(_x, _y, button, pressed):
                if pressed and button == mouse.Button.left:
                    self.clicked.emit()
            self.listener = mouse.Listener(on_click=on_click)
            self.listener.start()
        except Exception:
            self.listener = None

    def stop(self):
        if self.listener:
            self.listener.stop()


class Overlay(QWidget):
    """Fenêtre transparente plein écran au-dessus du jeu ; les clics passent au travers."""

    def __init__(self, ctl):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint |
                         Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput |
                         Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)      # macOS : reste visible quand le jeu a la main
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.ctl = ctl
        self.flash_until = 0.0
        self._spot = (None, (0.5, 0.02), [])

    def place(self, screen):
        self.setGeometry(screen.geometry().adjusted(0, 0, 0, -1))   # 1 px de moins : pas de plein écran exclusif

    def flash(self):
        """Montre la grille quelques secondes, pour voir qu'elle colle aux cases."""
        self.flash_until = time.time() + 2.5
        QTimer.singleShot(2600, self.update)
        self.update()

    def toast(self, msg, secs=1.4):
        """Petit message discret, dans la barre de titre du panneau (visible même replié ou en mode minimal).
        Rien n'est écrit sur l'écran du jeu en dehors de la carte et de la bande du tour."""
        self.ctl.panel.flash_title(msg, secs)

    def paintEvent(self, _e):
        try:
            self.draw(QPainter(self))
        except Exception:
            log_error()

    def draw(self, p):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.ctl.fight is None:
            return
        if self.ctl.fight.geo is not None:
            self.draw_cells(p)
        if self.ctl.current_step() is not None:
            hud.strip(p, self.ctl, (self.width(), self.height()), self.strip_pos(), self.ctl.detail(),
                      bool(self.ctl.conf["why"]))

    def strip_pos(self):
        """Place choisie par le joueur, sinon un endroit libre, fixe pour tout le plan."""
        ctl, geo = self.ctl, self.ctl.fight.geo
        fixed = ctl.conf["hud_pos"].get(str(ctl.screen_idx))
        if fixed:
            return fixed
        if geo is None:
            return 0.5, 0.02
        pan = ctl.panel.geometry().translated(-self.x(), -self.y())
        key = (id(ctl.steps), tuple(geo.to_dict().values()), self.width(), self.height(), pan.x(), pan.y())
        if self._spot[0] != key:
            k = 1.0 / ctl.ratio
            cells = {m.cell for s in ctl.steps for m in s.marks if m.kind in hud.SIMPLE}
            pts, soft = ([(x * k, y * k) for x, y in (geo.cell_xy(*c) for c in g)]
                         for g in (cells, ctl.fight.keep_clear()))
            blocks = [pan] if ctl.panel.isVisible() else self._spot[2]
            self._spot = (key, hud.free_spot((self.width(), self.height()), pts, soft, geo.tile_w * k, geo.tile_h * k, blocks), blocks)
        return self._spot[1]

    def draw_cells(self, p):
        ctl, f = self.ctl, self.ctl.fight
        geo = f.geo
        k = 1.0 / ctl.ratio
        tw, th = geo.tile_w * k, geo.tile_h * k

        def xy(cell):
            x, y = geo.cell_xy(*cell)
            return x * k, y * k

        if time.time() < self.flash_until:
            p.setPen(QPen(QColor(79, 216, 230, 150), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            for r in range(f.rows):
                for c in range(f.cols):
                    if f.playable(r, c):
                        p.drawPolygon(diamond(*xy((r, c)), tw, th, hud.INSET))
        step = ctl.current_step()
        r = min(15, max(8, th * 0.34))
        if ctl.step_idx == 0 or (step is not None and step.ask):
            for cell in f.doubtful():
                x, y = xy(cell)
                p.setPen(QPen(QColor("#ffffff"), 2 if step is None else 1.2, Qt.PenStyle.DotLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPolygon(diamond(x, y, tw, th, hud.INSET))
                if step is None:          # plan déjà calculé : on allège
                    hud.badge(p, x, y - th * 0.5 - r * 0.7, "?", "#ffffff", r)
        for cell in ctl.mismatch:
            x, y = xy(cell)
            p.setPen(QPen(QColor(WARN), 3))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPolygon(diamond(x, y, tw, th, hud.INSET))
            hud.badge(p, x, y - th * 0.5 - r * 0.7, "≠", WARN, r)
        if step is not None:
            hud.marks(p, step, xy, tw, th, ctl.detail())


class PlaceTool(QWidget):
    """Un clic choisit l'endroit de la bande du tour (Espace : placement automatique)."""
    finished = pyqtSignal(object)

    def __init__(self, ctl, screen):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint |
                         Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)      # macOS : reste visible quand le jeu a la main
        self.setGeometry(screen.geometry().adjusted(0, 0, 0, -1))      # mêmes coordonnées que la superposition
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.over = False

    def paintEvent(self, _e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0, 60))
        p.setPen(QColor(CREAM))
        p.setFont(hud.font(18))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, i18n.t("place_prompt"))

    def mousePressEvent(self, e):
        q = e.position()
        self.end([q.x() / self.width(), q.y() / self.height()])

    def end(self, res):
        if not self.over:
            self.over = True
            self.finished.emit(res)
            self.close()

    def closeEvent(self, _e):
        self.end(None)                   # Alt+F4 vaut Échap

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.end(None)
        elif e.key() == Qt.Key.Key_Space:
            self.end([])


class CalibrationTool(QWidget):
    """2 clics sur le jeu, puis la grille s'affiche : flèches pour la déplacer, + / - pour l'échelle, Entrée."""
    finished = pyqtSignal(object)

    def __init__(self, ctl, screen, rgb):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint |
                         Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)      # macOS : reste visible quand le jeu a la main
        self.setGeometry(screen.geometry())
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.ctl, self.rgb, self.pts, self.geo, self.msg = ctl, rgb, [], None, ""
        self.over = False

    def cells(self):
        f = self.ctl.fight
        return [(r, c) for r in range(f.rows) for c in range(f.cols) if f.playable(r, c)]

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(0, 0, 0, 50))
        k = 1.0 / self.ctl.ratio
        if self.geo is not None:
            p.setPen(QPen(QColor(ACCENT), 1.5))
            for c in self.cells():
                x, y = self.geo.cell_xy(*c)
                p.drawPolygon(diamond(x * k, y * k, self.geo.tile_w * k, self.geo.tile_h * k, 0.95))
            txt = i18n.t("calib_confirm")
        else:
            cal = i18n.fight_meta(self.ctl.fight.key, "calib", ())
            ref = cal[len(self.pts)] if len(self.pts) < len(cal) else self.ctl.fight.calib_refs[len(self.pts)][1]
            txt = i18n.t("calib_click", ref=ref)
        if self.msg:
            txt = self.msg + "\n" + txt
        p.setPen(QColor(CREAM))
        p.setFont(QFont("Segoe UI", 15, QFont.Weight.Bold))
        p.drawText(self.rect().adjusted(0, 40, 0, 0), Qt.AlignmentFlag.AlignHCenter, txt)
        p.setPen(QPen(QColor(ACCENT), 3))
        for x, y in self.pts:
            p.drawEllipse(QPointF(x * k, y * k), 8, 8)

    def mousePressEvent(self, e):
        if self.geo is not None:
            return
        q = e.position()
        self.pts.append((q.x() * self.ctl.ratio, q.y() * self.ctl.ratio))
        if len(self.pts) == 2:
            self.compute()
        self.update()

    def compute(self):
        (c1, _), (c2, _) = self.ctl.fight.calib_refs
        p1, p2 = self.pts
        self.msg = ""
        try:
            if c2 is None:
                geo = calib.from_free_cell(self.rgb, c1, p1, p2, self.cells()) if self.rgb is not None else None
                if geo is None:             # pas de damier visible : taille courante d'une case, à régler au clavier
                    geo = calib.make(*p1, self.width() * self.ctl.ratio / 29.0, *c1)
                    self.msg = "Damier du sol non reconnu : réglez la grille au clavier."
                elif self.ctl.fight.calib_fit:
                    geo, shift, _ = calib.fit_room(self.rgb, geo, self.cells())
                    if shift != (0, 0):
                        self.msg = ("Salle recalée d'après le sol : votre 1er clic n'était pas sur la case attendue. "
                                    "Contrôlez le contour.")
            else:
                geo = IsoMap.from_two_cells(c1, p1, c2, p2)
                if geo.tile_w < 12 or geo.ux <= 0:
                    raise ValueError
                if self.rgb is not None:
                    geo, _ = calib.refine(self.rgb, geo, self.cells(), anchor=c1)
            self.geo = geo
        except (ValueError, ZeroDivisionError):
            self.pts, self.geo, self.msg = [], None, "Clics incohérents, recommencez."

    def end(self, geo):
        if not self.over:
            self.over = True
            self.finished.emit(geo)
            self.close()

    def closeEvent(self, _e):
        self.end(None)                   # Alt+F4 vaut Échap

    def keyPressEvent(self, e):
        key, K = e.key(), Qt.Key
        if key == K.Key_Escape:
            self.end(None)
        elif key == K.Key_Backspace:
            self.pts, self.geo, self.msg = [], None, ""
        elif self.geo is not None:
            g = self.geo
            step = 5 if e.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1
            c1 = self.ctl.fight.calib_refs[0][0]
            if key in (K.Key_Return, K.Key_Enter):
                self.ctl._calib_click = g.cell_at(*self.pts[self.ctl.fight.calib_me])
                self.end(g)
                return
            x, y = g.cell_xy(*c1)
            s = g.tile_w / 2
            x += step * ((key == K.Key_Right) - (key == K.Key_Left))
            y += step * ((key == K.Key_Down) - (key == K.Key_Up))
            s *= 1 + 0.002 * step * ((key in (K.Key_Plus, K.Key_Equal)) - (key == K.Key_Minus))
            self.geo = calib.make(x, y, s, *c1)
        self.update()


class MiniBoard(QWidget):
    """Plateau tactique isométrique 2.5D sur socle de pierre ; un clic corrige une case."""
    edited = pyqtSignal(int, int, int)   # (r, c, sens)
    PAD_X, PAD_Y = 14.0, 12.0

    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Clic gauche / droit sur une case pour corriger l'état du plateau")

    def fit(self, max_w=440.0, max_h=174.0):
        f = self.ctl.fight
        self.setVisible(f.has_map)
        if not f.has_map:
            return
        cells = [(r, c) for r in range(f.rows) for c in range(f.cols) if f.playable(r, c)]
        self.u0 = min(c - r for r, c in cells) - 1
        self.v0 = min(c + r for r, c in cells) - 1
        nu = max(c - r for r, c in cells) - self.u0 + 2
        nv = max(c + r for r, c in cells) - self.v0 + 2
        avail_w = max(160.0, float(max_w) - 2 * self.PAD_X)
        avail_h = max(110.0, float(max_h) - 2 * self.PAD_Y - 3)
        self.hw = min(14.0, max(4.2, min(avail_w / nu, 2.0 * avail_h / nv)))
        self.setFixedSize(int(nu * self.hw + 2 * self.PAD_X), int(nv * self.hw / 2 + 2 * self.PAD_Y + 3))

    def cell_xy(self, cell):
        r, c = cell
        return self.PAD_X + (c - r - self.u0) * self.hw, self.PAD_Y + (c + r - self.v0) * self.hw / 2

    def cell_at(self, x, y):
        u = (x - self.PAD_X) / self.hw + self.u0
        v = (y - self.PAD_Y) / (self.hw / 2) + self.v0
        c, r = round((u + v) / 2), round((v - u) / 2)
        return (r, c) if self.ctl.fight.playable(r, c) else None

    def paintEvent(self, _e):
        try:
            self.draw(QPainter(self))
        except Exception:
            log_error()

    def draw(self, p):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        f, st = self.ctl.fight, self.ctl.current_step()
        if f is None or not f.has_map:
            return
        _, _bg0, bg1, bd, _b0, _b1, _p0, _p1, pbd, _ttl, _stp, acc, t0, t1 = THEMES.get(f.key, THEMES["rainikrone"])
        w, h = self.width(), self.height()
        well = QRectF(1.0, 1.0, w - 2.0, h - 2.0)
        # Socle d'arène anthracite sobre + halo discret du combat
        p.setPen(QPen(QColor(UI_BD), 1.0))
        p.setBrush(QColor(15, 13, 11, 208))
        p.drawRoundedRect(well, 8, 8)
        glow = QRadialGradient(w / 2, h / 2, max(w, h) * 0.52)
        ca = QColor(acc)
        ca.setAlpha(26)
        glow.setColorAt(0.0, ca)
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawRoundedRect(well.adjusted(1, 1, -1, -1), 7, 7)
        # Équerres d'angle sobres en métal brossé
        p.setPen(QPen(QColor(UI_HI), 1.25))
        L = 8.0
        for cx, cy, sx, sy in ((4.5, 4.5, 1, 1), (w - 4.5, 4.5, -1, 1), (4.5, h - 4.5, 1, -1), (w - 4.5, h - 4.5, -1, -1)):
            p.drawLine(QPointF(cx, cy), QPointF(cx + sx * L, cy))
            p.drawLine(QPointF(cx, cy), QPointF(cx, cy + sy * L))
        colors = st.board if st is not None and st.board else f.board_colors()
        tw, th = 2 * self.hw, self.hw
        doubt = set(f.doubtful()) if self.ctl.step_idx == 0 or (st is not None and st.ask) else set()
        cells = sorted(((r, c) for r in range(f.rows) for c in range(f.cols) if f.playable(r, c)),
                       key=lambda rc: (rc[0] + rc[1], rc[1] - rc[0]))
        slab = QColor(bg1).darker(145)
        edge = QColor(8, 6, 6, 215)
        lip = min(2.4, max(1.3, self.hw * 0.17))
        for r, c in cells:
            x, y = self.cell_xy((r, c))
            base_col = colors.get((r, c)) or (t0 if (r + c) & 1 == 0 else t1)
            # Tranche 2.5D sous la dalle
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(slab)
            p.drawPolygon(diamond(x, y + lip, tw, th, 0.95))
            # Dalle supérieure
            p.setBrush(QColor(base_col))
            p.setPen(QPen(edge, 0.9))
            p.drawPolygon(diamond(x, y, tw, th, 0.95))
            if (r, c) in doubt or (r, c) in self.ctl.mismatch:
                p.setPen(QPen(QColor(WARN if (r, c) in self.ctl.mismatch else "#ffffff"), 1.5, Qt.PenStyle.DotLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPolygon(diamond(x, y, tw, th, 0.75))
        for m in (st.marks if st is not None else f.board_marks()):
            x, y = self.cell_xy(m.cell)
            if m.kind == base.MEMO:
                continue                     # la couleur de la case suffit
            if m.kind == base.ME:
                p.setPen(QPen(QColor(INK), 1.3))
                p.setBrush(QColor("#ffffff"))
                p.drawEllipse(QPointF(x, y), self.hw * 0.34, self.hw * 0.34)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(ACCENT))
                p.drawEllipse(QPointF(x, y), self.hw * 0.16, self.hw * 0.16)
            else:
                draw_mark(p, m, x, y, tw, th, small=True)

    def mousePressEvent(self, e):
        cell = self.cell_at(e.position().x(), e.position().y())
        if cell is not None:
            self.edited.emit(*cell, -1 if e.button() == Qt.MouseButton.RightButton else 1)


def fmt_key(combo):
    """'<ctrl>+<f6>' -> 'Ctrl+F6' pour l'affichage dans l'interface."""
    parts = [p.strip().strip("<>") for p in str(combo).split("+") if p.strip()]
    return "+".join(p.upper() if len(p) <= 3 and p.lower().startswith("f") and p[1:].isdigit() else p.capitalize()
                    for p in parts) or str(combo)


HOTKEY_LABELS = (
    ("read", "Lire / calculer"),
    ("next", "Étape suivante"),
    ("prev", "Étape précédente"),
    ("toggle", "Afficher / cacher l'overlay"),
    ("edit", "Corriger sous la souris"),
    ("verify", "Vérifier l'écran"),
    ("compact", "Mode minimal (panneau)"),
)
HOTKEY_CHOICES = [f"<f{i}>" for i in range(1, 13)] + [f"<ctrl>+<f{i}>" for i in range(1, 13)] + [
    f"<alt>+<f{i}>" for i in range(1, 13)]


class HotkeysDialog(QDialog):
    def __init__(self, mapping, parent=None):
        super().__init__(parent, Qt.WindowType.WindowStaysOnTopHint)
        self.setWindowTitle(i18n.t("hk_title"))
        self.setMinimumWidth(340)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.combos = {}
        for key, _label in HOTKEY_LABELS:
            cb = QComboBox()
            cb.setEditable(True)
            for c in HOTKEY_CHOICES:
                cb.addItem(fmt_key(c), c)
            cur = mapping.get(key, DEFAULT_CONF["hotkeys"][key])
            idx = cb.findData(cur)
            if idx >= 0:
                cb.setCurrentIndex(idx)
            else:
                cb.setEditText(cur)
            self.combos[key] = cb
            form.addRow(i18n.t(f"hk_{key}"), cb)
        lay.addLayout(form)
        info = QLabel(i18n.t("hk_info"))
        info.setObjectName("muted")
        info.setWordWrap(True)
        lay.addWidget(info)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.RestoreDefaults |
                                QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.button(QDialogButtonBox.StandardButton.RestoreDefaults).setText(i18n.t("hk_default"))
        btns.button(QDialogButtonBox.StandardButton.Ok).setText(i18n.t("hk_save"))
        btns.button(QDialogButtonBox.StandardButton.Cancel).setText(i18n.t("hk_cancel"))
        btns.button(QDialogButtonBox.StandardButton.RestoreDefaults).clicked.connect(self._reset)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def _reset(self):
        for key, cb in self.combos.items():
            idx = cb.findData(DEFAULT_CONF["hotkeys"][key])
            if idx >= 0:
                cb.setCurrentIndex(idx)

    def result_map(self):
        out = {}
        for key, cb in self.combos.items():
            txt = cb.currentText().strip()
            idx = cb.findText(txt)
            out[key] = cb.itemData(idx) if idx >= 0 and cb.itemData(idx) else txt.lower()
        return out


class LegendDialog(QDialog):
    """Légende visuelle rapide des couleurs et raccourcis en jeu."""

    def __init__(self, hk, parent=None):
        super().__init__(parent, Qt.WindowType.WindowStaysOnTopHint)
        self.setWindowTitle(i18n.t("legend_title"))
        self.setMinimumWidth(360)
        lay = QVBoxLayout(self)
        k = lambda name: fmt_key(hk.get(name, DEFAULT_CONF["hotkeys"][name]))
        ttl = THEMES.get(getattr(getattr(parent, "box", None), "key", "rainikrone"), THEMES["rainikrone"])[9]
        html = (
            f"<h3 style='color:{ttl};margin:0 0 6px 0'>{i18n.t('legend_colors')}</h3>"
            f"<p style='margin:0 0 8px 0;line-height:1.45'>{i18n.t('legend_body')}</p>"
            f"<h3 style='color:{ttl};margin:4px 0 6px 0'>{i18n.t('legend_keys')}</h3>"
            f"<p style='margin:0;line-height:1.45'>"
            + i18n.t("legend_keys_body", read=k("read"), next=k("next"), prev=k("prev"),
                     toggle=k("toggle"), edit=k("edit"), verify=k("verify"), compact=k("compact"))
            + "</p>"
        )
        lbl = QLabel(html)
        lbl.setWordWrap(True)
        lay.addWidget(lbl)
        btn = QPushButton(i18n.t("close"))
        btn.clicked.connect(self.accept)
        lay.addWidget(btn)


class TutorialDialog(QDialog):
    """Tutoriel détaillé du combat actif (comment fonctionne le solveur, étapes et astuces)."""

    def __init__(self, fight_key, parent=None):
        super().__init__(parent, Qt.WindowType.WindowStaysOnTopHint)
        title = i18n.fight_meta(fight_key, "title", fight_key)
        sub = i18n.fight_meta(fight_key, "sub", "")
        self.setWindowTitle(i18n.t("tut_title", fight=title))
        self.setMinimumWidth(440)
        self.setMaximumHeight(620)
        lay = QVBoxLayout(self)
        lay.setSpacing(8)
        ttl = THEMES.get(fight_key, THEMES["rainikrone"])[9]
        overview, steps, tips = i18n.tutorial(fight_key)
        steps_html = "".join(f"<li style='margin-bottom:4px'>{s}</li>" for s in steps)
        tips_html = "".join(f"<li style='margin-bottom:4px'>{s}</li>" for s in tips)
        html = (
            f"<div style='font-size:15px;font-weight:700;color:#f7f5f0;margin-bottom:2px'>{title}</div>"
            f"<div style='font-size:11px;color:{ttl};margin-bottom:10px'>❖  {sub}</div>"
            f"<h3 style='color:{ttl};margin:4px 0 4px 0'>{i18n.t('tut_how')}</h3>"
            f"<p style='margin:0 0 10px 0;line-height:1.45;color:#e6e2da'>{overview}</p>"
            f"<h3 style='color:{ttl};margin:4px 0 4px 0'>{i18n.t('tut_steps')}</h3>"
            f"<ol style='margin:0 0 10px 0;padding-left:18px;line-height:1.45;color:#e6e2da'>{steps_html}</ol>"
            f"<h3 style='color:{ttl};margin:4px 0 4px 0'>{i18n.t('tut_tips')}</h3>"
            f"<ul style='margin:0 0 10px 0;padding-left:18px;line-height:1.45;color:#dfdcd5'>{tips_html}</ul>"
            f"<p style='margin:6px 0 0 0;font-size:11px;color:#949290'>{i18n.t('tut_note')}</p>"
        )
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        lbl = QLabel(html)
        lbl.setWordWrap(True)
        lbl.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        scroll.setWidget(lbl)
        lay.addWidget(scroll, 1)
        btn = QPushButton(i18n.t("close"))
        btn.clicked.connect(self.accept)
        lay.addWidget(btn)


def draw_emblem(p, key, cx, cy, r):
    """Blason vectoriel multicouche fidèle au Dofus et à la salle de chacun des 9 combats ([-10..10])."""
    _, _bg0, bg1, _bd, _b0, _b1, p0, p1, pbd, ttl, stp, acc, _t0, _t1 = THEMES.get(key, THEMES["rainikrone"])
    p.save()
    p.translate(cx, cy)
    s = r / 10.0
    p.scale(s, s)
    if key == "bolgrot":                     # Glyphe violet de Sufokia + flamme spectrale Turquoise
        p.setPen(QPen(QColor("#b86ce6"), 0.9))
        p.setBrush(QColor("#7a2ea3"))
        p.drawPolygon(diamond(0, 5.2, 12.0, 5.6, 1.0))
        flame = QPainterPath(QPointF(0, -8.8))
        flame.cubicTo(QPointF(6.4, -2.5), QPointF(6.0, 5.4), QPointF(0, 7.6))
        flame.cubicTo(QPointF(-6.0, 5.4), QPointF(-6.4, -2.5), QPointF(0, -8.8))
        p.setPen(QPen(QColor(pbd), 1.05))
        p.setBrush(QColor(acc))
        p.drawPath(flame)
        core = QPainterPath(QPointF(0, -3.0))
        core.cubicTo(QPointF(3.0, 0.8), QPointF(2.6, 4.8), QPointF(0, 5.8))
        core.cubicTo(QPointF(-2.6, 4.8), QPointF(-3.0, 0.8), QPointF(0, -3.0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#f6f4f2"))
        p.drawPath(core)
    elif key == "furye":                     # Vague de grès englouti + Larme bleue abyssale de Furye
        p.setPen(QPen(QColor("#cfb076"), 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        w1 = QPainterPath(QPointF(-7.2, 3.4))
        w1.quadTo(QPointF(-3.5, 7.8), QPointF(0, 5.6))
        w1.quadTo(QPointF(3.5, 7.8), QPointF(7.2, 3.4))
        p.drawPath(w1)
        tear = QPainterPath(QPointF(0, -8.2))
        tear.cubicTo(QPointF(4.8, -2.0), QPointF(4.4, 3.6), QPointF(0, 4.2))
        tear.cubicTo(QPointF(-4.4, 3.6), QPointF(-4.8, -2.0), QPointF(0, -8.2))
        p.setPen(QPen(QColor(pbd), 1.0))
        p.setBrush(QColor(acc))
        p.drawPath(tear)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#f1efed"))
        p.drawEllipse(QPointF(-1.0, -1.2), 1.3, 2.0)
    elif key == "minogolem":                 # Labyrinthe de bronze antique + cœur carmin Dofus Pourpre
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#dec078"), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
        maze = QPainterPath(QPointF(-7.0, -3.0))
        for x, y in ((-7.0, -7.0), (7.0, -7.0), (7.0, 7.0), (-7.0, 7.0), (-7.0, 2.5), (-3.2, 2.5)):
            maze.lineTo(QPointF(x, y))
        p.drawPath(maze)
        p.setPen(QPen(QColor(pbd), 1.05))
        p.setBrush(QColor(acc))
        p.drawPolygon(diamond(0, 0, 7.8, 7.8, 1.0))
    elif key == "rainikrone":                # Étoile nacrée Dofus Ivoire + 4 coins roses de Nimotopia
        star = QPolygonF([QPointF(0, -8.6), QPointF(2.1, -2.1), QPointF(8.6, 0), QPointF(2.1, 2.1),
                          QPointF(0, 8.6), QPointF(-2.1, 2.1), QPointF(-8.6, 0), QPointF(-2.1, -2.1)])
        p.setPen(QPen(QColor("#e8d8be"), 1.0))
        p.setBrush(QColor("#fff8eb"))
        p.drawPolygon(star)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(acc))
        for dx, dy in ((-4.8, -4.8), (4.8, -4.8), (4.8, 4.8), (-4.8, 4.8)):
            p.drawEllipse(QPointF(dx, dy), 1.75, 1.75)
    elif key == "grougalorasalar":           # Œil d'écailles d'argent & pupille d'obsidienne Dofus Ébène
        eye = QPainterPath(QPointF(-8.4, 0))
        eye.quadTo(QPointF(0, -6.8), QPointF(8.4, 0))
        eye.quadTo(QPointF(0, 6.8), QPointF(-8.4, 0))
        p.setPen(QPen(QColor("#ffffff"), 1.05))
        p.setBrush(QColor(acc))
        p.drawPath(eye)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#12100e"))
        p.drawPolygon(diamond(0, 0, 3.6, 9.2, 1.0))
        p.setBrush(QColor("#f5ecd8"))
        p.drawEllipse(QPointF(1.8, -1.6), 0.9, 0.9)
    elif key == "ambre":                     # Goutte rouge-ambre de Sidimote + glyphe vert de Prescience
        drop = QPainterPath(QPointF(0, -8.5))
        drop.cubicTo(QPointF(6.5, -1.2), QPointF(6.0, 6.5), QPointF(0, 8.2))
        drop.cubicTo(QPointF(-6.0, 6.5), QPointF(-6.5, -1.2), QPointF(0, -8.5))
        p.setPen(QPen(QColor(pbd), 1.1))
        p.setBrush(QColor(acc))
        p.drawPath(drop)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#ffd2b3"))
        p.drawPolygon(QPolygonF([QPointF(-0.8, -5.2), QPointF(-3.2, 0.8), QPointF(-0.8, 2.5), QPointF(0.4, -1.2)]))
        p.setPen(QPen(QColor("#d4ffad"), 0.8))
        p.setBrush(QColor("#78e640"))
        p.drawPolygon(diamond(2.5, 4.0, 4.8, 4.8, 1.0))
    elif key == "jardin":                    # Yin-Yang Noir d'encre & Ivoire (Dofus Tacheté, Pandala)
        r0 = QRectF(-7.6, -7.6, 15.2, 15.2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#f6f0e2"))
        p.drawPie(r0, 90 * 16, 180 * 16)
        p.setBrush(QColor("#181614"))
        p.drawPie(r0, -90 * 16, 180 * 16)
        p.setBrush(QColor("#f6f0e2"))
        p.drawEllipse(QPointF(0, -3.8), 3.8, 3.8)
        p.setBrush(QColor("#181614"))
        p.drawEllipse(QPointF(0, 3.8), 3.8, 3.8)
        p.drawEllipse(QPointF(0, -3.8), 1.25, 1.25)
        p.setBrush(QColor("#f6f0e2"))
        p.drawEllipse(QPointF(0, 3.8), 1.25, 1.25)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#dfd8c8"), 1.3))
        p.drawEllipse(r0)
    elif key == "cra":                       # Arc d'or + flèche vert mousse du Temple de Crâ
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#dfd098"), 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        bow = QPainterPath(QPointF(-6.8, -2.5))
        bow.quadTo(QPointF(3.2, -3.2), QPointF(2.5, 6.8))
        p.drawPath(bow)
        p.setPen(QPen(QColor(acc), 1.75, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(-6.5, 6.5), QPointF(6.2, -6.2))
        p.setPen(QPen(QColor(pbd), 1.0))
        p.setBrush(QColor(stp))
        p.drawPolygon(QPolygonF([QPointF(7.2, -7.2), QPointF(1.2, -5.8), QPointF(3.5, -3.5), QPointF(5.8, -1.2)]))
    else:                                    # Vulbis : véritable œuf Dofus Vulbis jaune-vert acide
        egg = QPainterPath(QPointF(0, -8.2))
        egg.cubicTo(QPointF(5.6, -6.2), QPointF(6.8, 2.2), QPointF(4.6, 6.4))
        egg.cubicTo(QPointF(2.6, 8.6), QPointF(-2.6, 8.6), QPointF(-4.6, 6.4))
        egg.cubicTo(QPointF(-6.8, 2.2), QPointF(-5.6, -6.2), QPointF(0, -8.2))
        eg = QLinearGradient(0, -8.0, 0, 8.2)
        eg.setColorAt(0.0, QColor("#dcff54"))
        eg.setColorAt(0.55, QColor(acc))
        eg.setColorAt(1.0, QColor(p0))
        p.setPen(QPen(QColor(pbd), 1.15))
        p.setBrush(eg)
        p.drawPath(egg)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#f5ffad"))
        p.drawEllipse(QPointF(-1.8, -2.8), 1.35, 2.4)
        p.setBrush(QColor(p1))
        for sx, sy, sr in ((2.0, -1.2, 1.1), (1.4, 3.2, 1.35), (-2.0, 3.6, 0.95)):
            p.drawEllipse(QPointF(sx, sy), sr, sr)
    p.restore()


class _ChevronOverlay(QWidget):
    """Chevrons vectoriels nets par-dessus la zone droite des QComboBox et QSpinBox."""

    def __init__(self, host, dual=False):
        super().__init__(host)
        self.host, self.dual = host, dual
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        host.installEventFilter(self)
        self._sync()

    def _sync(self):
        w = 17 if self.dual else 20
        self.setGeometry(max(0, self.host.width() - w - 1), 0, w, self.host.height())

    def eventFilter(self, obj, ev):
        if obj is self.host and ev.type() == QEvent.Type.Resize:
            self._sync()
        return False

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        col = QColor("#dfdcd5" if self.host.isEnabled() else "#5d5b59")
        p.setPen(QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        cx, h = self.width() / 2.0, self.height()
        if self.dual:
            cy1, cy2 = h * 0.29, h * 0.71
            p.drawPolyline(QPolygonF([QPointF(cx - 3.0, cy1 + 1.5), QPointF(cx, cy1 - 1.5), QPointF(cx + 3.0, cy1 + 1.5)]))
            p.drawPolyline(QPolygonF([QPointF(cx - 3.0, cy2 - 1.5), QPointF(cx, cy2 + 1.5), QPointF(cx + 3.0, cy2 - 1.5)]))
        else:
            cy = h * 0.52
            p.drawPolyline(QPolygonF([QPointF(cx - 3.6, cy - 1.8), QPointF(cx, cy + 2.0), QPointF(cx + 3.6, cy - 1.8)]))


def polish_inputs(root, skip=()):
    for cb in root.findChildren(QComboBox):
        if cb not in skip:
            cb.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(6)
            if not cb.findChildren(_ChevronOverlay):
                _ChevronOverlay(cb, False)
    for sp in root.findChildren(QAbstractSpinBox):
        if sp not in skip and not sp.findChildren(_ChevronOverlay):
            _ChevronOverlay(sp, True)


class WindowCtrlButton(QPushButton):
    """Bouton de barre de titre anthracite sobre (icônes géométriques nettes, style Eternaris)."""

    def __init__(self, kind, panel):
        super().__init__()
        self.kind, self.panel = kind, panel
        self.setFixedSize(24, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, _e):
        hov, down = self.underMouse(), self.isDown()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(1.5, 1.5, 21.0, 21.0)
        if self.kind == "close" and hov:
            fill, rim, fg = QColor("#b3262e" if not down else "#7a161c"), QColor("#ff9c9c"), QColor("#ffffff")
        elif hov:
            fill, rim, fg = QColor("#363432" if not down else UI_BG1), QColor("#868482"), QColor("#ffffff")
        else:
            fill, rim, fg = QColor(22, 20, 18, 210), QColor(UI_BD), QColor("#d5d2ca")
        p.setPen(QPen(rim, 1.15))
        p.setBrush(fill)
        p.drawRoundedRect(r, 5, 5)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(fg, 1.65, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        if self.kind == "help":
            q = QPainterPath(QPointF(9.6, 9.2))
            q.cubicTo(QPointF(9.8, 6.6), QPointF(14.6, 6.6), QPointF(14.6, 9.4))
            q.cubicTo(QPointF(14.6, 11.4), QPointF(12.0, 11.6), QPointF(12.0, 13.4))
            p.drawPath(q)
            p.drawPoint(QPointF(12.0, 16.5))
        elif self.kind == "compact":
            if self.panel._compact:
                p.drawRect(QRectF(6.5, 6.5, 11.0, 11.0))
                p.drawLine(QPointF(6.5, 9.5), QPointF(17.5, 9.5))
            else:
                p.drawRect(QRectF(7.5, 8.5, 9.0, 7.5))
        elif self.kind == "fold":
            if self.panel.scroll.isVisible():
                p.drawLine(QPointF(7.5, 12.5), QPointF(16.5, 12.5))
            else:
                p.drawPolyline(QPolygonF([QPointF(8.0, 10.0), QPointF(12.0, 14.0), QPointF(16.0, 10.0)]))
        else:
            p.drawLine(QPointF(8.0, 8.0), QPointF(16.0, 16.0))
            p.drawLine(QPointF(16.0, 8.0), QPointF(8.0, 16.0))


class CrestBar(QWidget):
    """Rail de reliques Dofus : 9 médaillons sur châssis sobre, illuminant le combat actif."""

    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        self.active_key = "rainikrone"
        self._hover = -1
        self.setFixedHeight(42)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_fight(self, key):
        self.active_key = key
        self.update()

    def _slot_idx(self, x):
        w = self.width()
        if w <= 8:
            return -1
        idx = int((x - 4) / ((w - 8) / len(FIGHTS)))
        return max(0, min(len(FIGHTS) - 1, idx))

    def mouseMoveEvent(self, e):
        idx = self._slot_idx(e.position().x())
        if idx != self._hover:
            self._hover = idx
            cls = FIGHTS[idx]
            sub = THEMES.get(cls.key, THEMES["rainikrone"])[0]
            self.setToolTip(f"<b>{cls.title}</b><br><span style='color:#b0aeac'>{sub}</span>")
            self.update()

    def leaveEvent(self, _e):
        self._hover = -1
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            idx = self._slot_idx(e.position().x())
            if 0 <= idx < len(FIGHTS):
                self.ctl.guard(self.ctl.set_fight, FIGHTS[idx].key)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        _, *_r, cur_pbd, _ttl, _stp, cur_acc, _t0, _t1 = THEMES.get(self.active_key, THEMES["rainikrone"])
        rail = QRectF(1.0, 1.0, w - 2.0, h - 4.0)
        p.setPen(QPen(QColor("#312f2d"), 1.0))
        p.setBrush(QColor(14, 12, 10, 195))
        p.drawRoundedRect(rail, 8, 8)
        sw = (w - 8.0) / len(FIGHTS)
        for i, cls in enumerate(FIGHTS):
            k = cls.key
            _, _bg0, bg1, _bd, _b0, _b1, _p0, _p1, pbd, _t, _s, acc, _t0, _t1 = THEMES.get(k, THEMES["rainikrone"])
            cx, cy = 4.0 + (i + 0.5) * sw, 19.5
            act = (k == self.active_key)
            hov = (i == self._hover)
            if act or hov:
                glow = QRadialGradient(cx, cy, 18.5 if act else 15.0)
                c_glow = QColor(acc)
                c_glow.setAlpha(95 if act else 48)
                glow.setColorAt(0.0, c_glow)
                glow.setColorAt(1.0, QColor(0, 0, 0, 0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(glow)
                p.drawEllipse(QPointF(cx, cy), 18.5, 18.5)
            rad = 14.5 if act else (13.5 if hov else 12.8)
            med = QRectF(cx - rad, cy - rad, 2 * rad, 2 * rad)
            if act:
                g = QLinearGradient(0, med.top(), 0, med.bottom())
                g.setColorAt(0.0, QColor("#2a2826"))
                g.setColorAt(1.0, QColor("#181614"))
                p.setBrush(g)
                p.setPen(QPen(QColor(pbd), 1.75))
                if icons.paint(p, f"emb_{k}", med, 7):
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawRoundedRect(med, 7, 7)
                else:
                    p.drawRoundedRect(med, 7, 7)
                    draw_emblem(p, k, cx, cy, 10.2)
                p.setPen(QPen(QColor(bg1), 0.9))
                p.setBrush(QColor(cur_acc))
                p.drawPolygon(diamond(cx, h - 2.5, 6.5, 5.0, 1.0))
            else:
                p.setBrush(QColor(26, 24, 22, 225 if hov else 185))
                p.setPen(QPen(QColor("#646260" if hov else "#353331"), 1.2 if hov else 1.0))
                p.drawRoundedRect(med, 6, 6)
                p.setOpacity(1.0 if hov else 0.72)
                if not icons.paint(p, f"emb_{k}", med.adjusted(1, 1, -1, -1), 5):
                    draw_emblem(p, k, cx, cy, 9.0 if hov else 8.4)
                p.setOpacity(1.0)


class FightCartouche(QWidget):
    """Bannière sobre du combat actif : reliquaire thématique, titre, quête Dofus et pastille d'état."""

    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        self.key = "rainikrone"
        self._pill_rect = QRectF()
        self.setFixedHeight(48)
        self.setMouseTracking(True)

    def set_fight(self, key):
        self.key = key
        self.update()

    def _status_badge(self):
        f = self.ctl.fight
        _, *_r, ttl, _stp, acc, _t0, _t1 = THEMES.get(self.key, THEMES["rainikrone"])
        if f is None:
            return ("", ttl, False)
        if self.ctl.solving is not None:
            return (f"⟳ {i18n.t('pill_solving')}", acc, False)
        if f.has_map and f.geo is not None:
            return (f"✓ {i18n.t('pill_calib_ok')}", OK, True)
        if f.key == "rainikrone":
            return ("✦ Auto", ACCENT, True)
        if self.ctl.needs_calib():
            return (f"◎ {i18n.t('pill_calib_need')}", "#ffc46b", True)
        return (f"❖ {i18n.t('pill_ready')}", "#bcbab8", False)

    def mouseMoveEvent(self, e):
        _, _, clickable = self._status_badge()
        if clickable and self._pill_rect.contains(e.position()):
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setToolTip("Cliquez pour calibrer ou recalibrer la grille (2 clics)")
        else:
            self.unsetCursor()
            self.setToolTip("")

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            _, _, clickable = self._status_badge()
            if clickable and self._pill_rect.contains(e.position()):
                self.ctl.guard(self.ctl.calibrate)

    def paintEvent(self, _e):
        badge_sub, _bg0, bg1, _bd, _b0, _b1, _p0, _p1, pbd, ttl, _stp, acc, _t0, _t1 = THEMES.get(
            self.key, THEMES["rainikrone"])
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        r = QRectF(1.0, 1.0, w - 2.0, h - 2.0)
        grad = QLinearGradient(0, 0, w, 0)
        grad.setColorAt(0.0, QColor("#262422"))
        grad.setColorAt(1.0, QColor("#191715"))
        p.setPen(QPen(QColor(UI_BD), 1.1))
        p.setBrush(grad)
        p.drawRoundedRect(r, 8, 8)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(acc))
        p.drawRoundedRect(QRectF(1.5, 5.0, 3.2, h - 10.0), 1.6, 1.6)
        rel = QRectF(10.0, 6.0, 36.0, 36.0)
        glow = QRadialGradient(rel.center(), 22.0)
        cg = QColor(acc)
        cg.setAlpha(58)
        glow.setColorAt(0.0, cg)
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setBrush(glow)
        p.drawEllipse(rel.center(), 22.0, 22.0)
        p.setPen(QPen(QColor(pbd), 1.35))
        p.setBrush(QColor(bg1))
        if icons.paint(p, f"emb_{self.key}", rel, 8):
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rel, 8, 8)
        else:
            p.drawRoundedRect(rel, 8, 8)
            draw_emblem(p, self.key, rel.center().x(), rel.center().y(), 13.0)
        st_txt, st_col, _ = self._status_badge()
        fp = QFont("Segoe UI")
        fp.setPixelSize(11)
        fp.setWeight(QFont.Weight.Bold)
        p.setFont(fp)
        pw = QFontMetricsF(fp).horizontalAdvance(st_txt) + 18.0 if st_txt else 0.0
        self._pill_rect = QRectF(w - pw - 10.0, (h - 22.0) / 2.0, pw, 22.0) if pw else QRectF()
        if pw:
            pc = QColor(st_col)
            p.setPen(QPen(pc, 1.05))
            bg_pill = QColor(pc)
            bg_pill.setAlpha(26)
            p.setBrush(bg_pill)
            p.drawRoundedRect(self._pill_rect, 11, 11)
            p.setPen(pc)
            p.drawText(self._pill_rect, Qt.AlignmentFlag.AlignCenter, st_txt)
        tx, avail = 54.0, max(60.0, (self._pill_rect.left() - 62.0) if pw else (w - 64.0))
        f_title = i18n.fight_meta(self.key, "title", self.ctl.fight.title) if self.ctl.fight else APP
        badge_sub = i18n.fight_meta(self.key, "sub", badge_sub)
        ft = QFont("Segoe UI")
        ft.setPixelSize(14)
        ft.setWeight(QFont.Weight.Bold)
        p.setFont(ft)
        p.setPen(QColor("#f7f5f0"))
        el_title = QFontMetricsF(ft).elidedText(f_title, Qt.TextElideMode.ElideRight, avail)
        p.drawText(QRectF(tx, 5.5, avail, 20.0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, el_title)
        fs = QFont("Segoe UI")
        fs.setPixelSize(11)
        fs.setWeight(QFont.Weight.DemiBold)
        p.setFont(fs)
        p.setPen(QColor(ttl))
        el_sub = QFontMetricsF(fs).elidedText(f"❖  {badge_sub}", Qt.TextElideMode.ElideRight, avail)
        p.drawText(QRectF(tx, 25.0, avail, 17.0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, el_sub)


class _StepNumBadge(QWidget):
    """Pastille numérotée (1, 2, 3) aux couleurs du combat actif."""

    def __init__(self, num, panel):
        super().__init__()
        self.num, self.panel = str(num), panel
        self.setFixedSize(18, 18)

    def paintEvent(self, _e):
        _, _bg0, _bg1, _bd, _b0, _b1, p0, p1, pbd, *_ = THEMES.get(self.panel.box.key, THEMES["rainikrone"])
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(1.0, 1.0, 16.0, 16.0)
        g = QLinearGradient(0, 1, 0, 17)
        g.setColorAt(0.0, QColor(p0))
        g.setColorAt(1.0, QColor(p1))
        p.setPen(QPen(QColor(pbd), 1.0))
        p.setBrush(g)
        p.drawRoundedRect(r, 5, 5)
        f = QFont("Segoe UI")
        f.setPixelSize(10)
        f.setWeight(QFont.Weight.Bold)
        p.setFont(f)
        p.setPen(QColor("#ffffff"))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, self.num)


class GuideCard(QWidget):
    """Carte « Marche à suivre » sobre et repliable avec pastilles numérotées thématiques."""

    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self.expanded = True
        self._user_toggled = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(9, 5, 9, 6)
        lay.setSpacing(4)
        hdr = QHBoxLayout()
        hdr.setContentsMargins(0, 0, 0, 0)
        self.hdr_btn = QPushButton(f"{i18n.t('guide_title')}   ▾")
        self.hdr_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.hdr_btn.setStyleSheet(
            "QPushButton { background: transparent; border: none; padding: 0; font-size: 10px; "
            "font-weight: 800; letter-spacing: 0.9px; color: #a09e9c; text-align: left; }"
            "QPushButton:hover { color: #f4f1ea; }")
        self.hdr_btn.clicked.connect(self.toggle)
        hdr.addWidget(self.hdr_btn, 1)
        self.btn_tut = QPushButton(i18n.t("btn_tutorial"))
        pm_tut = icons.pixmap("ui_tutorial")
        if pm_tut is not None:
            self.btn_tut.setIcon(QIcon(pm_tut))
            self.btn_tut.setIconSize(QSize(16, 16))
        self.btn_tut.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_tut.setToolTip(i18n.t("tip_tutorial"))
        self.btn_tut.setStyleSheet(
            "QPushButton { background: rgba(255,255,255,0.06); border: 1px solid #44403d; border-radius: 5px; "
            "padding: 2px 8px 2px 6px; font-size: 10.5px; font-weight: 700; color: #ece6da; }"
            "QPushButton:hover { background: rgba(255,255,255,0.14); border-color: #7c756f; color: #ffffff; }")
        hdr.addWidget(self.btn_tut, 0)
        lay.addLayout(hdr)
        self.rows_box = QWidget()
        self.rows_lay = QVBoxLayout(self.rows_box)
        self.rows_lay.setContentsMargins(0, 1, 0, 0)
        self.rows_lay.setSpacing(3)
        lay.addWidget(self.rows_box)

    def toggle(self):
        self._user_toggled = True
        self._apply(not self.expanded)
        self.panel.fit_height()

    def auto_compact(self, has_plan):
        if not self._user_toggled and self.expanded == bool(has_plan):
            self._apply(not has_plan)
            if not self.panel.ctl.conf.get("panel_size"):
                self.panel.fit_height()

    def _apply(self, exp):
        self.expanded = exp
        self.rows_box.setVisible(exp)
        lbl = i18n.t("guide_title")
        self.hdr_btn.setText(f"{lbl}   ▾" if exp else f"{lbl}   ▸")
        self.btn_tut.setText(i18n.t("btn_tutorial"))
        self.btn_tut.setToolTip(i18n.t("tip_tutorial"))

    def set_steps(self, text):
        self._user_toggled = False
        self._apply(True)
        while self.rows_lay.count():
            item = self.rows_lay.takeAt(0)
            w_old = item.widget()
            if w_old:
                w_old.hide()
                w_old.setParent(None)
                w_old.deleteLater()
        for idx, raw in enumerate((ln.strip() for ln in text.splitlines() if ln.strip()), 1):
            num = str(idx)
            body = raw
            if len(raw) > 2 and raw[0].isdigit() and raw[1] == ".":
                num, body = raw[0], raw[2:].strip()
            w = QWidget()
            rl = QHBoxLayout(w)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(7)
            rl.addWidget(_StepNumBadge(num, self.panel), 0, Qt.AlignmentFlag.AlignTop)
            lbl = QLabel(body)
            lbl.setWordWrap(True)
            lbl.setStyleSheet("color: #dfdcd5; font-size: 11.5px;")
            rl.addWidget(lbl, 1)
            self.rows_lay.addWidget(w)
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor("#312f2d"), 1.0))
        p.setBrush(QColor(17, 15, 13, 165))
        p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0), 7, 7)


class DofusPrimaryButton(QPushButton):
    """Bouton d'action principal aux vraies couleurs du combat, avec touche clavier gravée."""

    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self.setFixedHeight(40)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, _e):
        _, _bg0, bg1, _bd, _b0, _b1, p0, p1, pbd, ttl, *_ = THEMES.get(self.panel.box.key, THEMES["rainikrone"])
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        r = QRectF(1.5, 1.5, w - 3.0, h - 3.0)
        en, hov, down = self.isEnabled(), self.underMouse(), self.isDown()
        if not en:
            p.setPen(QPen(QColor("#32302e"), 1.2))
            p.setBrush(QColor(22, 20, 18, 155))
            p.drawRoundedRect(r, 7, 7)
        else:
            grad = QLinearGradient(0, 1.5, 0, h - 1.5)
            c0 = QColor(p0).lighter(116 if hov and not down else 100)
            c1 = QColor(bg1 if down else p1).lighter(112 if hov and not down else 100)
            grad.setColorAt(0.0, c0)
            grad.setColorAt(1.0, c1)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(grad)
            p.drawRoundedRect(r, 7, 7)
            if not down:
                sheen = QLinearGradient(0, 2.0, 0, h * 0.48)
                sheen.setColorAt(0.0, QColor(255, 255, 255, 46 if hov else 30))
                sheen.setColorAt(1.0, QColor(255, 255, 255, 4))
                p.setBrush(sheen)
                p.drawRoundedRect(QRectF(2.5, 2.5, w - 5.0, h * 0.44), 5.5, 5.5)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(0, 0, 0, 115), 1.0))
            p.drawRoundedRect(r.adjusted(1.5, 1.5, -1.5, -1.5), 5.5, 5.5)
            p.setPen(QPen(QColor("#ffffff" if hov else pbd), 1.55))
            p.drawRoundedRect(r, 7, 7)
            p.setPen(QPen(QColor(bg1), 0.9))
            p.setBrush(QColor("#ffffff" if hov else pbd))
            for rx in (9.5, w - 9.5):
                p.drawPolygon(diamond(rx, h / 2.0, 5.0, 5.0, 1.0))
        raw = self.text()
        main_txt, hk_txt = raw, ""
        if raw.endswith(")") and " (" in raw:
            main_txt, hk_txt = raw.rsplit(" (", 1)
            hk_txt = hk_txt[:-1]
        fk = QFont("Segoe UI")
        fk.setPixelSize(11)
        fk.setWeight(QFont.Weight.Bold)
        kw = (QFontMetricsF(fk).horizontalAdvance(hk_txt) + 14.0) if hk_txt else 0.0
        if kw:
            kr = QRectF(w - kw - 18.0, (h - 22.0) / 2.0, kw, 22.0)
            p.setPen(QPen(QColor(pbd if en else "#403e3c"), 1.0))
            p.setBrush(QColor(15, 13, 11, 205))
            p.drawRoundedRect(kr, 5, 5)
            p.setFont(fk)
            p.setPen(QColor(ttl if en else "#6d6b69"))
            p.drawText(kr, Qt.AlignmentFlag.AlignCenter, hk_txt)
        fm = QFont("Segoe UI")
        fm.setPixelSize(13)
        fm.setWeight(QFont.Weight.Bold)
        p.setFont(fm)
        text_rect = QRectF(18.0, 0.0, w - 36.0 - (kw + 8.0 if kw else 0.0), h)
        align = Qt.AlignmentFlag.AlignCenter
        if en:
            p.setPen(QColor(0, 0, 0, 165))
            p.drawText(text_rect.translated(0, 1.0), align, main_txt)
        p.setPen(QColor("#ffffff" if en else "#6d6b69"))
        p.drawText(text_rect, align, main_txt)


class StepPlaque(QWidget):
    """Plaque d'ordre tactique anthracite sobre rehaussée d'un liseré d'accent."""

    def __init__(self, panel):
        super().__init__()
        self.panel = panel

    def paintEvent(self, _e):
        _, *_r, pbd, _ttl, _stp, acc, _t0, _t1 = THEMES.get(self.panel.box.key, THEMES["rainikrone"])
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        r = QRectF(1.0, 1.0, w - 2.0, h - 2.0)
        g = QLinearGradient(0, 0, w, 0)
        g.setColorAt(0.0, QColor(29, 27, 25, 238))
        g.setColorAt(1.0, QColor(18, 16, 14, 215))
        p.setPen(QPen(QColor(UI_BD), 1.1))
        p.setBrush(g)
        p.drawRoundedRect(r, 7, 7)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(acc))
        p.drawRoundedRect(QRectF(1.5, 4.5, 3.6, h - 9.0), 1.8, 1.8)
        p.setBrush(QColor(pbd))
        p.drawPolygon(diamond(w - 7.5, 7.5, 4.0, 4.0, 1.0))


class KeycapFooter(QWidget):
    """Barre inférieure de touches gravées sur châssis sobre."""

    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self.items = []
        self.setFixedHeight(22)

    def set_items(self, items):
        self.items = items
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        fk = QFont("Segoe UI")
        fk.setPixelSize(10)
        fk.setWeight(QFont.Weight.Bold)
        fl = QFont("Segoe UI")
        fl.setPixelSize(10)
        mk, ml = QFontMetricsF(fk), QFontMetricsF(fl)
        x, h, max_x = 1.0, self.height(), self.width() - 2.0
        rim = QColor("#413f3d")
        for key_txt, lbl_txt in self.items:
            kw = mk.horizontalAdvance(key_txt) + 9.0
            lw = ml.horizontalAdvance(lbl_txt)
            need = kw + 4.0 + lw
            if x > 2.0 and x + need > max_x:
                break
            kr = QRectF(x, (h - 16.0) / 2.0, kw, 16.0)
            p.setPen(QPen(rim, 1.0))
            p.setBrush(QColor(17, 15, 13, 215))
            p.drawRoundedRect(kr, 4, 4)
            p.setFont(fk)
            p.setPen(QColor("#e3e0d8"))
            p.drawText(kr, Qt.AlignmentFlag.AlignCenter, key_txt)
            p.setFont(fl)
            p.setPen(QColor("#969492"))
            p.drawText(QRectF(x + kw + 4.0, 0, lw + 2.0, h),
                       Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, lbl_txt)
            x += need + 9.5


class DofusPanelBox(QWidget):
    """Châssis anthracite sombre unifié façon Dofus 3 / Eternaris (métal brossé sobre + halo discret)."""

    def __init__(self):
        super().__init__()
        self.key = "rainikrone"
        self.setMouseTracking(True)

    def set_fight(self, key):
        self.key = key
        self.update()

    def paintEvent(self, _e):
        _, bg0, bg1, bd, _b0, _b1, _p0, _p1, _pbd, _ttl, _stp, acc, _t0, _t1 = THEMES.get(
            self.key, THEMES["rainikrone"])
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        r = QRectF(1.5, 1.5, w - 3.0, h - 3.0)
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, QColor(bg0))
        grad.setColorAt(1.0, QColor(bg1))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawRoundedRect(r, 10, 10)
        # Léger halo d'ambiance confiné au sommet du panneau
        aura = QRadialGradient(w * 0.5, 26.0, w * 0.58)
        ca = QColor(acc)
        ca.setAlpha(22)
        aura.setColorAt(0.0, ca)
        aura.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setBrush(aura)
        p.drawRoundedRect(r, 10, 10)
        hdr = QPainterPath()
        hdr.addRoundedRect(QRectF(2.5, 2.5, w - 5.0, 36.0), 8, 8)
        p.fillPath(hdr, QColor(0, 0, 0, 72))
        if h > 52:
            sep = QLinearGradient(12, 39, w - 12, 39)
            sep.setColorAt(0.0, QColor(0, 0, 0, 0))
            sep.setColorAt(0.2, QColor(bd))
            sep.setColorAt(0.5, QColor(acc))
            sep.setColorAt(0.8, QColor(bd))
            sep.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.setPen(QPen(sep, 1.0))
            p.drawLine(QPointF(12, 39), QPointF(w - 12, 39))
        inner = QColor(UI_HI)
        inner.setAlpha(42)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(inner, 1.0))
        p.drawRoundedRect(QRectF(4.5, 4.5, w - 9.0, h - 9.0), 7, 7)
        p.setPen(QPen(QColor(bd), 1.8))
        p.drawRoundedRect(r, 10, 10)
        # Équerres et rivets d'angle en acier/étain sobre (signature Eternaris sans surcharge colorée)
        p.setPen(QPen(QColor(UI_HI), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        L = 12.0
        for cx, cy, sx, sy in ((2.5, 2.5, 1, 1), (w - 2.5, 2.5, -1, 1),
                               (2.5, h - 2.5, 1, -1), (w - 2.5, h - 2.5, -1, -1)):
            p.drawLine(QPointF(cx + sx * 5.0, cy), QPointF(cx + sx * (5.0 + L), cy))
            p.drawLine(QPointF(cx, cy + sy * 5.0), QPointF(cx, cy + sy * (5.0 + L)))
        p.setPen(QPen(QColor(bg1), 1.0))
        p.setBrush(QColor("#82807e"))
        for cx, cy in ((8.0, 8.0), (w - 8.0, 8.0), (8.0, h - 8.0), (w - 8.0, h - 8.0)):
            p.drawPolygon(diamond(cx, cy, 5.2, 5.2, 1.0))


class _AppSigil(QWidget):
    """Petit losange Dofus serti d'acier, cœur à la couleur du combat actif."""

    def __init__(self, box):
        super().__init__()
        self.box = box
        self.setFixedSize(18, 18)

    def paintEvent(self, _e):
        _, _bg0, bg1, *_r, acc, _t0, _t1 = THEMES.get(self.box.key, THEMES["rainikrone"])
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if icons.paint(p, f"emb_{self.box.key}", QRectF(0.0, 0.0, 18.0, 18.0), 4):
            return
        p.setPen(QPen(QColor("#82807e"), 1.2))
        p.setBrush(QColor(bg1))
        p.drawPolygon(diamond(9.0, 9.0, 15.0, 15.0, 1.0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(acc))
        p.drawPolygon(diamond(9.0, 9.0, 7.5, 7.5, 1.0))


class Panel(QWidget):
    _CORNER = 14

    def __init__(self, ctl):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint |
                         Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)      # macOS : reste visible quand le jeu a la main
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)      # réaffiché après une capture : le jeu garde le clavier
        self.setMouseTracking(True)
        self.setMinimumSize(360, 180)
        self.ctl, self._drag, self._resize, self._compact = ctl, None, None, False
        self._full_size = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.box = DofusPanelBox()
        outer.addWidget(self.box)
        lay = QVBoxLayout(self.box)
        lay.setContentsMargins(12, 8, 12, 7)
        lay.setSpacing(5)
        # Barre de titre sculptée
        head = QHBoxLayout()
        head.setContentsMargins(2, 0, 0, 2)
        head.setSpacing(6)
        self.sigil = _AppSigil(self.box)
        head.addWidget(self.sigil)
        t = QLabel(APP.upper())
        t.setObjectName("title")
        head.addWidget(t)
        self.ver_lbl = QLabel(f"v{VERSION}")
        self.ver_lbl.setObjectName("ver")
        head.addWidget(self.ver_lbl)
        self._flash_timer = QTimer(self)
        self._flash_timer.setSingleShot(True)
        self._flash_timer.timeout.connect(lambda: self.ver_lbl.setText(f"v{VERSION}"))
        head.addStretch(1)
        self.btn_lang = QPushButton(i18n.get_lang().upper(), self)
        self.btn_lang.setFixedSize(28, 22)
        self.btn_lang.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_lang.setToolTip(i18n.t("tip_lang"))
        self.btn_lang.setStyleSheet(
            "QPushButton { background: rgba(255,255,255,0.06); border: 1px solid #44403d; border-radius: 5px; "
            "padding: 0; font-size: 10px; font-weight: 800; color: #e8e2d8; }"
            "QPushButton:hover { background: rgba(255,255,255,0.16); color: #ffffff; }")
        head.addWidget(self.btn_lang)
        self.btn_help = WindowCtrlButton("help", self)
        self.btn_compact = WindowCtrlButton("compact", self)
        self.btn_min = WindowCtrlButton("fold", self)
        self.btn_close = WindowCtrlButton("close", self)
        for b, tip in ((self.btn_help, i18n.t("tip_help")), (self.btn_compact, i18n.t("tip_compact")),
                       (self.btn_min, i18n.t("tip_fold")), (self.btn_close, i18n.t("tip_close"))):
            b.setToolTip(tip)
            head.addWidget(b)
        lay.addLayout(head)
        # Sélecteur visuel 9 médaillons + cartouche actif (fight_box conservé masqué pour compatibilité)
        self.fight_box = QComboBox(self)
        for cls in FIGHTS:
            self.fight_box.addItem(cls.title, cls.key)
        self.fight_box.setVisible(False)
        self.crest_bar = CrestBar(ctl)
        lay.addWidget(self.crest_bar)
        self.cartouche = FightCartouche(ctl)
        lay.addWidget(self.cartouche)
        # Corps principal défilable (dimensionné au juste nécessaire par fit_height)
        self.scroll = QScrollArea()
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        self.body = QWidget()
        self.scroll.setWidget(self.body)
        b = QVBoxLayout(self.body)
        b.setContentsMargins(0, 0, 2, 0)
        b.setSpacing(5)
        self.help_lbl = QLabel("", self)
        self.help_lbl.setVisible(False)
        self.guide_card = GuideCard(self)
        b.addWidget(self.guide_card)
        self.ctrl_tray = QWidget()
        self.ctrl_tray.setObjectName("tray")
        self.ctrl_host = QVBoxLayout(self.ctrl_tray)
        self.ctrl_host.setContentsMargins(8, 6, 8, 6)
        self.ctrl_box = None
        b.addWidget(self.ctrl_tray)
        self.btn_primary = DofusPrimaryButton(self)
        b.addWidget(self.btn_primary)
        self.step_card = StepPlaque(self)
        scl = QVBoxLayout(self.step_card)
        scl.setContentsMargins(11, 7, 10, 7)
        scl.setSpacing(2)
        self.step_lbl = self._label(scl, "step")
        self.info_lbl = self._label(scl, "muted")
        self.step_card.setVisible(False)
        b.addWidget(self.step_card)
        self.board = MiniBoard(ctl)
        b.addWidget(self.board, 0, Qt.AlignmentFlag.AlignHCenter)
        nav = QHBoxLayout()
        nav.setSpacing(6)
        self.btn_prev = QPushButton("◀  F5")
        self.btn_next = QPushButton("Fait  F7 ▶")
        self.btn_next.setObjectName("nav_next")
        self.btn_verify = QPushButton("Vérifier  F9")
        nav.addWidget(self.btn_prev)
        nav.addWidget(self.btn_next, 1)
        nav.addWidget(self.btn_verify)
        b.addLayout(nav)
        self.status = self._label(b, "status")
        self.status.setVisible(False)
        self.actions_box = QWidget()
        arow = QHBoxLayout(self.actions_box)
        arow.setContentsMargins(0, 0, 0, 0)
        arow.setSpacing(6)
        self.btn_solve, self.btn_more, self.btn_reset = (QPushButton("Recalculer"), QPushButton("Chercher plus"),
                                                         QPushButton("Recommencer"))
        for w in (self.btn_solve, self.btn_more, self.btn_reset):
            arow.addWidget(w)
        b.addWidget(self.actions_box)
        self.tools_box = QWidget()
        trow = QHBoxLayout(self.tools_box)
        trow.setContentsMargins(0, 0, 0, 0)
        trow.setSpacing(6)
        self.btn_calib = QPushButton("Calibrer (2 clics)")
        self.btn_opts = QPushButton("Options ▸")
        trow.addWidget(self.btn_calib, 1)
        trow.addWidget(self.btn_opts)
        b.addWidget(self.tools_box)
        self.opts_box = QWidget()
        self.opts_box.setObjectName("tray")
        self.opts_box.setVisible(False)
        ol = QVBoxLayout(self.opts_box)
        ol.setContentsMargins(9, 7, 9, 7)
        ol.setSpacing(6)
        self.cb_follow = QCheckBox("Avancer tout seul quand je clique la case visée")
        self.cb_verify = QCheckBox("Vérifier le plateau après chaque action")
        self.cb_sound = QCheckBox("Bip discret (fin de calcul > 2 s ou écart F9)")
        self.cb_focus = QCheckBox("Raccourcis et suivi actifs uniquement sur Dofus")
        ol.addWidget(self.cb_follow)
        ol.addWidget(self.cb_verify)
        ol.addWidget(self.cb_sound)
        ol.addWidget(self.cb_focus)
        row = QHBoxLayout()
        self.mode_box = QComboBox()
        self.mode_box.addItem("Affichage simple", "simple")
        self.mode_box.addItem("Affichage détaillé", "detail")
        self.cb_why = QCheckBox("Pourquoi")
        self.cb_why.setToolTip("Une phrase d'explication sous la bande (affichage détaillé)")
        self.btn_place = QPushButton("Placer la bande")
        row.addWidget(self.mode_box, 1)
        row.addWidget(self.cb_why)
        row.addWidget(self.btn_place)
        ol.addLayout(row)
        row = QHBoxLayout()
        self.screen_box = QComboBox()
        self.lbl_screen = QLabel(i18n.t("lbl_screen"))
        row.addWidget(self.lbl_screen)
        row.addWidget(self.screen_box, 1)
        self.lbl_lang = QLabel(i18n.t("lbl_lang"))
        self.lang_box = QComboBox()
        self.lang_box.addItem("Français", "fr")
        self.lang_box.addItem("English", "en")
        row.addWidget(self.lbl_lang)
        row.addWidget(self.lang_box)
        ol.addLayout(row)
        row = QHBoxLayout()
        self.btn_hotkeys = QPushButton("Raccourcis…")
        self.btn_clear_calib = QPushButton("Effacer calib")
        self.btn_conf_dir = QPushButton("Dossier config")
        row.addWidget(self.btn_hotkeys)
        row.addWidget(self.btn_clear_calib)
        row.addWidget(self.btn_conf_dir)
        ol.addLayout(row)
        b.addWidget(self.opts_box)
        b.addStretch(1)
        lay.addWidget(self.scroll, 1)
        # Pied de page : touches gravées + poignée
        foot = QHBoxLayout()
        foot.setContentsMargins(0, 0, 0, 0)
        self.hotkey_hint = QLabel("", self)
        self.hotkey_hint.setVisible(False)
        self.keycaps = KeycapFooter(self)
        foot.addWidget(self.keycaps, 1)
        self.grip = QSizeGrip(self)
        self.grip.setFixedSize(14, 14)
        foot.addWidget(self.grip, 0, Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignRight)
        lay.addLayout(foot)
        polish_inputs(self, skip=(self.fight_box,))

    @staticmethod
    def _label(lay, name):
        w = QLabel("")
        w.setObjectName(name)
        w.setWordWrap(True)
        lay.addWidget(w)
        return w

    def _has_ctrls(self):
        return self.ctrl_box is not None and any(
            not isinstance(w, _ChevronOverlay) for w in self.ctrl_box.findChildren(QWidget))

    def flash_title(self, msg, secs):
        self.ver_lbl.setText(msg)
        self._flash_timer.start(int(secs * 1000))

    def set_compact(self, on):
        self._compact = on
        self.btn_compact.setToolTip("Mode complet (F11)" if on else "Mode minimal (combat)")
        self.btn_compact.update()
        self.scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff if on else Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        if on:
            self._full_size = (self.width(), self.height())
            self.opts_box.setVisible(False)
            self.btn_opts.setText("Options ▸")
        for w in (self.crest_bar, self.cartouche, self.guide_card, self.actions_box, self.tools_box, self.keycaps):
            w.setVisible(not on)
        self.ctrl_tray.setVisible(not on and self._has_ctrls())
        self.board.setVisible(not on and bool(self.ctl.fight and self.ctl.fight.has_map))
        if on:
            self.fit_compact()
        elif self._full_size:
            self.resize(*self._full_size)
        else:
            self.fit_height()

    def fit_compact(self):
        if not self._compact or not self.scroll.isVisible():
            return
        self.body.adjustSize()
        self.resize(376, max(172, min(265, self.body.sizeHint().height() + 58)))

    def toggle_opts(self):
        vis = not self.opts_box.isVisible()
        self.opts_box.setVisible(vis)
        self.btn_opts.setText(i18n.t("btn_opts_open") if vis else i18n.t("btn_opts_closed"))
        self.fit_height()

    def apply_lang(self):
        self.btn_lang.setText(i18n.get_lang().upper())
        self.btn_lang.setToolTip(i18n.t("tip_lang"))
        self.btn_help.setToolTip(i18n.t("tip_help"))
        self.btn_compact.setToolTip(i18n.t("tip_full", key="F11") if self._compact else i18n.t("tip_compact"))
        self.btn_min.setToolTip(i18n.t("tip_fold") if self.scroll.isVisible() else i18n.t("tip_unfold"))
        self.btn_close.setToolTip(i18n.t("tip_close"))
        self.btn_solve.setText(i18n.t("btn_solve"))
        self.btn_more.setText(i18n.t("btn_more"))
        self.btn_reset.setText(i18n.t("btn_reset"))
        self.btn_calib.setText(i18n.t("btn_calib"))
        self.btn_opts.setText(i18n.t("btn_opts_open") if self.opts_box.isVisible() else i18n.t("btn_opts_closed"))
        self.cb_follow.setText(i18n.t("cb_follow"))
        self.cb_verify.setText(i18n.t("cb_verify"))
        self.cb_sound.setText(i18n.t("cb_sound"))
        self.cb_focus.setText(i18n.t("cb_focus"))
        self.mode_box.setItemText(0, i18n.t("mode_simple"))
        self.mode_box.setItemText(1, i18n.t("mode_detail"))
        self.cb_why.setText(i18n.t("cb_why"))
        self.cb_why.setToolTip(i18n.t("tip_why"))
        self.btn_place.setText(i18n.t("btn_place"))
        self.lbl_screen.setText(i18n.t("lbl_screen"))
        self.lbl_lang.setText(i18n.t("lbl_lang"))
        self.btn_hotkeys.setText(i18n.t("btn_hotkeys"))
        self.btn_clear_calib.setText(i18n.t("btn_clear_calib"))
        self.btn_conf_dir.setText(i18n.t("btn_conf_dir"))
        self.lang_box.blockSignals(True)
        idx = self.lang_box.findData(i18n.get_lang())
        if idx >= 0:
            self.lang_box.setCurrentIndex(idx)
        self.lang_box.blockSignals(False)
        for i, cls in enumerate(FIGHTS):
            self.fight_box.setItemText(i, i18n.fight_meta(cls.key, "title", cls.title))
        self.guide_card._apply(self.guide_card.expanded)

    def fit_height(self):
        if self._compact or not self.scroll.isVisible():
            return
        self.body.adjustSize()
        want_h = self.body.sizeHint().height() + 188
        avail = self.ctl.screen().availableGeometry().height() - 32
        w = max(self.minimumWidth(), self.width() if self.width() >= self.minimumWidth() else 492)
        self.resize(w, min(want_h, max(320, avail)))

    def set_fight(self, f):
        if self.ctrl_box is not None:
            self.ctrl_host.removeWidget(self.ctrl_box)
            self.ctrl_box.hide()
            self.ctrl_box.deleteLater()
        self.ctrl_box = QWidget()
        lay = QVBoxLayout(self.ctrl_box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(5)
        f.build_controls(lay)
        polish_inputs(self.ctrl_box)
        self.ctrl_host.addWidget(self.ctrl_box)
        has_c = self._has_ctrls()
        self.ctrl_box.setVisible(has_c and not self._compact)
        self.ctrl_tray.setVisible(has_c and not self._compact)
        self.box.set_fight(f.key)
        self.sigil.update()
        self.crest_bar.set_fight(f.key)
        self.cartouche.set_fight(f.key)
        help_txt = i18n.fight_meta(f.key, "help", f.help)
        self.help_lbl.setText(help_txt)
        self.guide_card.set_steps(help_txt)
        self.btn_primary.setText(i18n.fight_meta(f.key, "primary", f.primary_label))
        self.btn_verify.setVisible(f.can_verify)
        self.cb_verify.setVisible(f.can_verify)
        self.btn_calib.setVisible(f.has_map)
        self.btn_clear_calib.setVisible(f.has_map)
        self.cb_follow.setVisible(f.has_map)
        self.btn_more.setVisible(f.has_map)
        self.board.fit(max(240, self.width() - 40))
        if self._compact:
            self.board.setVisible(False)
        for w in (self.btn_help, self.btn_compact, self.btn_min, self.btn_close, self.step_card, self.keycaps):
            w.update()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if not self._compact and self.ctl.fight is not None and self.ctl.fight.has_map:
            self.board.fit(max(240, self.width() - 40))

    def _corner_at(self, pos):
        x, y, w, h, m = pos.x(), pos.y(), self.width(), self.height(), self._CORNER
        left, right, top, bot = x <= m, x >= w - m, y <= m, y >= h - m
        if (left or right) and (top or bot):
            return (left, right, top, bot)
        return None

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            corner = self._corner_at(e.position())
            if corner is not None:
                self._resize = (corner, e.globalPosition().toPoint(), self.geometry())
            else:
                self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._resize is not None:
            (left, right, top, bot), start, g = self._resize
            d = e.globalPosition().toPoint() - start
            x, y, w, h = g.x(), g.y(), g.width(), g.height()
            mw, mh = self.minimumWidth(), self.minimumHeight()
            if right:
                w = max(mw, w + d.x())
            if bot:
                h = max(mh, h + d.y())
            if left:
                nw = max(mw, w - d.x())
                x += w - nw
                w = nw
            if top:
                nh = max(mh, h - d.y())
                y += h - nh
                h = nh
            self.setGeometry(x, y, w, h)
        elif self._drag is not None:
            self.move(e.globalPosition().toPoint() - self._drag)
        else:
            c = self._corner_at(e.position())
            if c is None:
                self.unsetCursor()
            elif (c[0] and c[2]) or (c[1] and c[3]):
                self.setCursor(Qt.CursorShape.SizeFDiagCursor)
            else:
                self.setCursor(Qt.CursorShape.SizeBDiagCursor)

    def mouseReleaseEvent(self, _e):
        if self._resize is not None:
            self._resize = None
            if not self._compact:
                self.ctl.set_conf("panel_size", [self.width(), self.height()])
            self.ctl.set_conf("panel_pos", [self.x(), self.y()])
        elif self._drag is not None:
            self._drag = None
            self.ctl.set_conf("panel_pos", [self.x(), self.y()])

    def closeEvent(self, _e):
        self.ctl.quit()                  # sinon l'appli resterait ouverte sans fenêtre


class Controller(QObject):
    def __init__(self, app, listen=True):
        super().__init__()
        self.app = app
        self.conf = load_conf()
        i18n.set_lang(self.conf.get("lang", "fr"))
        self._sync_i18n_hotkeys()
        self.screens = QGuiApplication.screens()
        self.screen_idx = min(max(0, self.conf["screen"]), len(self.screens) - 1)
        self.migrate_geo()
        self.ratio = self.screen().devicePixelRatio()
        self.fight, self.steps, self.step_idx, self.turn_ack = None, [], 0, False
        self.mismatch, self.solving, self._calib, self._verify_id, self._solve_t0 = [], None, None, 0, 0.0
        self._calib_click, self._quit = None, False
        self.overlay, self.panel = Overlay(self), Panel(self)
        self._edit_timer = QTimer(self)
        self._edit_timer.setSingleShot(True)
        self._edit_timer.timeout.connect(self.start_solve)
        self._screen_timer = QTimer(self)
        self._screen_timer.setSingleShot(True)
        self._screen_timer.timeout.connect(lambda: self.guard(self.reload_screens))
        self._wire()
        self.overlay.place(self.screen())
        self.overlay.show()
        self.set_fight(self.conf.get("fight"))
        pos, g = self.conf.get("panel_pos"), self.screen().availableGeometry()
        visible = pos and any(s.geometry().contains(int(pos[0]) + 40, int(pos[1]) + 10) for s in self.screens)
        self.panel.move(*(map(int, pos) if visible else (g.x() + 20, g.y() + 40)))
        sz = self.conf.get("panel_size")
        if sz:
            self.panel.resize(max(self.panel.minimumWidth(), int(sz[0])),
                              min(g.height() - 20, max(self.panel.minimumHeight(), int(sz[1]))))
        else:
            self.panel.resize(492, 580)
            self.panel.fit_height()
        self.panel.apply_lang()
        self.update_hotkey_labels()
        self.panel.show()
        self.hotkeys = self.mouse = None
        if listen:
            self.hotkeys = Hotkeys(self.conf["hotkeys"])
            self.hotkeys.fired.connect(self.on_hotkey)
            self.mouse = MouseClicks()
            self.mouse.clicked.connect(self.on_click)
            if self.hotkeys.error:
                self.say(f"Raccourcis clavier indisponibles ({self.hotkeys.error}) : utilisez les boutons.")

    def _wire(self):
        p = self.panel
        p.btn_primary.clicked.connect(lambda: self.guard(self.on_primary_clicked))
        p.btn_next.clicked.connect(lambda: self.guard(self.advance, 1))
        p.btn_prev.clicked.connect(lambda: self.guard(self.advance, -1))
        p.btn_verify.clicked.connect(lambda: self.guard(self.verify, True))
        p.btn_calib.clicked.connect(lambda: self.guard(self.calibrate))
        p.btn_opts.clicked.connect(lambda: self.guard(p.toggle_opts))
        p.btn_hotkeys.clicked.connect(lambda: self.guard(self.edit_hotkeys))
        p.btn_clear_calib.clicked.connect(lambda: self.guard(self.clear_calib))
        p.btn_conf_dir.clicked.connect(lambda: self.guard(self.open_conf_dir))
        p.btn_place.clicked.connect(lambda: self.guard(self.place))
        p.btn_solve.clicked.connect(lambda: self.guard(self.recalc))
        p.btn_more.clicked.connect(lambda: self.guard(self.recalc, True))
        p.btn_reset.clicked.connect(lambda: self.guard(self.restart))
        p.btn_close.clicked.connect(self.quit)
        p.btn_lang.clicked.connect(lambda: self.guard(self.toggle_lang))
        p.lang_box.currentIndexChanged.connect(lambda i: self.guard(self.set_lang, p.lang_box.itemData(i)))
        p.guide_card.btn_tut.clicked.connect(lambda: self.guard(self.show_tutorial))
        p.btn_help.clicked.connect(lambda: self.guard(self.show_legend))
        p.btn_compact.clicked.connect(lambda: self.guard(p.set_compact, not p._compact))
        p.btn_min.clicked.connect(lambda: self.guard(self.toggle_fold))
        p.board.edited.connect(lambda r, c, s: self.guard(self.edit, (r, c), s))
        p.fight_box.currentIndexChanged.connect(lambda i: self.guard(self.set_fight, p.fight_box.itemData(i)))
        p.mode_box.setCurrentIndex(p.mode_box.findData("detail" if self.detail() else "simple"))
        p.mode_box.currentIndexChanged.connect(lambda i: (self.set_conf("mode", p.mode_box.itemData(i)), self.refresh()))
        p.cb_why.toggled.connect(lambda _v: self.overlay.update())
        for cb, key in ((p.cb_follow, "auto_follow"), (p.cb_verify, "auto_verify"), (p.cb_why, "why"),
                        (p.cb_sound, "sound"), (p.cb_focus, "dofus_focus")):
            cb.setChecked(bool(self.conf[key]))
            cb.toggled.connect(lambda v, k=key: self.set_conf(k, v))
        self.list_screens()
        p.screen_box.currentIndexChanged.connect(lambda i: self.guard(self.set_screen, i))
        for sig in (self.app.screenAdded, self.app.screenRemoved, self.app.primaryScreenChanged):
            sig.connect(self.screens_changed)
        for s in self.screens:
            s.geometryChanged.connect(self.screens_changed)
        self.app.screenAdded.connect(lambda s: s.geometryChanged.connect(self.screens_changed))

    def screens_changed(self, _x=None):
        self._screen_timer.start(300)

    def list_screens(self):
        box = self.panel.screen_box
        box.blockSignals(True)
        box.clear()
        for i, s in enumerate(self.screens):
            g = s.geometry()
            box.addItem(f"{i + 1} : {g.width()}x{g.height()}")
        box.setCurrentIndex(self.screen_idx)
        box.blockSignals(False)

    def reload_screens(self):
        """Écran branché, débranché ou changé de résolution."""
        now = QGuiApplication.screens()
        if not now:
            return
        if self._calib is not None:
            self._calib.end(None)
        self.screens = now
        self.screen_idx = min(max(0, self.conf["screen"]), len(now) - 1)
        self.list_screens()
        self.use_screen()

    def guard(self, fn, *a):
        try:
            fn(*a)
        except Exception as exc:
            log_error()
            self.say(f"Erreur : {exc} (détail dans erreurs.log)")

    # -- réglages
    def set_conf(self, k, v):
        self.conf[k] = v
        save_conf(self.conf)

    def detail(self):
        return self.conf["mode"] != "simple"

    def geo_key(self):
        return f"{self.fight.key}@{self.screen_idx}@{self.size_of(self.screen())}"

    @staticmethod
    def size_of(screen):
        g, k = screen.geometry(), screen.devicePixelRatio()
        return f"{round(g.width() * k)}x{round(g.height() * k)}"

    def migrate_geo(self):
        """Avant la 2.8 la résolution n'était pas notée : les calibrations sont rattachées à celle d'aujourd'hui."""
        old = self.conf["geometry"]
        for k in [k for k in old if k.count("@") == 1]:
            n = k.split("@")[1]
            if n.isdigit() and int(n) < len(self.screens):
                old.setdefault(f"{k}@{self.size_of(self.screens[int(n)])}", old.pop(k))

    def load_geo(self):
        d = self.conf["geometry"].get(self.geo_key())
        try:
            geo = IsoMap.from_dict(d) if d else None
            ok = geo and all(map(math.isfinite, geo.to_dict().values())) and geo.tile_w >= 4 and geo.tile_h >= 2
            self.fight.geo = geo if ok else None
        except (KeyError, TypeError, ValueError, OverflowError):
            self.fight.geo = None

    def store_geo(self):
        if self.fight.geo is not None:
            self.conf["geometry"][self.geo_key()] = self.fight.geo.to_dict()
            save_conf(self.conf)

    def set_screen(self, i):
        self.screen_idx = i
        self.set_conf("screen", i)
        self.use_screen()

    def use_screen(self):
        self.mismatch = []
        self.overlay.place(self.screen())
        self.ratio = self.screen().devicePixelRatio()
        self.load_geo()
        if self.fight.has_map and self.fight.geo is None:
            self.say("Pas de calibration pour cet écran à cette résolution.")
        self.refresh()

    def set_fight(self, key):
        if self.solving is not None:
            self.panel.fight_box.blockSignals(True)
            self.panel.fight_box.setCurrentIndex([c.key for c in FIGHTS].index(self.fight.key))
            self.panel.fight_box.blockSignals(False)
            self.say("Calcul en cours : changez de combat ensuite.")
            return
        cls = next((c for c in FIGHTS if c.key == key), FIGHTS[0])
        self._edit_timer.stop()
        self.clear_plan(False)
        self.fight = cls(self)
        self.load_geo()
        self.set_conf("fight", cls.key)
        box = self.panel.fight_box
        box.blockSignals(True)
        box.setCurrentIndex([c.key for c in FIGHTS].index(cls.key))
        box.blockSignals(False)
        self.panel.set_fight(self.fight)
        self.app.setStyleSheet(make_qss(cls.key))
        self.say("")
        self.refresh()
        QTimer.singleShot(0, lambda: self.panel.fit_height() if not self.conf.get("panel_size") else None)

    def screen(self):
        return self.screens[self.screen_idx]

    def theme(self):
        return THEMES.get(self.fight.key if self.fight else "rainikrone", THEMES["rainikrone"])

    def say(self, msg):
        txt = i18n.tr_text(msg) if msg else ""
        self.panel.status.setText(txt)
        self.panel.status.setVisible(bool(txt))

    def quit(self):
        if self._quit:
            return
        self._quit = True
        for x in (self.hotkeys, self.mouse):
            if x:
                x.stop()
        self.overlay.hide()
        self.panel.hide()
        self.app.quit()

    def current_step(self):
        return self.steps[self.step_idx] if self.steps else None

    def toggle_overlay(self):
        vis = not self.overlay.isVisible()
        self.overlay.setVisible(vis)
        if vis:
            self.overlay.toast("Overlay affiché")

    def toggle_compact(self):
        self.panel.set_compact(not self.panel._compact)
        self.overlay.toast("Mode minimal" if self.panel._compact else "Mode complet")

    def beep(self):
        if not self.conf.get("sound"):
            return
        try:
            import winsound
            winsound.MessageBeep(winsound.MB_OK)
        except Exception:
            pass

    def clear_calib(self):
        if self.fight is None or not self.fight.has_map:
            return
        self.conf["geometry"].pop(self.geo_key(), None)
        save_conf(self.conf)
        self.fight.geo = None
        self.say("Calibration effacée pour ce combat.")
        self.refresh()

    def on_hotkey(self, name):
        if self._calib is not None:
            return
        if self.conf.get("dofus_focus") and not dofus_focused():
            return
        self.guard({"read": self.primary, "next": lambda: self.advance(1), "prev": lambda: self.advance(-1),
                    "verify": lambda: self.verify(True), "edit": self.edit_under_mouse,
                    "toggle": self.toggle_overlay, "compact": self.toggle_compact}[name])

    # -- capture
    def grab(self):
        test = os.environ.get("TS_TEST_IMAGE")             # essais sans le jeu : une capture enregistrée
        img = QImage(test) if test else self.screen().grabWindow(0).toImage()
        if img.isNull() or img.width() == 0:
            return None
        img = img.convertToFormat(QImage.Format.Format_RGB888)
        data = img.constBits()
        data.setsize(img.sizeInBytes())
        arr = np.frombuffer(data, np.uint8).reshape(img.height(), img.bytesPerLine())[:, : img.width() * 3]
        if arr.max(initial=0) < 8:                         # tout noir : jeu en plein écran exclusif, session verrouillée
            return None
        self.ratio = 1.0 if test else img.width() / float(self.screen().geometry().width())
        return arr.reshape(img.height(), img.width(), 3).copy()

    def grab_clean(self):
        """Capture sans nos propres fenêtres par-dessus."""
        hidden = [w for w in (self.overlay, self.panel) if w.isVisible()]
        for w in hidden:
            w.hide()
        self.app.processEvents()
        time.sleep(0.12)
        try:
            return self.grab()
        finally:
            for w in hidden:
                w.show()

    # -- calcul
    def primary(self):
        if self.solving is not None:
            return
        f = self.fight
        self._edit_timer.stop()
        self.mismatch = []
        before = f.geo
        rgb = self.grab_clean() if f.can_read_screen else None
        if self.solving is not None or f is not self.fight:     # un autre calcul est parti pendant la capture
            return
        msg = f.primary(rgb)
        if f.geo is not None and f.geo is not before:
            self.store_geo()
        if f.can_read_screen:
            self.overlay.flash()
        if msg:
            self.say(msg)
        self.refresh()

    def clear_plan(self, refresh=True):
        self.steps, self.step_idx, self.turn_ack, self.mismatch = [], 0, False, []
        self._verify_id += 1
        self._edit_timer.stop()
        if refresh:
            self.refresh()

    def recalc(self, more=False):
        """Boutons : en cours de plan, on repart de l'étape affichée."""
        if self.solving is None and (self.step_idx == 0 or not self.steps or self.fight.resume()):
            self.start_solve(more)

    def start_solve(self, more=False):
        if self.solving is not None:
            return
        self._edit_timer.stop()
        f = self.fight
        self.clear_plan(False)
        self.panel.step_lbl.setText("Calcul…")
        self.panel.info_lbl.setText("")
        self.overlay.toast("Calcul en cours…", 1.2)
        th = SolveThread(f.search_more if more else f.solve)
        th.note.connect(self.panel.info_lbl.setText)
        th.done.connect(self.on_solved)
        self.solving = th
        self._solve_t0 = time.time()
        th.start()
        self.refresh()

    def on_solved(self, res):
        th, self.solving = self.solving, None
        if th is not None:
            th.wait()
        self.steps, self.step_idx, self.turn_ack = res[0], 0, False
        self.panel.info_lbl.setText(res[1])
        if not self.steps:
            self.panel.step_lbl.setText("Pas de plan.")
        self.guard(self.fight.on_solved)
        if time.time() - self._solve_t0 >= 2.0:
            self.beep()
        self.refresh()

    def restart(self):
        if self.solving is not None:
            return
        self.fight.reset()
        self.clear_plan()
        self.say("Combat remis au début.")
        if self.fight.key == "rainikrone" and self.fight.start_grid is not None:
            self.start_solve()

    def edit(self, cell, sens):
        if self.solving is not None:
            return
        if self.fight.edit_cell(cell, sens):
            self.clear_plan(False)
            self.panel.step_lbl.setText("Correction prise en compte…")
            self._edit_timer.start(1200)         # calcul groupé : on attend la fin des corrections
        elif self.step_idx == 0 and self.fight.key in ("bolgrot", "grougalorasalar"):
            self._edit_timer.stop()
            self.clear_plan(False)
        self.refresh()

    def mouse_cell(self):
        pos, g, geo = QCursor.pos(), self.screen().geometry(), self.fight.geo
        if geo is None or not g.contains(pos):
            return None
        x, y = (pos.x() - g.x()) * self.ratio, (pos.y() - g.y()) * self.ratio
        cell = geo.cell_at(x, y)
        return cell if cell and self.fight.playable(*cell) else None

    def edit_under_mouse(self):
        cell = self.mouse_cell()
        if cell:
            self.edit(cell, 1)
            self.overlay.toast("Case corrigée (F10)")

    # -- suivi
    def advance(self, delta):
        if not self.steps:
            return
        st = self.current_step()
        if delta > 0 and st.end_turn_before and not self.turn_ack:
            self.turn_ack = True                 # 1er appui à un changement de tour : « tour passé »
            self.refresh()
            return
        idx = max(0, min(len(self.steps) - 1, self.step_idx + delta))
        moved = idx != self.step_idx
        if not moved and delta > 0 and st.ask:
            self.fight.confirm()
            return
        self.step_idx, self.turn_ack, self.mismatch = idx, False, []
        self._verify_id += 1
        if moved:
            self.fight.on_step(idx)
        self.refresh()
        if moved and delta > 0 and self.fight.can_verify and self.conf["auto_verify"]:
            vid = self._verify_id
            QTimer.singleShot(1600, lambda: self.guard(self.verify, False) if vid == self._verify_id else None)

    def on_click(self):
        """Clic gauche quelque part : si c'est sur la case visée, l'action est faite."""
        if not self.conf["auto_follow"] or not self.steps or self._calib is not None:
            return
        if self.conf.get("dofus_focus") and not dofus_focused():
            return
        pos = QCursor.pos()
        if self.panel.isVisible() and self.panel.geometry().contains(pos):
            return
        st = self.current_step()
        if st.click is not None and self.mouse_cell() == tuple(st.click):
            if st.end_turn_before:
                self.turn_ack = True
            self.guard(self.advance, 1)

    def verify(self, manual):
        f = self.fight
        if not f.can_verify or not self.steps or f.geo is None or self.solving is not None or self._calib is not None:
            return
        rgb = self.grab_clean()
        if rgb is None or self.solving is not None or not self.steps:
            if manual and rgb is None:
                self.say("Capture d'écran impossible (jeu en plein écran exclusif ?).")
            return
        msg, bad, act = f.verify(rgb, self.step_idx)
        self.mismatch = bad
        if bad:
            self.beep()
        if msg and (manual or bad or act):
            self.say(msg)
        if act and act[0] == "back":
            self.step_idx = max(0, self.step_idx - act[1])
        elif act and act[0] == "resolve":
            self.start_solve()
        self.refresh()

    # -- calibration
    def calibrate(self):
        if self._calib is not None or self.solving is not None or not self.fight.has_map:
            return
        rgb = self.grab_clean()
        tool = CalibrationTool(self, self.screen(), rgb)
        self._calib = tool
        tool.finished.connect(self.on_calibrated)
        tool.show()
        tool.raise_()
        tool.activateWindow()
        tool.setFocus()

    def place(self):
        if self._calib is not None or self.solving is not None:
            return
        tool = PlaceTool(self, self.screen())
        self._calib = tool
        tool.finished.connect(self.on_placed)
        tool.show()
        tool.raise_()
        tool.activateWindow()
        tool.setFocus()

    def on_placed(self, res):
        QTimer.singleShot(300, lambda: setattr(self, "_calib", None))    # le dernier clic n'est pas un coup joué
        if res is None:
            self.say("Placement annulé.")
            return
        if res:
            self.conf["hud_pos"][str(self.screen_idx)] = res
        else:
            self.conf["hud_pos"].pop(str(self.screen_idx), None)
        save_conf(self.conf)
        self.say("Placement enregistré.")
        self.refresh()

    def on_calibrated(self, geo):
        self._calib = None
        if geo is None:
            self.say("Calibration annulée.")
            return
        self.fight.geo = geo
        self.fight.on_calibrated(self._calib_click)
        self.store_geo()
        self.overlay.flash()
        self.say("Calibration enregistrée pour ce combat.")
        self.refresh()

    def needs_calib(self):
        f = self.fight
        return bool(f and f.has_map and f.can_read_screen and f.geo is None and f.key != "rainikrone")

    def must_calib(self):
        return self.needs_calib() and self.fight.needs_geo

    def on_primary_clicked(self):
        if self.must_calib():
            self.calibrate()
        else:
            self.primary()

    def toggle_fold(self):
        p = self.panel
        vis = not p.scroll.isVisible()
        p.scroll.setVisible(vis)
        p.grip.setVisible(vis)
        if not p._compact:
            for w in (p.crest_bar, p.cartouche, p.keycaps):
                w.setVisible(vis)
        p.btn_min.update()
        if not vis:
            p._unfold_h = p.height()
            p.setMinimumHeight(42)
            p.resize(p.width(), 44)
        else:
            p.setMinimumHeight(180)
            p.resize(p.width(), getattr(p, "_unfold_h", 580))

    def update_hotkey_labels(self):
        hk = self.conf.get("hotkeys", DEFAULT_CONF["hotkeys"])
        k = lambda name: fmt_key(hk.get(name, DEFAULT_CONF["hotkeys"][name]))
        p = self.panel
        p.btn_prev.setText(i18n.t("btn_prev", k=k("prev")))
        p.btn_next.setText(i18n.t("btn_next", k=k("next")))
        p.btn_verify.setText(i18n.t("btn_verify", k=k("verify")))
        p.hotkey_hint.setText(
            f"{k('read')} {i18n.t('kc_read')} · {k('next')} {i18n.t('kc_next')} · "
            f"{k('toggle')} {i18n.t('kc_toggle')} · {k('edit')} {i18n.t('kc_edit')}")
        p.keycaps.set_items([(k("read"), i18n.t("kc_read")), (k("next"), i18n.t("kc_next")),
                             (k("toggle"), i18n.t("kc_toggle")), (k("edit"), i18n.t("kc_edit")),
                             (k("compact"), i18n.t("kc_compact"))])
        if self.fight is not None:
            if self.must_calib():
                p.btn_primary.setText("1. Calibrate board (2 clicks)" if i18n.get_lang() == "en"
                                      else "1. Calibrer la carte (2 clics)")
            else:
                lbl = i18n.fight_meta(self.fight.key, "primary", self.fight.primary_label)
                lbl = lbl.replace("(F6)", f"({k('read')})")
                p.btn_primary.setText(lbl)
            p.btn_primary.update()

    def toggle_lang(self):
        self.set_lang("en" if i18n.get_lang() == "fr" else "fr")

    def set_lang(self, lang):
        lang = i18n.set_lang(lang)
        self.set_conf("lang", lang)
        self.panel.apply_lang()
        if self.fight is not None:
            self.panel.set_fight(self.fight)
        self.refresh()
        QTimer.singleShot(0, lambda: self.panel.fit_height() if not self.conf.get("panel_size") else None)

    def show_tutorial(self):
        if self.fight is None:
            return
        dlg = TutorialDialog(self.fight.key, self.panel)
        QTimer.singleShot(0, lambda: (dlg.raise_(), dlg.activateWindow()))
        dlg.exec()

    def show_legend(self):
        dlg = LegendDialog(self.conf.get("hotkeys", {}), self.panel)
        QTimer.singleShot(0, lambda: (dlg.raise_(), dlg.activateWindow()))
        dlg.exec()

    def _sync_i18n_hotkeys(self):
        hk = self.conf.get("hotkeys", DEFAULT_CONF["hotkeys"])
        k = lambda name: fmt_key(hk.get(name, DEFAULT_CONF["hotkeys"][name]))
        i18n.set_hotkeys({
            "F5": k("prev"), "F6": k("read"), "F7": k("next"), "F8": k("toggle"),
            "F9": k("verify"), "F10": k("edit"), "F11": k("compact"),
        })

    def edit_hotkeys(self):
        dlg = HotkeysDialog(self.conf.get("hotkeys", {}), self.panel)
        polish_inputs(dlg)
        QTimer.singleShot(0, lambda: (dlg.raise_(), dlg.activateWindow()))
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        new_map = dlg.result_map()
        dup = sorted({fmt_key(c) for c in new_map.values() if list(new_map.values()).count(c) > 1})
        if dup:
            self.say(i18n.t("say_hk_dup", dup=", ".join(dup)))
            return
        self.set_conf("hotkeys", new_map)
        self._sync_i18n_hotkeys()
        if self.hotkeys is not None:
            self.hotkeys.stop()
            self.hotkeys = Hotkeys(new_map)
            self.hotkeys.fired.connect(self.on_hotkey)
            if self.hotkeys.error:
                self.say(i18n.t("say_hk_invalid", err=self.hotkeys.error))
            else:
                self.say(i18n.t("say_hk_saved"))
        self.panel.apply_lang()
        if self.fight is not None:
            self.panel.set_fight(self.fight)
        self.update_hotkey_labels()

    def open_conf_dir(self):
        CONF_DIR.mkdir(parents=True, exist_ok=True)
        os.startfile(str(CONF_DIR))

    def refresh(self):
        p, st = self.panel, self.current_step()
        if st is not None:
            pre = i18n.t("hud_end_first") if st.end_turn_before and not self.turn_ack else ""
            title = i18n.tr_text(st.title)
            text = i18n.tr_text(st.text)
            p.step_lbl.setText(f"{pre}{title}<br><span style='color:#f4ecdc;font-weight:400'>{text}</span>")
        elif self.solving is None and not self._edit_timer.isActive() and not p.step_lbl.text().startswith("Pas de"):
            p.step_lbl.setText("")
        p.step_card.setVisible(bool(p.step_lbl.text() or p.info_lbl.text()))
        p.guide_card.auto_compact(bool(self.steps))
        if p._compact:
            p.fit_compact()
        busy = self.solving is not None
        for b in (p.btn_primary, p.btn_calib, p.btn_solve, p.btn_more, p.btn_reset):
            b.setEnabled(not busy)
        for b in (p.btn_prev, p.btn_next, p.btn_verify):
            b.setEnabled(bool(self.steps) and not busy)
        self.update_hotkey_labels()
        p.cartouche.update()
        p.board.update()
        self.overlay.update()


def selftest(path):
    """Contrôle sans fenêtre : les 9 combats se chargent et calculent."""
    import random
    lines, ok = [], True

    def check(name, fn):
        nonlocal ok
        try:
            lines.append(f"{name} : {fn()}")
        except Exception:
            ok = False
            lines.append(f"{name} : ÉCHEC\n{traceback.format_exc()}")

    def rk():
        from fights.rainikrone import rules as R, solver as S
        rng = random.Random(3)
        res = S.solve(R.start_state(R.initial_grid({i: rng.choice([1, 2, 3, 4]) for i in R.PLAYABLE})), budget_s=4)
        assert res.ok
        return f"{len(res.moves)} bonds, moteur {res.engine}"

    def bg():
        from fights.bolgrot import rules as B, solver as S
        cells = random.Random(100).sample(sorted(B.OPEN - {B.PLAYER0}), 12)
        a, st, t = S.plan(B.State(B.PLAYER0, frozenset(cells[:6]), frozenset(cells[6:]), turn=3))
        assert a and st[-1].turn == 4
        return f"{len(a)} actions, {t:.1f} s"

    def mg():
        from fights.minogolem import rules as M
        plan = M.solve(M.start_state(), tuple(sorted(M.ENEMY0)), M.complete_block("Sang", "Sel"))
        assert plan and len(plan) == 4
        return plan[0].describe()

    def gr():
        from fights.grougalorasalar import rules as G
        e = G.solve(G.CENTER, {(13, 15): "J", (10, 13): "R", (12, 12): "T"}, {(0, 1), (1, 0)}, {(1, 1)},
                    dict(T=2, V=2, J=2, R=2))
        assert e
        return f"{len(e)} fins de tour sûres"

    def am():
        from fights.ambre import brain as Q, rules as O
        s = Q.State(hover=False)
        b = Q.best_prescience(s)
        s = Q.glyphs(Q.cast_prescience(s, b[0], b[1]), b[0], set(Q.glyph_cells(s, b[0])[:6]))
        assert Q.best_intuition(s) and Q.next_perception(s) and Q.shelter(s)[1] == 0
        return f"{len(O.CELLS)} cases, {len(s.alive())} Malters repérés"

    def ja():
        from fights.jardin import rules as J, solver as S
        c = random.Random(1).sample(sorted(J.FLOOR - {J.REFLET, J.START}), 20)
        acts, end = S.solve(J.State(J.START, frozenset(c[:10]), frozenset(c[10:])), budget=3)
        assert end.won() and end.pv > 0
        return f"{len(acts)} actions, {end.pv} PV restants"

    def cr():
        from fights.cra import rules as C, solver as S
        (r, c), p = S.best_control(C.seen(C.State(), 2), 1.0)
        assert 0 < r < 12 and p > 0.5
        return f"Contrôle rangée {r} colonne {c}, {p:.0%} de parties simulées gagnées"

    def vu():
        from fights.vulbis import rules as V, solver as S
        code, h = (3, 2, 1, 3), []
        while True:
            g, n, sure = S.best(h)
            w, b = V.reply(0, g, code)
            h.append((g, w, b))
            if w == 4:
                return f"code trouvé en {len(h)} essais"
            assert len(h) < 5

    def fu():
        from fights.furye import rules as F
        s, _, _ = F.outcome(F.start(), 1, {1: 16 + F.VENTRUE})
        assert s.at(1).type == F.VENTRUE
        a = F.plan(s)
        assert a and F.cast(s, *a[0]).pa < 4
        return ", ".join(F.SPELLS[x] for x, _ in a)

    for n, f in (("Rainikrone", rk), ("Bolgrot", bg), ("Minogolem", mg), ("Grougalorasalar", gr), ("Ocre d'ambre", am), ("Jardin", ja), ("Malédiction de Crâ", cr), ("Vulbis", vu), ("Furye", fu)):
        check(n, f)
    Path(path).write_text(("OK\n" if ok else "ÉCHEC\n") + "\n".join(lines) + "\n", encoding="utf-8")
    return 0 if ok else 1


def main():
    if "--selftest" in sys.argv:
        i = sys.argv.index("--selftest")
        sys.exit(selftest(sys.argv[i + 1] if len(sys.argv) > i + 1 else "selftest.txt"))
    app = QApplication(sys.argv[:1])
    app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet(QSS)
    if (icons.ASSETS / "app_icon.png").exists():      # fenêtres, barre des tâches et Dock (Mac)
        from PyQt6.QtGui import QIcon
        app.setWindowIcon(QIcon(str(icons.ASSETS / "app_icon.png")))
    ctl = Controller(app)

    def crash(t, v, tb):                 # sans cela, PyQt ferme l'appli à la moindre erreur non prévue
        log_error("".join(traceback.format_exception(t, v, tb)))
        ctl.say(f"Erreur : {v} (détail dans erreurs.log)")
    sys.excepthook = crash
    code = app.exec()
    if ctl.solving is not None:
        ctl.solving.wait(3000)
    os._exit(code)              # les écouteurs pynput ne doivent pas retenir le processus


if __name__ == "__main__":
    main()
