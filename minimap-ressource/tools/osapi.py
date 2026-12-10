"""
Ce qui dépend du système : trouver la fenêtre de Dofus, capturer l'écran, lire la souris.

Tout est en lecture : position et taille de la fenêtre, nom du programme qui la possède,
image de l'écran, position du curseur et état du bouton gauche. Rien n'est envoyé au jeu,
aucun crochet, aucune lecture de sa mémoire.

game_window() -> (id, titre, [x, y, l, h], au premier plan) ou None
    Rectangle dans les unités de l'écran du système (Windows : px physiques ; macOS : points).
cursor() -> (x, y, bouton gauche enfoncé), mêmes unités.
Grabber().grab(x, y, l, h) -> image BGR (px physiques) ou None s'il n'y a pas de nouvelle image.
"""
import os
import sys

import numpy as np

WINDOWS = sys.platform == "win32"
MAC = sys.platform == "darwin"


def log(msg):
    print(msg, file=sys.stderr, flush=True)


# ===================================================================== Windows
if WINDOWS:
    import ctypes
    import ctypes.wintypes as wt

    user32 = ctypes.windll.user32
    _PROC = {}

    def setup_process():
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)     # coordonnées en px physiques
        except Exception:
            pass

    def _process_name(hwnd):
        if hwnd in _PROC:                                     # lu une seule fois par fenêtre
            return _PROC[hwnd]
        pid = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        k32 = ctypes.windll.kernel32
        name = ""
        h = k32.OpenProcess(0x1000, False, pid.value)         # PROCESS_QUERY_LIMITED_INFORMATION
        if h:
            try:
                buf = ctypes.create_unicode_buffer(1024)
                n = wt.DWORD(1024)
                if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
                    name = os.path.basename(buf.value)
            finally:
                k32.CloseHandle(h)
        _PROC[hwnd] = name
        return name

    def game_window():
        found = []
        buf = ctypes.create_unicode_buffer(256)

        @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
        def cb(hwnd, _):
            if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                return True
            user32.GetClassNameW(hwnd, buf, 256)
            if buf.value != "UnityWndClass":                  # fenêtre de jeu Unity seulement
                return True
            user32.GetWindowTextW(hwnd, buf, 256)
            title = buf.value
            # le titre est celui du personnage : on reconnaît Dofus par le nom de son programme
            if _process_name(hwnd).lower() == "dofus.exe":
                found.append((hwnd, title))
            return True

        user32.EnumWindows(cb, 0)
        if not found:
            return None
        fg = user32.GetForegroundWindow()
        hwnd, title = next((f for f in found if f[0] == fg), found[0])
        rc = wt.RECT()
        user32.GetClientRect(hwnd, ctypes.byref(rc))
        pt = wt.POINT(0, 0)
        user32.ClientToScreen(hwnd, ctypes.byref(pt))
        return hwnd, title, [pt.x, pt.y, rc.right, rc.bottom], hwnd == fg

    def cursor():
        pt = wt.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        return pt.x, pt.y, bool(user32.GetAsyncKeyState(0x01) & 0x8000)

    class Grabber:
        """DXGI (dxcam) : l'image arrive dès que l'écran est recomposé (~0,1 ms) ; sinon mss."""

        def __init__(self):
            self.cam, self.sct, self.bounds = None, None, None
            try:
                import dxcam
                self.cam = dxcam.create(output_color="BGR")
                self.bounds = (0, 0, self.cam.width, self.cam.height)
            except Exception as e:
                log(f"dxcam indisponible ({e}), capture mss")

        def grab(self, x, y, w, h):
            if self.cam is not None:
                bx0, by0, bx1, by1 = self.bounds
                if x >= bx0 and y >= by0 and x + w <= bx1 and y + h <= by1:   # écran principal
                    f = self.cam.grab(region=(x, y, x + w, y + h))
                    return None if f is None else np.ascontiguousarray(f)
            if self.sct is None:
                import mss
                self.sct = mss.mss()
            shot = self.sct.grab({"left": x, "top": y, "width": w, "height": h})
            return np.ascontiguousarray(np.asarray(shot)[:, :, :3])

# ===================================================================== macOS
elif MAC:
    import Quartz
    from AppKit import NSWorkspace

    def setup_process():
        pass

    def _is_dofus(owner):
        return (owner or "").lower().startswith("dofus")

    def game_window():
        opts = Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements
        wins = Quartz.CGWindowListCopyWindowInfo(opts, Quartz.kCGNullWindowID) or []
        found = []
        for w in wins:
            if not _is_dofus(w.get("kCGWindowOwnerName")) or w.get("kCGWindowLayer", 0) != 0:
                continue
            b = w.get("kCGWindowBounds") or {}
            if b.get("Width", 0) < 200 or b.get("Height", 0) < 200:
                continue
            found.append((w.get("kCGWindowNumber"), w.get("kCGWindowName") or "Dofus",
                          [int(b["X"]), int(b["Y"]), int(b["Width"]), int(b["Height"])],
                          w.get("kCGWindowOwnerPID")))
        if not found:
            return None
        front = NSWorkspace.sharedWorkspace().frontmostApplication()
        fpid = front.processIdentifier() if front else None
        wid, title, rect, pid = next((f for f in found if f[3] == fpid), found[0])
        return wid, title, rect, pid == fpid

    def cursor():
        p = Quartz.CGEventGetLocation(Quartz.CGEventCreate(None))
        down = Quartz.CGEventSourceButtonState(Quartz.kCGEventSourceStateCombinedSessionState,
                                               Quartz.kCGMouseButtonLeft)
        return int(p.x), int(p.y), bool(down)

    class Grabber:
        """mss (CoreGraphics). Sur écran Retina l'image est en px physiques (2× les points) :
        serve() en tient compte. Il faut l'autorisation « Enregistrement de l'écran »."""

        def __init__(self):
            import mss
            self.sct = mss.mss()

        def grab(self, x, y, w, h):
            shot = self.sct.grab({"left": x, "top": y, "width": w, "height": h})
            return np.ascontiguousarray(np.asarray(shot)[:, :, :3])

# ===================================================================== autres
else:
    def setup_process():
        pass

    def game_window():
        return None

    def cursor():
        return 0, 0, False

    class Grabber:
        def grab(self, x, y, w, h):
            return None
