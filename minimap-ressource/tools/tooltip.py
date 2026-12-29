"""
Détection de l'infobulle de ressource de Dofus 3 (survol/clic d'un élément récoltable).

Principe (mesuré sur captures réelles, voir __main__) :
- le panneau est un rectangle arrondi violet sombre quasi uniforme (gris < 75,
  G-R < 8, B-G > 5 — valeurs mesurées jour et nuit) ;
- la ligne du bas donne l'état par sa COULEUR : texte bleu = disponible (verbe :
  Couper / Faucher / Miner / Cueillir), texte rouge-orange = « Épuisé » (déjà récolté) ;
- le nom de la ressource est en blanc gras en haut : read_name() le lit par OCR Windows
  (WinRT, local) ; None si l'OCR est indisponible (ex. macOS) ou si la lecture échoue.

Lecture seule : rien n'est envoyé au jeu, aucune interaction.
"""
import cv2
import numpy as np


def find_tooltips(bgr, near=None, radius=400, limit=4):
    """Rectangles (x, y, w, h) des panneaux candidats, du plus grand au plus petit.

    near : (x, y) position du curseur pour limiter la recherche (None = image entière).
    La géométrie est calée sur les infobulles réelles mesurées (78-142 x 70-76 px) :
    elle écarte une partie des faux positifs (barre du haut, fragments du chat), le
    reste est filtré par l'OCR du nom côté harvest.

    Le panneau est violet sombre (B > G ≈ R) : mesuré sur captures jour ET nuit,
    G-R ≈ 0-3 et B-G ≈ 13-21. Le décor nocturne (eau turquoise) a G-R ≈ 11-22 :
    c'est G-R qui distingue panneau et décor, pas |B-G| (les deux se recouvrent,
    ce qui fusionnait le panneau avec le fond la nuit en une seule composante).
    """
    blur = cv2.GaussianBlur(bgr, (5, 5), 0)
    b, g, r = (c.astype(int) for c in cv2.split(blur))
    gray = cv2.cvtColor(blur, cv2.COLOR_BGR2GRAY)
    mask = ((gray < 75) & (g - r < 8) & (b - g > 5)).astype(np.uint8)
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    cands = []
    for i in range(1, n):
        x, y, w, h, area = (int(v) for v in stats[i])
        if not (50 <= w <= 300 and 40 <= h <= 140 and area > 1500):
            continue
        if area / (w * h) < 0.5:                      # rectangle plein, pas un décor étalé
            continue
        if not (0.7 <= w / h <= 5.0):                 # infobulle : plus large que haute
            continue
        if near is not None:
            if abs(x + w / 2 - near[0]) > radius or abs(y + h / 2 - near[1]) > radius:
                continue
        cands.append((x, y, w, h, area))
    cands.sort(key=lambda c: -c[4])
    return [c[:4] for c in cands[:limit]]


def find_tooltip(bgr, near=None, radius=400):
    """Rectangle (x, y, w, h) du plus grand panneau candidat, ou None."""
    r = find_tooltips(bgr, near=near, radius=radius, limit=1)
    return r[0] if r else None


def bottom_state(bgr, rect):
    """'epuise' ou 'disponible' selon la couleur du texte de la ligne du bas (None si illisible).

    Seuils mesurés sur captures réelles : verbe bleu B-R ≈ +40, « Épuisé » rouge R-B ≈ +115.
    Un texte ni bleu ni rouge (blanc, jaune, gris) n'est pas une ligne d'état d'infobulle :
    cela écarte les faux panneaux (décor, barre du haut, chat)."""
    x, y, w, h = rect
    band = bgr[y + int(0.68 * h):y + int(0.98 * h), x:x + w]
    gray = cv2.cvtColor(band, cv2.COLOR_BGR2GRAY)
    txt = gray > 110
    if txt.sum() < 30:
        return None
    b, _, r = band[txt].mean(axis=0)
    if r - b >= 60:
        return "epuise"
    if b - r >= 25:
        return "disponible"
    return None


_OCR_ENGINE = None


def _ocr_engine():
    """Moteur OCR Windows (WinRT, 100 % local), initialisé une fois ; None si indisponible."""
    global _OCR_ENGINE
    if _OCR_ENGINE is None:
        try:
            from winrt.windows.media.ocr import OcrEngine
            from winrt.windows.globalization import Language
            _OCR_ENGINE = (OcrEngine.try_create_from_language(Language("fr"))
                           or OcrEngine.try_create_from_user_profile_languages() or False)
        except Exception:
            _OCR_ENGINE = False
    return _OCR_ENGINE or None


def read_name(bgr, rect):
    """Nom de la ressource (ligne du haut, blanc gras) lu par OCR Windows ; None si illisible."""
    engine = _ocr_engine()
    if engine is None:
        return None
    import asyncio
    from winrt.windows.graphics.imaging import SoftwareBitmap, BitmapPixelFormat
    x, y, w, h = rect
    band = bgr[y + int(0.02 * h):y + int(0.45 * h), x + 2:x + w - 2]
    if band.size == 0:
        return None
    band = cv2.resize(band, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    bgra = cv2.cvtColor(band, cv2.COLOR_BGR2BGRA)
    bh, bw = bgra.shape[:2]

    async def _recognize():
        bmp = SoftwareBitmap.create_copy_from_buffer(bgra.tobytes(), BitmapPixelFormat.BGRA8, bw, bh)
        return await engine.recognize_async(bmp)

    try:
        res = asyncio.run(_recognize())
        return (res.text or "").strip() or None
    except Exception:
        return None


if __name__ == "__main__":
    import sys
    for p in sys.argv[1:]:
        img = cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            print(p, "-> image illisible")
            continue
        rect = find_tooltip(img)
        state = bottom_state(img, rect) if rect else None
        print(f"{p.split('/')[-1]} -> panneau={rect} état={state}")
