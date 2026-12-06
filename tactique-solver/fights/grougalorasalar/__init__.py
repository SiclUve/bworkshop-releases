"""Grougalorasalar : un plan par tour."""
from PyQt6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QSpinBox

import i18n
from .. import base
from ..base import Mark, Step
from . import detect, rules as G

COL2 = {"T": "#4fdcd8", "V": "#7be07b", "J": "#f5d95a", "R": "#ff8b7c"}
COL = {"T": "#35c4c0", "V": "#3fb83f", "J": "#e6b800", "R": "#e0483a"}
CYCLE = [None, "T", "V", "J", "R", "X"]
MODES = ("Piliers (clic : change la couleur)", "Motif central (clic : noir / blanc)", "Ma position (clic)")


class Grougalorasalar(base.Fight):
    key = "grougalorasalar"
    title = "Grougalorasalar (piliers)"
    rows = cols = G.N
    help = ("1. Calibrez une fois (centre de la carte) et réglez vos lancers.\n"
            "2. Sans sort sélectionné, appuyez sur F6 au début de CHAQUE tour.\n"
            "3. Contrôlez les piliers et le motif central (clic si besoin) puis jouez.")
    calib_refs = ((G.CENTER, "le CENTRE de la carte (votre case de départ)"),
                  (None, "le centre d'une autre case, loin sur la droite ou la gauche"))
    can_read_screen = True
    needs_geo = True
    primary_label = "Lire le tour et calculer  (F6)"

    def __init__(self, ctl):
        super().__init__(ctl)
        self.pos = G.CENTER
        self.pillars, self.pattern, self.doubt = {}, {}, []
        self.charges = {s: 2 for s in G.SPELLS}
        self.pa = 10
        saved = ctl.conf.get("groug_blocked") or []
        self.blocked = {tuple(x) for x in saved}
        self.croco = self.dragon = 0
        self.spins, self.mode = {}, None
        self.before = None               # (position, lancers) d'avant « passez votre tour »

    def playable(self, r, c):
        return G.in_room((r, c))

    def board_colors(self):
        out = {}
        for r in range(G.N):
            for c in range(G.N):
                if G.in_room((r, c)):
                    out[r, c] = "#4a3d2a" if (r, c) in G.SURE else "#2b2419"
        for (a, b), v in self.pattern.items():
            out[G.CENTER[0] + a, G.CENTER[1] + b] = "#15110c" if v == "N" else "#f2ead8"
        out.update({p: COL[s] for p, s in self.pillars.items()})
        out.update({p: "#000000" for p in self.blocked})
        return out

    def board_marks(self):
        return [Mark(self.pos, base.ME)]

    def doubtful(self):
        return self.doubt

    def keep_clear(self):
        return list(self.pillars)

    def build_controls(self, lay):
        row = QHBoxLayout()
        for s in G.SPELLS:
            sp = QSpinBox()
            sp.setRange(0, G.MAX_CHARGE)
            sp.setValue(self.charges[s])
            sp.setToolTip(i18n.c("groug_cast_tip", name=G.NAME[s]))
            sp.valueChanged.connect(lambda v, k=s: self.charges.__setitem__(k, v))
            self.spins[s] = sp
            row.addWidget(QLabel(f"<span style='color:{COL[s]}'>{G.NAME[s]}</span>"))
            row.addWidget(sp)
        lay.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel(i18n.c("groug_ap")))
        sp = QSpinBox()
        sp.setRange(1, 20)
        sp.setValue(self.pa)
        sp.valueChanged.connect(lambda v: setattr(self, "pa", v))
        row.addWidget(sp)
        self.mode = QComboBox()
        self.mode.addItems(i18n.c("groug_modes"))
        row.addWidget(self.mode, 1)
        lay.addLayout(row)

    def primary(self, rgb):
        if self.geo is None:
            return "Calibrez d'abord (2 clics)."
        if rgb is None:
            return "Capture d'écran impossible (jeu en plein écran exclusif ?)."
        me = detect.find_player(rgb, self.geo, self.pos, detect.read_pillars(rgb, self.geo, None)[0])
        self.pos = me or self.pos
        self.pillars, d1 = detect.read_pillars(rgb, self.geo, self.pos)
        for p in self.blocked:
            self.pillars.pop(p, None)
        self.pattern, guess, unknown = detect.read_pattern(rgb, self.geo, self.pillars, self.pos)
        cr, cc = G.CENTER
        self.doubt = d1 + [(cr + a, cc + b) for a, b in guess + [u for u in unknown if max(map(abs, u)) <= 1]]
        self.ctl.start_solve()
        msg = f"{len(self.pillars)} piliers, motif de {len(self.pattern)} cases."
        if not me:
            msg += " Position non trouvée : vérifiez le point blanc (mode « Ma position »)."
        if guess:
            msg += f" {len(guess)} case(s) du motif cachée(s), déduite(s) par symétrie (« ? »)."
        if unknown:
            msg += " Autour du motif, des cases cachées restent inconnues : contrôlez-les."
        return msg

    def edit_cell(self, cell, sens):
        if not G.in_room(cell):
            return False
        mode = self.mode.currentIndex() if self.mode else 0
        if mode == 2:
            self.pos = cell
        elif mode == 1:
            off = cell[0] - G.CENTER[0], cell[1] - G.CENTER[1]
            if off == (0, 0):
                return False
            v = {None: "N", "N": "B", "B": None}[self.pattern.get(off)]
            self.pattern.pop(off, None)
            if v:
                self.pattern[off] = v
        else:
            cur = "X" if cell in self.blocked else self.pillars.get(cell)
            v = CYCLE[(CYCLE.index(cur) + sens) % len(CYCLE)]
            self.pillars.pop(cell, None)
            self.blocked.discard(cell)
            if v == "X":
                self.blocked.add(cell)
            elif v:
                self.pillars[cell] = v
            self.ctl.set_conf("groug_blocked", sorted(self.blocked))
        self.doubt = [d for d in self.doubt if d != cell]
        return bool(self.pillars)

    def solve(self, progress):
        self.before = None
        black = {k for k, v in self.pattern.items() if v == "N"}
        white = {k for k, v in self.pattern.items() if v == "B"}
        if not self.pattern or not self.pillars:
            return [], "Il manque le motif central ou les piliers : F6, ou saisie dans le petit plateau."
        ends = G.solve(self.pos, self.pillars, black, white, dict(self.charges), self.pa, frozenset(self.blocked))
        if not ends:
            return [], "Aucune fin de tour sûre avec ces lancers : le dragon avancera d'une case (vérifiez la saisie)."
        e = ends[0]
        steps, p = [], self.pos
        ch = dict(self.charges)
        # fins de tour interdites : la case de départ et le noir du centre
        bad = {self.pos} | {(G.CENTER[0] + a, G.CENTER[1] + b) for a, b in black}

        def stats():
            return [(G.NAME[s], str(ch[s]) if ch[s] == e.charges[s] else f"{ch[s]} → {e.charges[s]}", COL2[s])
                    for s in G.SPELLS]
        for k, cs in enumerate(e.casts):
            what = "sur la case" if cs.spell == "T" else f"sur le pilier {G.COLOR_FR[self.pillars[cs.target]]}"
            marks = [Mark(p, base.ME), Mark(cs.target, base.TARGET, str(k + 1))]
            if cs.dest != cs.target:
                marks.append(Mark(cs.dest, base.LAND, "arrivée"))
            for j, nx in enumerate(e.casts[k + 1:k + 3]):
                marks.append(Mark(nx.target, base.NEXT, str(k + j + 2)))
            marks += [Mark(q, base.DANGER) for q in bad if q != p and q != cs.target]
            if e.cell != cs.dest:
                marks.append(Mark(e.cell, base.GOAL, "fin"))
            steps.append(Step(f"Lancer {k + 1}/{len(e.casts)} : {G.NAME[cs.spell]}",
                              f"{G.NAME[cs.spell]} {what}" + (" (arrêté par un obstacle)" if cs.short else ""),
                              marks, click=cs.target, board=self.board_colors(), state=(p, dict(self.charges)),
                              acts=[(cs.spell, G.NAME[cs.spell])], stats=stats(),
                              why="Hachures rouges : ne finissez pas votre tour là."))
            p = cs.dest
            ch[cs.spell] -= 1
        gain = [G.NAME[self.pillars[q]] for q in e.white] + (["les 4 sorts"] if e.center_white else [])
        marks = [Mark(p, base.ME)] + [Mark(q, base.GOAL, "+1") for q in e.white]
        marks += [Mark((p[0] + a, p[1] + b), base.INFO) for a, b in black]
        steps.append(Step("Passez votre tour ici", "Passez votre tour ici : Crocoburio avance" +
                          (f", recharge : {', '.join(gain)}" if gain else ", sans recharge") +
                          ". Ensuite\u00a0: F6.", marks, board=self.board_colors(), state=("end", e), acts=[("pass", "Passer le tour")],
                          ends_turn=True, stats=stats(), why="Aucun noir du motif (coins gris) ne tombe sur un pilier."))
        return steps, f"{len(ends)} fins de tour sûres, la meilleure est affichée."

    def on_step(self, idx):
        """Arrivé à « passez votre tour » : position et lancers du prochain tour (repris si l'on revient en arrière)."""
        last = len(self.ctl.steps) - 1
        if idx == last and self.ctl.steps[idx].state[0] == "end":
            self.before = self.pos, dict(self.charges)
            e = self.ctl.steps[idx].state[1]
            self.take(e.cell, e.charges)
        else:
            self.back()

    def take(self, pos, charges):
        self.pos = pos
        for s, v in charges.items():
            self.charges[s] = v
            if s in self.spins:
                self.spins[s].setValue(v)

    def back(self):
        if self.before:
            self.take(*self.before)
            self.before = None

    def resume(self):
        """Le plan vaut pour tout le tour : on le refait depuis le début du tour."""
        self.back()
        self.ctl.say("Tour recalculé depuis son début.")
        return True

    def reset(self):
        self.before = None
        self.pos = G.CENTER
        self.pillars, self.pattern, self.doubt = {}, {}, []
