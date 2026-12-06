"""Dessins posés sur la carte du jeu : cases, numéros, et bande du tour.

Principes : seulement les cases utiles, un contour rentré (il ne touche pas la bordure du jeu), une forme par rôle,
et le numéro sur la pointe haute de la case pour laisser voir ce qu'elle contient. Rien n'est dessiné sur l'interface du jeu.
"""
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPainterPath, QPen, QPolygonF

import i18n
import icons
from fights import base

CYAN, CREAM, PINK, WARN, OK, AMBER, MUTED = "#4fd8e6", "#f1e9d2", "#ff8fdc", "#ff7864", "#8dffb0", "#ffb055", "#b6b4b2"
DARK = QColor(19, 17, 15, 190)
INSET = 0.82
SIMPLE = {base.ME, base.TARGET, base.LAND, base.NEXT, base.GOAL, base.WALL}


def font(px, bold=True):
    f = QFont("Segoe UI")
    f.setPixelSize(max(9, int(px)))
    f.setWeight(QFont.Weight.Bold if bold else QFont.Weight.Normal)
    return f


def diamond(x, y, w, h, k=INSET):
    return QPolygonF([QPointF(x, y - h / 2 * k), QPointF(x + w / 2 * k, y), QPointF(x, y + h / 2 * k),
                      QPointF(x - w / 2 * k, y)])


def _stroke(p, shape, col, width, style=Qt.PenStyle.SolidLine):
    """Trait coloré sur un liseré sombre : lisible sur un sol clair comme sur un sol foncé."""
    p.setBrush(Qt.BrushStyle.NoBrush)
    for c, w in ((DARK, width + 2), (QColor(col), width)):
        p.setPen(QPen(c, w, style if c is not DARK else Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.drawPath(shape)


def _closed(poly):
    path = QPainterPath()
    path.addPolygon(poly)
    path.closeSubpath()
    return path


def _corners(poly, f=0.26):
    path = QPainterPath()
    for i in range(4):
        a, v, b = poly[i - 1], poly[i], poly[(i + 1) % 4]
        path.moveTo(v + (a - v) * f)
        path.lineTo(v)
        path.lineTo(v + (b - v) * f)
    return path


def _hatch(p, poly, col):
    """Hachures parallèles à un côté du losange."""
    a, b, c, d = (poly[i] for i in range(4))
    p.setPen(QPen(QColor(col), 1.3))
    for t in (0.2, 0.4, 0.6, 0.8):
        p.drawLine(a + (b - a) * t, d + (c - d) * t)


def cell(p, kind, x, y, w, h):
    poly = diamond(x, y, w, h)
    shape, z = _closed(poly), min(1.6, max(0.8, h / 32))
    if kind == base.TARGET:
        p.fillPath(shape, QColor(79, 216, 230, 85))
        _stroke(p, shape, CYAN, 2.6 * z)
    elif kind == base.NEXT:
        p.fillPath(shape, QColor(241, 233, 210, 28))
        _stroke(p, shape, CREAM, 1.5 * z)
    elif kind == base.LAND:
        _stroke(p, _closed(diamond(x, y, w, h, 0.6)), PINK, 1.8 * z)
    elif kind == base.DANGER:
        _hatch(p, poly, WARN)
        _stroke(p, _corners(poly, 0.2), WARN, 1.3 * z)
    elif kind == base.ME:
        _stroke(p, shape, "#ffffff", 1.2 * z, Qt.PenStyle.DotLine)
    elif kind == base.GOAL:
        p.fillPath(shape, QColor(141, 255, 176, 40))
        _stroke(p, shape, OK, 1.7 * z)
    elif kind == base.WALL:
        _hatch(p, poly, AMBER)
        _stroke(p, shape, AMBER, 1.7 * z)
    else:
        _stroke(p, _corners(poly, 0.2), MUTED, 1.2 * z)


def memo(p, m, x, y, w, h):
    """Pastille de mémoire posée au sol : une lettre, sans contour de case."""
    r = min(13, max(7, h * 0.28))
    if m.label == "·":
        p.setPen(QPen(DARK, 1.5))
        p.setBrush(QColor(m.color))
        p.drawEllipse(QPointF(x, y), r * 0.4, r * 0.4)
    else:
        badge(p, x, y, m.label, m.color, r, True)


def badge(p, x, y, s, col, r, solid=False):
    f = font(r * 1.25)
    w = max(2 * r, QFontMetricsF(f).horizontalAdvance(s) + r)
    box = QRectF(x - w / 2, y - r, w, 2 * r)
    p.setPen(QPen(QColor(icons.INK if solid else col), 1.4))
    p.setBrush(QColor(col) if solid else QColor(19, 17, 15, 230))
    p.drawRoundedRect(box, r, r)
    p.setPen(QColor(icons.INK if solid else col))
    p.setFont(f)
    p.drawText(box, Qt.AlignmentFlag.AlignCenter, s)


def link(p, a, b, col, h):
    """Trait arqué et pointillé, qui s'arrête avant les deux cases."""
    d = b - a
    n = (d.x() ** 2 + d.y() ** 2) ** 0.5
    if n < 1:
        return
    u = d / n
    a, b = a + u * (h * 0.45), b - u * (h * 0.45)
    path = QPainterPath(a)
    path.quadTo((a + b) / 2 + QPointF(0, -h * 0.6), b)
    _stroke(p, path, col, 1.6, Qt.PenStyle.DashLine)


def marks(p, step, xy, w, h, detail):
    """Toutes les marques d'une étape, puis les numéros par-dessus."""
    shown = [m for m in step.marks if detail or m.kind in SIMPLE]
    me = next((m for m in shown if m.kind == base.ME), None)
    tgt = next((m for m in shown if m.kind == base.TARGET), None)
    land = next((m for m in shown if m.kind == base.LAND), None)
    if me and tgt:
        link(p, QPointF(*xy(me.cell)), QPointF(*xy(tgt.cell)), CYAN, h)
    if land and tgt:
        link(p, QPointF(*xy(tgt.cell)), QPointF(*xy(land.cell)), PINK, h)
    busy, tags = {m.cell for m in shown if m.kind == base.TARGET}, {}
    rank = [base.INFO, base.DANGER, base.WALL, base.GOAL, base.NEXT, base.ME, base.LAND, base.TARGET]
    for m in sorted(shown, key=lambda m: rank.index(m.kind) if m.kind in rank else 0):
        if m.kind == base.MEMO:
            memo(p, m, *xy(m.cell), w, h)
            continue
        if not (m.kind == base.NEXT and m.cell in busy):
            cell(p, m.kind, *xy(m.cell), w, h)
        if m.label:
            tags.setdefault(m.cell, []).append(m)
    r = min(14, max(8, h * 0.28))
    cols = {base.TARGET: CYAN, base.NEXT: CREAM, base.LAND: PINK, base.GOAL: OK, base.WALL: AMBER}
    for c, ms in tags.items():
        ms.sort(key=lambda m: rank.index(m.kind) if m.kind in rank else 0, reverse=True)
        x, y = xy(c)
        x -= (len(ms) - 1) * r * 1.2
        for m in ms:
            badge(p, x, y - h * INSET / 2 - r * 0.2, m.label, cols.get(m.kind, MUTED), r, m.kind == base.TARGET)
            x += r * 2.4


def turn_acts(ctl):
    """[(icône, texte, courante ?)] : ce qu'il reste à faire ce tour-ci."""
    st = ctl.current_step()
    if st is None:
        return [], 0
    if st.end_turn_before and not ctl.turn_ack:
        return [("pass", i18n.t("hud_pass_turn"), True)] + [(k, i18n.tr_text(t), False) for k, t in st.acts], 0
    out = [(k, i18n.tr_text(t), k != "pass" or len(st.acts) == 1) for k, t in st.acts]
    for nx in ctl.steps[ctl.step_idx + 1:]:
        if st.ends_turn or nx.new_plan:
            break
        if nx.end_turn_before:
            out.append(("pass", i18n.t("hud_pass"), False))
            break
        out += [(k, i18n.tr_text(t), False) for k, t in nx.acts]
        st = nx
    cut = 6
    return out[:cut], max(0, len(out) - cut)


def free_spot(size, cells, soft, w, h, blocks):
    """Place de la bande qui cache le moins de cases du plan : (centre x, haut y) en fractions."""
    sw, sh = size
    z = min(1.25, max(0.72, sh / 1080))
    bw, bh = min(sw * 0.9, 640 * z), 180 * z
    def hits(box, pts):
        return sum(box.intersects(QRectF(x - w / 2, y - h * 1.2, w, h * 1.8)) for x, y in pts)

    best, best_n = (0.5, 0.02), 10 ** 9
    for fy in (0.02, 0.2, 0.45, max(0.02, 0.84 - bh / sh)):        # le bas de l'écran reste libre
        for fx in (0.5, 0.0, 1.0):
            left = min(max(4, fx * sw - bw / 2), sw - bw - 4)
            box = QRectF(left, fy * sh, bw, bh)
            n = 10 * hits(box, cells) + hits(box, soft)
            n += 1000 * sum(box.intersects(QRectF(b)) for b in blocks)
            if n < best_n:
                best, best_n = (fx, fy), n
    return best


def strip(p, ctl, size, pos, detail, why):
    """Bande du tour. pos : (centre x, haut y) en fraction de l'écran. Renvoie son rectangle."""
    st = ctl.current_step()
    sw, sh = size
    z = min(1.25, max(0.72, sh / 1080))
    pad, gap = 12 * z, 7 * z
    acts, more = turn_acts(ctl)
    chips, x = [], 0.0
    num = 0
    for k, t, now in acts:
        f = font((16 if now else 13) * z, now)
        ic = (30 if now else 22) * z
        if k not in ("pass", "read", "win"):
            num += 1
            t = f"{num}  {t}" if len(acts) > 1 else t
        dirs = [c for c in t if c in icons.VEC]
        t = "".join(c for c in t if c not in icons.VEC).rstrip()
        ar = (20 if now else 15) * z
        w = ic + QFontMetricsF(f).horizontalAdvance(t) + 24 * z + len(dirs) * (ar + 5 * z)
        chips.append((k, t, now, f, ic, x, w, dirs, ar))
        x += w + gap
    if more:
        f = font(13 * z)
        t = f"+{more}"
        chips.append((None, t, False, f, 0, x, QFontMetricsF(f).horizontalAdvance(t) + 8 * z, [], 0))
        x += chips[-1][6] + gap
    chips_w = max(0, x - gap)
    line = i18n.tr_text(st.text) if st.acts else f"{i18n.tr_text(st.title)} · {i18n.tr_text(st.text)}"
    if st.end_turn_before and not ctl.turn_ack:
        line = i18n.t("hud_end_first") + line
    rows = [(line, font(15 * z), CREAM)]
    stats = [(i18n.tr_text(a), i18n.tr_text(b), col) for a, b, col in ctl.fight.hud(st, ctl.step_idx)] if detail else []
    if detail and why and st.why:
        rows.append((i18n.tr_text(st.why), font(13 * z, False), MUTED))
    fs, fv = font(12 * z, False), font(15 * z)
    stat_w = [QFontMetricsF(fs).horizontalAdvance(a) + QFontMetricsF(fv).horizontalAdvance(b) + 6 * z
              for a, b, _ in stats]
    total = sum(stat_w) + 18 * z * max(0, len(stats) - 1)
    inner = min(sw - 4 * pad, max(chips_w, total, min(620 * z, max(QFontMetricsF(f).horizontalAdvance(t) + 4
                                                                      for t, f, _ in rows))))
    ch = 44 * z if chips else 0
    flag = int(Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignHCenter)
    hs = [QFontMetricsF(f).boundingRect(QRectF(0, 0, inner, 999), flag, t).height() for t, f, _ in rows]
    scale = min(1.0, inner / chips_w) if chips_w else 1.0
    lines, cur = [], []                                   # les chiffres passent à la ligne s'il le faut
    for s, w in zip(stats, stat_w):
        if cur and sum(c[1] for c in cur) + w + 18 * z * len(cur) > inner:
            lines.append(cur)
            cur = []
        cur.append((s, w))
    if cur:
        lines.append(cur)
    height = pad * 2 + ch + sum(hs) + gap * len(hs) + len(lines) * 24 * z
    w = inner + 2 * pad
    left = min(max(4, pos[0] * sw - w / 2), max(4, sw - w - 4))
    top = min(max(4, pos[1] * sh), max(4, sh - height - 4))
    box = QRectF(left, top, w, height)
    th = ctl.theme() if hasattr(ctl, "theme") else None
    _, bg0, bg1, bd, _b0, _b1, p0, p1, pbd, ttl, _stp, acc, *_ = (
        th or ("", "#1f1d1b", "#161412", "#3b3937", "", "", "#158f96", "#0b5159", "#7cf7ff", CREAM, CYAN, CYAN))
    # Bannière anthracite sobre façon Dofus 3 / Eternaris (seule l'action active prend la teinte du combat)
    grad = QLinearGradient(0, box.top(), 0, box.bottom())
    c_top, c_bot = QColor(bg0), QColor(bg1)
    c_top.setAlpha(240)
    c_bot.setAlpha(248)
    grad.setColorAt(0.0, c_top)
    grad.setColorAt(1.0, c_bot)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(grad)
    p.drawRoundedRect(box, 10, 10)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(102, 100, 98, 45), 1.0))
    p.drawRoundedRect(box.adjusted(3.0, 3.0, -3.0, -3.0), 7.5, 7.5)
    p.setPen(QPen(QColor(bd), 1.7))
    p.drawRoundedRect(box, 10, 10)
    p.setPen(QPen(QColor(bg1), 0.9))
    p.setBrush(QColor("#82807e"))
    for rx, ry in ((box.left() + 6.5, box.top() + 6.5), (box.right() - 6.5, box.top() + 6.5),
                   (box.left() + 6.5, box.bottom() - 6.5), (box.right() - 6.5, box.bottom() - 6.5)):
        p.drawPolygon(diamond(rx, ry, 4.8, 4.8, 1.0))
    p.save()
    p.translate(left + pad + (inner - chips_w * scale) / 2, top + pad + ch / 2)
    p.scale(scale, scale)
    for k, t, now, f, ic, x, cw, dirs, ar in chips:
        r = QRectF(x, -(20 if now else 16) * z, cw, (40 if now else 32) * z)
        if k:
            if now:
                cg = QLinearGradient(0, r.top(), 0, r.bottom())
                cg0, cg1 = QColor(p0), QColor(p1)
                cg0.setAlpha(240)
                cg1.setAlpha(240)
                cg.setColorAt(0.0, cg0)
                cg.setColorAt(1.0, cg1)
                p.setPen(QPen(QColor(pbd), 1.75))
                p.setBrush(cg)
                p.drawRoundedRect(r, 7, 7)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 30))
                p.drawRoundedRect(QRectF(r.left() + 1.5, r.top() + 1.5, r.width() - 3.0, r.height() * 0.42), 5.5, 5.5)
            else:
                p.setPen(QPen(QColor("#383634"), 1.0))
                p.setBrush(QColor(19, 17, 15, 195))
                p.drawRoundedRect(r, 7, 7)
            icons.draw(p, k, x + 7 * z + ic / 2, 0, ic)
        p.setFont(f)
        p.setPen(QColor("#ffffff" if now else "#dfdcd5"))
        p.drawText(r.adjusted(ic + 14 * z if k else 0, 0, 0, 0),
                   Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, t)
        ax = r.left() + ic + 18 * z + QFontMetricsF(f).horizontalAdvance(t) + ar / 2
        for ch1 in dirs:
            icons.arrow(p, ch1, ax, 0, ar, pbd if now else "#dfdcd5")
            ax += ar + 5 * z
    p.restore()
    if ch > 0:
        sy = top + pad + ch + gap * 0.45
        sep = QLinearGradient(left + pad + 12, sy, left + w - pad - 12, sy)
        sep.setColorAt(0.0, QColor(0, 0, 0, 0))
        sep.setColorAt(0.2, QColor(bd))
        sep.setColorAt(0.5, QColor(acc))
        sep.setColorAt(0.8, QColor(bd))
        sep.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(QPen(sep, 1.0))
        p.drawLine(QPointF(left + pad + 12, sy), QPointF(left + w - pad - 12, sy))
    y = top + pad + ch + gap
    for i, ((t, f, col), hh) in enumerate(zip(rows, hs)):
        p.setFont(f)
        p.setPen(QColor(col))
        p.drawText(QRectF(left + pad, y, inner, hh + 2), flag, t)
        y += hh + gap
        if i == 0:
            for ln in lines:
                x = left + pad + (inner - sum(c[1] for c in ln) - 18 * z * (len(ln) - 1)) / 2
                for (a, b, col2), wd in ln:
                    p.setFont(fs)
                    p.setPen(QColor(MUTED))
                    wa = QFontMetricsF(fs).horizontalAdvance(a)
                    p.drawText(QRectF(x, y, wa + 4, 20 * z), Qt.AlignmentFlag.AlignVCenter, a)
                    p.setFont(fv)
                    p.setPen(QColor(col2 or "#ffffff"))
                    p.drawText(QRectF(x + wa + 6 * z, y, wd, 20 * z), Qt.AlignmentFlag.AlignVCenter, b)
                    x += wd + 18 * z
                y += 24 * z
    return box
