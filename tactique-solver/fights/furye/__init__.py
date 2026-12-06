"""Une âme en colère (Furye, Dofus Turquoise). Après chaque tour, l'appli prévoit où sont les monstres ; le joueur corrige les
cases fausses (F10) et l'appli retient, parmi des milliers de suites simulées, celle qui colle à ces corrections."""
from PyQt6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QSpinBox

from .. import base
from ..base import Mark, Step
from . import detect, rules as F

ICON = ("cyanog", "goemus", "kelpe", "norie", "verak", "recall", "boost", "weaken", "clock", "tear")
COLOR = ("#3f9dff", "#7f8cff", "#3fbf6f", "#ff8a3c", "#d9a53f", "#b9d8ff", "#c94a4a", "#b02f5f", "#8a2be2", "#555060", "#ff2020")
FLOOR, RED = "#3a4652", "#6b2b2b"
WHY = ("Frappe toute sa ligne et toute sa colonne, de plus en plus fort.", "Frappe et retire 1 PM sur sa ligne et sa colonne.",
       "+1 PA par tour tant qu'il vit.", "Explose quand un monstre le tue : à poser au contact d'un monstre.",
       "Bloque le passage et retient les monstres collés à lui.", "Rend 4 PA ce tour-ci (3 de mieux que son coût) : cet esprit ne servait plus.",
       "Version améliorée pendant 2 tours, puis l'esprit meurt.", "Blesse ce monstre et l'empêche presque de faire mal ce tour-ci.",
       "Tous les autres sorts redeviennent disponibles.", "Tue Furye : fin du combat.")
AUTO, NOTHING = "Auto", "Rien"
BRUSH = (AUTO, NOTHING) + F.NAMES[F.VENTRUE:] + F.NAMES[:F.GLOBE]


class Furye(base.Fight):
    key = "furye"
    title = "Furye (Turquoise)"
    rows, cols = F.ROWS, F.COLS
    help = ("1. Calibrez une fois (globe gauche → case rouge droite).\n"
            "2. Au début de chaque tour (après les monstres) : F6.\n"
            "3. Monstre faux ou manquant : F10 sur la case (clic droit = PV).")
    can_read_screen = True
    primary_label = "Lire les monstres  (F6)"
    calib_refs = (((9, 0), "le globe le plus à GAUCHE"), ((0, 4), "la case rouge la plus à DROITE"))
    calib_fit = False

    def __init__(self, ctl):
        super().__init__(ctl)
        self.rec = None                  # (état de départ, mode, cases indiquées, corrections à la main, PA)
        self.s, self.prob, self.bad = None, [0] * 50, 0
        self.past, self.sel, self.silent = [], None, False
        self.brush = self.pa = self.hp = self.lbl = None
        self.fresh()

    def fresh(self):
        self.rec, self.past, self.sel = (F.start(), 1, {}, {}, None), [], None
        self.update()

    def update(self):
        """État supposé, à partir de ce qui est connu."""
        start, mode, want, manual, pa = self.rec
        if mode == 2:
            s, self.prob, self.bad = start.copy(), [0] * 50, 0
        else:
            s, self.prob, self.bad = F.outcome(start, mode, want)
        for c, v in want.items():        # ce que la simulation n'explique pas est imposé
            u = s.at(c)
            if v == 0 and u:
                F.remove(s, c)
            elif v >= 16 and not (u and u.type == v - 16):
                F.put(s, c, v - 16)
            elif v == 1 and not (u and u.foe):
                free = [x for x in s.units() if x.foe and x.cell not in want]
                if free:
                    x = min(free, key=lambda x: sum(abs(a - b) for a, b in zip(x.rc, divmod(c, 5))))
                    F.remove(s, c)
                    x.cell = c
                else:
                    F.put(s, c, F.VENTRUE)
        for c, (kind, hp) in manual.items():
            u = s.at(c)
            if kind is None:
                F.remove(s, c)
            elif u and u.type == kind:
                u.hp = hp
            else:
                F.put(s, c, kind, hp)
        if pa is not None:
            s.pa = pa
        if s.over < 0 and want and any(u.type == F.GLOBE for u in s.units()):
            s.over = 0
        self.s = s
        self.show()

    # -- plateau
    @staticmethod
    def colors(s):
        out = {(r, c): RED if r == 0 else FLOOR for r in range(F.ROWS) for c in range(F.COLS)}
        out.update({u.rc: COLOR[u.type] for u in s.units()})
        return out

    def board_colors(self):
        return self.colors(self.s)

    @staticmethod
    def base_marks(s):
        out = []
        for u in s.units():
            if u.foe:
                out.append(Mark(u.rc, base.DANGER, f"{F.NAMES[u.type][0]}{u.hp}"))
        return out

    def board_marks(self):
        return self.base_marks(self.s)

    def doubtful(self):
        return [divmod(c, 5) for c in range(50) if 15 <= self.prob[c] <= 85 and c not in self.rec[2]]

    # -- saisie
    def build_controls(self, lay):
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("F10 pose"))
        self.brush = QComboBox()
        self.brush.addItems(BRUSH)
        self.brush.setToolTip("Auto : monstre en trop ou qui manque. Sinon, ce qu'il y a vraiment sur la case.")
        row1.addWidget(self.brush, 1)
        b = QPushButton("⌫")
        b.setToolTip("Annuler la dernière correction ou revenir au tour précédent")
        b.clicked.connect(lambda: self.ctl.guard(self.undo))
        row1.addWidget(b)
        lay.addLayout(row1)
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("PA"))
        self.pa = QSpinBox()
        self.pa.setRange(0, 30)
        self.pa.valueChanged.connect(lambda v: self.ctl.guard(self.set_pa, v))
        row2.addWidget(self.pa, 1)
        row2.addWidget(QLabel("PV"))
        self.hp = QSpinBox()
        self.hp.setRange(1, 500)
        self.hp.setToolTip("PV de la dernière case désignée par F10")
        self.hp.valueChanged.connect(lambda v: self.ctl.guard(self.set_hp, v))
        row2.addWidget(self.hp, 1)
        lay.addLayout(row2)
        self.lbl = QLabel("")
        self.lbl.setWordWrap(True)
        lay.addWidget(self.lbl)
        self.show()

    def show(self, s=None):
        if self.lbl is None:
            return
        s = s or self.s
        self.silent = True
        self.pa.setValue(s.pa)
        u = s.at(self.sel) if self.sel is not None else None
        self.hp.setEnabled(u is not None)
        if u:
            self.hp.setValue(u.hp)
        self.silent = False
        t = f"Tour {s.turn}/36"
        if u:
            t += f" · case choisie : {F.NAMES[u.type]}{' amélioré' if u.imp else ''}, {u.hp} PV"
        if s is self.s and self.bad and any(v != 2 for v in self.rec[2].values()):
            t += " · ces cases ne collent pas avec les règles connues : vérifiez les PV"
        self.lbl.setText(t)

    def current(self):
        st = self.ctl.current_step()
        return st.state if st is not None and st.state is not None else self.s

    def change(self, **kw):
        """Nouvelle correction. En cours de tour, on repart de l'étape affichée."""
        if self.ctl.steps and self.ctl.step_idx > 0:
            rec = (self.current().copy(), 2, {}, {}, None)
        else:
            rec = self.rec
        start, mode, want, manual, pa = rec
        self.past.append(self.rec)
        self.rec = (start, mode, {**want, **kw.get("want", {})}, {**manual, **kw.get("manual", {})}, kw.get("pa", pa))
        self.update()

    def recompute(self):
        self.ctl.clear_plan(False)
        self.ctl._edit_timer.start(1200)
        self.ctl.refresh()

    def set_pa(self, v):
        if self.silent:
            return
        if self.ctl.solving is not None:
            self.show()
            return
        planned = bool(self.ctl.steps)
        self.change(pa=v)
        if planned:
            self.recompute()

    def set_hp(self, v):
        if self.silent or self.sel is None:
            return
        u = self.current().at(self.sel)
        if u is None or self.ctl.solving is not None:
            self.show()
            return
        planned = bool(self.ctl.steps)
        self.change(manual={self.sel: (u.type, v)})
        if planned:
            self.recompute()

    def undo(self):
        if self.ctl.solving is None and self.past:
            self.rec = self.past.pop()
            self.update()
            self.ctl.start_solve()

    def edit_cell(self, cell, sens):
        if not self.playable(*cell):
            return False
        k, s = cell[0] * F.COLS + cell[1], self.current()
        u, pick = s.at(k), self.brush.currentText() if self.brush else AUTO
        planned, self.sel = bool(self.ctl.steps), k
        self.ctl.say("")
        if u and u.type == F.GLOBE and pick == AUTO and sens > 0:
            self.ctl.say("Globe choisi : corrigez ses PV, ou « Rien » puis F10 s'il est détruit.")
            self.show(s)
            return False
        if sens < 0:                     # clic droit : seulement choisir la case pour corriger ses PV
            self.show(s)
            return False
        if pick == AUTO:
            self.change(want={k: 0 if u else 1})
        elif pick == NOTHING:
            self.change(manual={k: (None, 0)})
        else:
            kind = F.NAMES.index(pick)
            if kind >= F.VENTRUE:
                self.change(want={k: 16 + kind})
            else:
                self.change(manual={k: (kind, F.HP[kind])})
        return planned

    def resume(self):
        self.change()
        return True

    def next_turn(self, s):
        self.past.append(self.rec)
        self.rec, self.sel = (s.copy(), 0, {}, {}, None), None
        self.update()

    def primary(self, rgb):
        st = self.ctl.current_step()
        read = 2 in self.rec[2].values()                         # écran déjà lu ce tour-ci
        if st is not None and (st.ends_turn or st.new_plan) and (self.ctl.step_idx > 0 or read):     # tour fini dans le jeu, sans avoir fait défiler la dernière étape
            self.next_turn(st.state)
        elif self.ctl.steps and self.ctl.step_idx > 0:
            self.change()
            self.ctl.start_solve()
            return "Recalculé à partir de cette étape."
        msg = "" if self.geo is not None else "Pas de calibration : vérifiez les monstres à la main (F10)."
        if rgb is not None and self.geo is not None and self.rec[1] != 2:
            seen, ok = detect.foes(rgb, self.geo)
            if not ok:
                msg = "Plateau hors de l'écran : recalibrez, ou corrigez à la main (F10)."
            else:
                self.past.append(self.rec)
                want = {c: 1 if c in seen else 2 for c in range(50)}
                self.rec = (self.rec[0], self.rec[1], want, {}, self.rec[4])
                self.update()
                n = len(seen)
                msg = f"{n} monstre{'s' * (n > 1)} lu{'s' * (n > 1)} à l'écran."
                hid = [u for u in self.s.units() if u.foe and u.type != F.FURYE and u.cell not in seen]
                if hid:
                    msg += f" {len(hid)} prévu{'s' * (len(hid) > 1)} mais pas vu{'s' * (len(hid) > 1)} : vérifiez (F10)."
        self.ctl.start_solve()
        return msg

    def reset(self):
        self.fresh()

    def on_step(self, idx):
        st = self.ctl.steps[idx]
        if st.new_plan:
            self.next_turn(st.state)
            self.ctl.start_solve()
        else:
            self.show(st.state)

    # -- plan
    def solve(self, progress, beam=16, samples=16):
        s, steps = self.s, []
        if s.over < 0:
            return [self.step(s, "Tous les globes perdus ?", "L'appli prévoit la perte de vos globes. S'il en reste, F10 sur les cases fausses.",
                              [], [("read", "Contrôler")])], "Combat perdu d'après la prévision."
        boss = next((u for u in s.units() if u.type == F.FURYE), None)
        if s.turn >= 36 or s.over > 0:
            if boss is None:
                return [self.step(s, "Furye vaincue 🎉", "Le combat est gagné.", [], [("win", "Gagné")])], "Gagné."
            a = self.step(s, "Larme du Destin", "Larme du Destin sur Furye (case 1).", [Mark(boss.rc, base.TARGET, "1")], [("tear", "Larme")],
                          WHY[F.LARME], boss.rc)
            return [a, self.step(s, "Furye vaincue 🎉", "Le combat est gagné.", [], [("win", "Gagné")])], "Dernier sort."
        acts = F.plan(s, beam, samples)
        cells = [divmod(c, 5) if x != F.COMPRESSION else None for x, c in acts]
        for i, (x, c) in enumerate(acts):
            n = F.cast(s, x, c)
            if n is None:
                break
            marks, seen = [], set()
            for j in range(len(acts) - 1, i, -1):
                if cells[j] and cells[j] != cells[i]:
                    marks.append(Mark(cells[j], base.NEXT, "" if cells[j] in seen else str(j + 1)))
                    seen.add(cells[j])
            if cells[i]:
                marks.append(Mark(cells[i], base.TARGET, str(i + 1)))
            u = s.at(c)
            if x <= F.VERAK:
                text = f"Invoquez {F.NAMES[x]} sur la case {i + 1}."
            elif x == F.COMPRESSION:
                text = "Lancez Compression Temporelle sur vous."
            else:
                text = f"{F.SPELLS[x]} sur {F.NAMES[u.type]} (case {i + 1})."
            if i == 0 and 2 not in self.rec[2].values():
                text += " Avant, F6 pour lire les monstres (F10 sur une case fausse)."
            steps.append(self.step(s, F.SPELLS[x], text, marks, [(ICON[x], F.SPELLS[x].split()[0])], WHY[x], cells[i]))
            s = n
        left = s.pa
        end = self.step(s, "Passez votre tour", "Passez votre tour.", [], [("pass", "Passer")],
                        f"{left} PA gardés : rien de mieux à faire." if left else "")
        end.ends_turn = True
        steps.append(end)
        nxt = self.step(s, "Tour des monstres", "Quand les monstres ont joué : F6.", [], [])
        nxt.new_plan = True
        steps.append(nxt)
        progress("Estimation des chances…")
        p = F.odds(self.s)
        return steps, f"Tour {self.s.turn}/36. {round(100 * p)} % de combats simulés gagnés à partir d'ici."

    def search_more(self, progress):
        return self.solve(progress, 40, 48)

    def step(self, s, title, text, marks, acts, why="", click=None):
        globes = [u.hp for u in s.units() if u.type == F.GLOBE]
        stats = [("Tour", f"{s.turn}/36", None), ("PA", str(s.pa), "#6fd3ff"), ("Globes", f"{len(globes)}/5", "#b9d8ff"),
                 ("Kelpe", str(sum(u.type == F.KELPE for u in s.units())), "#8dffb0")]
        return Step(title, text, self.base_marks(s) + marks, click=click, board=self.colors(s), state=s, acts=acts, why=why, stats=stats)
