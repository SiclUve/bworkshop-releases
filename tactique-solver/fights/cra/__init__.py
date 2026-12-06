"""Le destin de Kalisthe : 4 suites d'élémentaires face à la Malédiction de Crâ. Après un Contrôle, le joueur indique où la
Malédiction est passée, sauf quand ses cycles le disent déjà."""
from dataclasses import replace

from PyQt6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QSpinBox

from .. import base
from ..base import Mark, Step
from . import rules as C, solver as S

COL = ("#3f9dff", "#ff8a3c", "#b9f3e2", "#a8743f")
OUT, STRIP = "#3c3a44", "#5b6b3a"
ROW_ME, ROW_BOSS = C.ROWS + 1, -2


class Cra(base.Fight):
    key = "cra"
    title = "Malédiction de Crâ"
    rows, cols = C.H, C.W
    help = ("1. Calibrez une fois (élémentaires extrêmes gauche → droite) puis F6.\n"
            "2. Quand demandé : choisissez les 4 chiffres romains de la Malédiction (ou F10 dessus).\n"
            "3. Erreur de placement : F10 sur votre case ou un élémentaire.")
    calib_refs = ((C.rc(C.ROWS - 1, 0), "l'élémentaire le plus à GAUCHE"), (C.rc(0, C.COLS - 1), "l'élémentaire le plus à DROITE"))
    calib_fit = False

    def __init__(self, ctl):
        super().__init__(ctl)
        self.s = C.State()
        self.ask = None                  # {"opts": colonnes possibles}
        self.past = []
        self.sp, self.lbl, self.silent = {}, None, False
        self.cb = None

    # -- plateau
    def playable(self, r, c):
        r, c = C.of((r, c))
        return 0 <= c < C.COLS and (0 <= r < C.ROWS or r in (ROW_ME, ROW_BOSS))

    def colors(self, s):
        out = {C.rc(i // C.COLS, i % C.COLS): COL[v] if v < 4 else OUT for i, v in enumerate(s.grid)}
        for c in range(C.COLS):
            out[C.rc(ROW_ME, c)] = out[C.rc(ROW_BOSS, c)] = STRIP
        return out

    def board_colors(self):
        return self.colors(self.s)

    @staticmethod
    def base_marks(s):
        out = [Mark(C.rc(ROW_ME, s.me), base.ME)]
        if s.boss is not None:
            out.append(Mark(C.rc(ROW_BOSS, s.boss), base.INFO))
        return out

    def board_marks(self):
        return self.base_marks(self.s)

    def keep_clear(self):
        return [C.rc(0, c) for c in range(C.COLS)] + [C.rc(ROW_BOSS, c) for c in range(C.COLS)]

    # -- saisie
    def build_controls(self, lay):
        row = QHBoxLayout()
        for k, n, lo, hi in (("pv", "PV", 1, C.PV), ("pa", "PA", 0, C.PA), ("pm", "PM", 0, C.PM), ("reach", "Portée", 2, C.CAP)):
            w = QSpinBox()
            w.setRange(lo, hi)
            w.valueChanged.connect(lambda v, k=k: self.set_val(k, v))
            self.sp[k] = w
            row.addWidget(QLabel(n))
            row.addWidget(w)
        b = QPushButton("⌫")
        b.setToolTip("Revenir avant la dernière réponse ou correction")
        b.clicked.connect(lambda: self.ctl.guard(self.undo))
        row.addWidget(b)
        lay.addLayout(row)
        row = QHBoxLayout()
        self.cb = QComboBox()
        self.cb.addItem("pas lues", None)
        for t in sorted(C.ICONS):
            self.cb.addItem(t, C.ICONS[t])
        self.cb.setToolTip("Les 4 chiffres romains au-dessus de la Malédiction, de gauche à droite : ils donnent ses 8 prochaines cases")
        self.cb.currentIndexChanged.connect(lambda _i: self.ctl.guard(self.set_icons))
        row.addWidget(QLabel("Chiffres au-dessus d'elle"))
        row.addWidget(self.cb, 1)
        lay.addLayout(row)
        self.lbl = QLabel("")
        self.lbl.setWordWrap(True)
        lay.addWidget(self.lbl)
        self.show()

    def show(self, s=None):
        if self.lbl is None:
            return
        s = s or self.s
        self.silent = True
        for k, w in self.sp.items():
            w.setValue(getattr(s, k))
        self.cb.setCurrentIndex(max(0, self.cb.findData(s.orders[0])) if len(s.orders) == 1 else 0)
        self.silent = False
        t = "Suites faites : " + (", ".join(C.NAMES[e] for e in sorted(s.done)) or "aucune") + f" ({len(s.done)}/4)"
        if not s.orders:
            t += " · déplacements différents des données du jeu : je les suppose au hasard"
        self.lbl.setText(t)

    def current(self):
        st = self.ctl.current_step()
        return st.state if st is not None and st.state is not None else self.s

    def change(self, s):
        self.past.append(self.s)
        self.s, self.ask = s, None
        self.show()

    def set_val(self, k, v):
        if self.silent:
            return
        if self.ctl.solving is not None:
            self.show()
            return
        self.change(replace(self.current(), **{k: v}))
        if self.ctl.steps:
            self.ctl.start_solve()

    def set_icons(self):
        k = self.cb.currentData()
        if self.silent:
            return
        if k is None or self.ctl.solving is not None:
            self.show()
            return
        last = len(self.ctl.steps) - 1
        s = self.ctl.steps[last].state if self.ask and self.ctl.steps and self.ctl.step_idx >= last - 1 else self.current()
        self.change(C.icons(s, k))
        self.ctl.start_solve()

    def undo(self):
        if self.ctl.solving is None and self.past:
            self.s, self.ask = self.past.pop(), None
            self.show()
            self.ctl.start_solve()

    def edit_cell(self, cell, sens):
        r, c = C.of(cell)
        if not self.playable(*cell):
            return False
        planned, s = bool(self.ctl.steps), self.current()
        if r == ROW_BOSS:
            self.boss_at(c, s)
            return False
        if r == ROW_ME:
            self.change(replace(s, me=c))
        else:
            g, i = list(s.grid), r * C.COLS + c
            g[i] = (g[i] + sens) % 8
            self.change(replace(s, grid=tuple(g)))
        return planned

    def boss_at(self, c, s):
        """La Malédiction est en colonne c : réponse à la question posée, ou correction."""
        last = len(self.ctl.steps) - 1
        self.ctl.say("")
        if self.ask and self.ctl.steps and self.ctl.step_idx >= last - 1:
            self.change(C.seen(self.ctl.steps[last].state, c))         # la dernière étape a donc été jouée
        elif s.boss is None:
            self.change(C.seen(s, c))
        elif s.boss == c:
            return
        else:
            free = replace(s, boss=None)
            self.change(C.seen(free if s.tour or s.orders == () else replace(free, orders=tuple(range(24))), c))
        if not self.s.orders:
            self.ctl.say("Cette colonne ne colle pas avec les déplacements prévus : contrôlez-la (⌫ pour revenir).")
        self.ctl.start_solve()

    def confirm(self):
        self.ctl.say("F10 sur la case de la Malédiction, ou clic dans le petit plateau.")

    def resume(self):
        self.s, self.ask = self.current(), None
        self.show()
        return True

    def primary(self, rgb):
        if self.ctl.steps:
            self.resume()
        self.ctl.start_solve()
        return "" if self.geo is not None else "Pas de calibration : le plan n'est montré que dans le panneau."

    def reset(self):
        self.s, self.ask, self.past = C.State(), None, []
        self.show()

    def on_step(self, idx):
        st = self.ctl.steps[idx]
        if st.new_plan:
            self.change(st.state)
            self.ctl.start_solve()
        else:
            self.show(st.state)

    # -- plan
    def solve(self, progress, budget=1.5):
        s, steps, self.ask, casts = self.s, [], None, 0
        while True:
            if s.won():
                steps.append(self.step(s, "Malédiction vaincue 🎉", "Les 4 suites sont faites : le combat se termine.", [], [("win", "Gagné")]))
                break
            if s.boss is None:
                self.question(s, steps, range(C.COLS))
                break
            c = S.arrow_now(s)
            if c is not None:
                s = self.go(s, c, steps)
                hit = sorted(C.flood(s.grid, c))
                e = C.ready(s, c)
                n = C.arrow(s, c)
                marks = [Mark(C.rc(C.ROWS - 1, c), base.TARGET, "1")]
                marks += [Mark(C.rc(*divmod(i, C.COLS)), base.MEMO, "·", COL[e]) for i in hit if i != (C.ROWS - 1) * C.COLS + c]
                steps.append(self.step(s, f"Flèche : suite {C.NAMES[e]}", f"Flèche élémentaire sur l'élémentaire {C.NAMES[e]} 1, juste devant vous.",
                                       marks, [("arrow", "Flèche")], f"Suite {C.NAMES[e]} : {s.pv} → {n.pv} PV.", C.rc(C.ROWS - 1, c)))
                s = n
                continue
            b = S.best_control(s, budget) if s.pv > 1 else None
            if b is None:
                steps.append(self.step(s, "Plus de coup possible", "Plus assez de PV pour un Contrôle : contrôlez les PV et le plateau, sinon "
                                       "le combat est perdu.", [], [("read", "Contrôler")]))
                break
            (r, c), p = b
            s = self.go(s, c, steps)
            x, y = s.grid[r * C.COLS + c], s.grid[s.boss]
            opts = C.next_cols(s)
            n = C.control(s, r, c)
            d = S.dists(S.np.array([n.grid], S.np.int8))[0]
            why = "Échanges qui manqueront : " + ", ".join(f"{C.NAMES[e]} {d[e] if d[e] < 20 else '?'}" for e in range(4) if e not in s.done) + "."
            if x == y:
                why = "Ne change pas le damier : déplace la Malédiction et augmente la portée. " + why
            steps.append(self.step(s, "Contrôle élémentaire",
                                   f"Contrôle élémentaire sur l'élémentaire {C.NAMES[x]} 1 : il échange avec {self.name(y)} devant la Malédiction.",
                                   [Mark(C.rc(r, c), base.TARGET, "1"), Mark(C.rc(0, s.boss), base.LAND)], [("swap", "Contrôle")], why, C.rc(r, c)))
            progress(f"Contrôle prévu, {round(100 * p)} % des parties simulées gagnées…")
            self.odds = p
            s = n
            if len(opts) > 1:
                self.question(s, steps, sorted(opts))
                break
            s = C.seen(s, next(iter(opts)))
            casts += 1
            if casts == 5:
                st = self.step(s, "Suite du plan", "Calcul de la suite…", [], [])
                st.new_plan = True
                steps.append(st)
                break
        msg = f"{len(s.done)}/4 suites, {s.pv} PV."
        if not s.won():
            msg += f" {round(100 * getattr(self, 'odds', 1))} % des suites simulées sont gagnées."
        return steps, msg

    def search_more(self, progress):
        return self.solve(progress, 6.0)

    @staticmethod
    def name(v):
        return f"l'élémentaire {C.NAMES[v]}" if v < 4 else "l'élémentaire éteint"

    def step(self, s, title, text, marks, acts, why="", click=None):
        stats = [("PV", str(s.pv), "#ff9a8a"), ("PA", str(s.pa), "#6fd3ff"), ("PM", str(s.pm), "#8dffb0"),
                 ("Portée", str(s.reach), None), ("Suites", f"{len(s.done)}/4", "#8dffb0")]
        return Step(title, text, self.base_marks(s) + marks, click=click, board=self.colors(s), state=s, acts=acts, why=why, stats=stats)

    def pass_turn(self, s, steps, why):
        st = self.step(s, "Passez votre tour", "Passez votre tour (sans conséquence dans ce combat).", [], [("pass", "Passer")], why)
        st.ends_turn = True
        steps.append(st)
        return replace(s, pa=C.PA, pm=C.PM)

    def go(self, s, c, steps):
        """Se placer en colonne c avec 1 PA : déplacements et fins de tour nécessaires."""
        if s.pa < 1:
            s = self.pass_turn(s, steps, "Plus de PA.")
        while s.me != c:
            if not s.pm:
                s = self.pass_turn(s, steps, "Plus de PM.")
            n = max(-s.pm, min(s.pm, c - s.me))
            to = C.rc(ROW_ME, s.me + n)
            steps.append(self.step(s, "Déplacez-vous", f"Allez sur la case 1 ({abs(n)} PM).", [Mark(to, base.TARGET, "1")],
                                   [("walk", f"Aller ({abs(n)} PM)")], "", to))
            s = replace(s, me=s.me + n, pm=s.pm - abs(n))
        return s

    def question(self, s, steps, opts):
        """Dernière étape : où est passée la Malédiction ?"""
        opts = list(opts)
        st = self.step(s, "Où est la Malédiction ?", "Choisissez dans le panneau les 4 chiffres affichés au-dessus d'elle, ou F10 sur sa case" + ("." if len(opts) == C.COLS else " (une des cases marquées)."),
                       [Mark(C.rc(ROW_BOSS, c), base.NEXT) for c in opts], [("read", "Malédiction")],
                       "" if len(opts) == C.COLS else f"{len(opts)} cases possibles d'après ses cycles.")
        st.ask = True
        self.ask = {"opts": opts}
        steps.append(st)
