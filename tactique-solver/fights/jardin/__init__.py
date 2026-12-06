"""En ce jardin qui nous unit (Dofus Tacheté) : rendre les 20 souffles d'une même couleur."""
from dataclasses import replace

from PyQt6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QSpinBox

from icons import ARROWS

import i18n
from .. import base
from ..base import Mark, Step
from . import detect, rules as J, solver as S

COL = {J.NOIR: "#14161e", J.BLANC: "#f6f1e4"}      # petit plateau (encre noire Wukin / ivoire Wukang)
MEMO_COL = {J.NOIR: "#9ea6bd", J.BLANC: "#ffffff"}   # pastilles sur la carte : couleur que prendra le souffle
FLOOR_COL, WALL_COL = "#6e685b", "#3a3d36"
TARGETS = (("Couleur : au mieux", None), ("Tous blancs", J.BLANC), ("Tous noirs", J.NOIR))
MODES = ("Souffle (noir / blanc / rien)", "Ma position", "Reflet / obstacle")


class Jardin(base.Fight):
    key = "jardin"
    title = "Wukin et Wukang (jardin)"
    rows, cols = J.H, J.W
    help = ("1. Calibrez une fois depuis votre case de départ.\n"
            "2. Quand les 20 souffles apparaissent : F6 (F10 corrige une couleur).\n"
            "3. Suivez la bande (pastille N/B = couleur que prendra ce souffle).")
    calib_refs = ((J.START, "votre case de DÉPART (sur la carte)"),
                  (None, "le centre d'une autre case, loin sur la droite ou la gauche"))
    can_read_screen = True
    can_verify = True
    primary_label = "Lire les souffles et calculer  (F6)"

    def __init__(self, ctl):
        super().__init__(ctl)
        self.s = J.State(J.START, frozenset(), frozenset())
        self.doubt = []
        self.best = None                 # (état de départ, actions, état final) : réutilisé par « Chercher plus »
        self.sp = {}
        self.mode = self.goal = self.lbl = None
        self.silent, self.color = False, None
        saved = ctl.conf.get("jardin_walls") or []
        walls = frozenset(tuple(w) for w in saved if tuple(w) in J.FLOOR)
        self.s = replace(self.s, walls=walls or frozenset({J.REFLET}))

    # -- plateau
    def playable(self, r, c):
        return (r, c) in J.FLOOR

    def colors(self, s):
        out = {q: FLOOR_COL for q in J.FLOOR}
        out.update({q: WALL_COL for q in s.walls})
        out.update({q: COL[J.NOIR] for q in s.blacks})
        out.update({q: COL[J.BLANC] for q in s.whites})
        return out

    def board_colors(self):
        return self.colors(self.s)

    def board_marks(self):
        return [Mark(self.s.me, base.ME)]

    def doubtful(self):
        return self.doubt

    def keep_clear(self):
        return self.s.blacks | self.s.whites | {self.s.me}

    def on_calibrated(self, cell):
        if cell in J.FLOOR and not self.s.blacks and not self.s.whites:
            self.s = replace(self.s, me=cell)

    # -- saisie
    def build_controls(self, lay):
        row = QHBoxLayout()
        for k, n, lo, hi in (("pv", i18n.c("jardin_hp"), 1, J.PV), ("pa", i18n.c("jardin_ap"), 0, J.PA),
                             ("pm", i18n.c("jardin_mp"), 0, 4), ("cd", i18n.c("jardin_cd"), 0, 2)):
            w = QSpinBox()
            w.setRange(lo, hi)
            w.valueChanged.connect(lambda v, k=k: self.set_val(k, v))
            self.sp[k] = w
            row.addWidget(QLabel(n))
            row.addWidget(w)
        lay.addLayout(row)
        row = QHBoxLayout()
        self.mode, self.goal = QComboBox(), QComboBox()
        self.mode.addItems(i18n.c("jardin_modes"))
        self.mode.setToolTip(i18n.c("jardin_mode_tip"))
        for n, v in i18n.c("jardin_targets"):
            self.goal.addItem(n, v)
        self.goal.currentIndexChanged.connect(lambda _i: self.ctl.guard(self.set_goal))
        row.addWidget(self.mode, 1)
        row.addWidget(self.goal)
        lay.addLayout(row)
        self.lbl = QLabel("")
        lay.addWidget(self.lbl)
        self.show()

    def show(self, s=None):
        if self.lbl is None:
            return
        s = s or self.s
        self.silent = True
        for k, w in self.sp.items():
            w.setValue(getattr(s, k))
        self.silent = False
        b, w = len(s.blacks), len(s.whites)
        self.lbl.setText(f"{b} noirs (Wukin) · {w} blancs (Wukang) · {b + w} sur 20")

    def set_val(self, k, v):
        if self.silent:
            return
        if self.ctl.solving is None:
            self.sync()
            self.s = replace(self.s, **{k: v})
            self.recalc()
        else:
            self.show()

    def set_goal(self):
        self.color = self.goal.currentData()
        if self.ctl.steps and self.ctl.solving is None:
            self.sync()
            self.recalc()

    def on_step(self, idx):
        self.show(self.ctl.steps[idx].state)

    def recalc(self):
        if self.ctl.solving is None and (self.s.blacks or self.s.whites):
            self.best = None
            self.ctl.start_solve()

    def sync(self):
        """L'étape affichée devient l'état réel : on corrige à partir d'elle."""
        st = self.ctl.current_step()
        if st is not None and st.state is not None:
            self.s = st.state
        self.best = None

    def resume(self):
        self.sync()
        self.show()
        return True

    def edit_cell(self, cell, sens):
        if cell not in J.FLOOR:
            return False
        planned = bool(self.ctl.steps)
        mode = self.mode.currentIndex() if self.mode else 0
        self.sync()
        s = self.s
        self.doubt = [d for d in self.doubt if d != cell]
        if mode == 1:
            if not J.free(s, cell) and cell != s.me:
                self.ctl.say("Cette case est occupée.")
            else:
                self.s = replace(s, me=cell)
        elif cell == s.me:
            self.ctl.say("C'est votre case : changez d'abord « Ma position ».")
        elif mode == 2:
            self.s = replace(s, walls=s.walls ^ {cell}, blacks=s.blacks - {cell}, whites=s.whites - {cell})
            self.ctl.set_conf("jardin_walls", sorted(map(list, self.s.walls)))
        else:
            cyc = (None, J.NOIR, J.BLANC)
            cur = J.NOIR if cell in s.blacks else J.BLANC if cell in s.whites else None
            new = cyc[(cyc.index(cur) + sens) % 3]
            self.s = replace(s, blacks=s.blacks - {cell} | ({cell} if new == J.NOIR else set()),
                             whites=s.whites - {cell} | ({cell} if new == J.BLANC else set()), walls=s.walls - {cell})
        self.show()
        return planned

    def read(self, rgb, s):
        return detect.read(rgb, self.geo, J.FLOOR - s.walls - {s.me})

    def primary(self, rgb):
        self.sync()
        msg = ""
        if self.geo is not None and rgb is not None:
            got, self.doubt = self.read(rgb, self.s)
            if not got and (self.s.blacks or self.s.whites):
                msg = "Aucun souffle lu à l'écran : je garde les cases déjà saisies."
            elif not got:
                return "Aucun souffle lu : pointez-les avec F10 (noir, puis blanc), puis F6."
            else:
                self.s = replace(self.s, blacks=frozenset(q for q, v in got.items() if v == J.NOIR),
                                 whites=frozenset(q for q, v in got.items() if v == J.BLANC))
                n = len(got)
                msg = f"{len(self.s.blacks)} noirs et {len(self.s.whites)} blancs lus."
                if n != 20:
                    msg += " S'il en manque (il y en a 20, l'interface du jeu peut en cacher), ajoutez-les avec F10 : sinon le plan sera faux."
                elif self.doubt:
                    msg += " Cases en pointillés à contrôler."
        elif not self.s.blacks and not self.s.whites:
            return "Calibrez d'abord (2 clics), ou saisissez les souffles dans le petit plateau."
        self.show()
        self.ctl.start_solve()
        return msg

    def reset(self):
        self.s = J.State(J.START, frozenset(), frozenset(), walls=self.s.walls)
        self.doubt, self.best = [], None
        self.show()

    # -- plan
    def solve(self, progress, budget=4.0):
        s = self.s
        if not s.blacks and not s.whites:
            return [], "Aucun souffle saisi."
        color = self.color
        if s.won():
            acts = []
        else:
            r = S.solve(s, color, budget, progress=progress)
            old = self.best[1:] if self.best and self.best[0] == s and self.best[3] == color else None
            if old and (not r or self.value(old[1]) >= self.value(r[1])):
                r = old[:2]
            if not r:
                return [], ("Pas de solution trouvée : contrôlez les cases, essayez une autre couleur, "
                            "ou « Chercher plus ».")
            self.best = (s, r[0], r[1], color)
            acts = r[0]
        steps = self.steps(s, acts)
        end = steps[-1].state
        n = sum(a[0] in ("vib", "swap") for a in acts)
        return steps, f"{n} sorts, {end.turn - s.turn + 1} tours, {end.pv} PV restants. F6 à chaque tour pour relire."

    @staticmethod
    def value(s):
        return s.pv - S.TOUR * s.turn

    def search_more(self, progress):
        return self.solve(progress, 20.0)

    def step(self, s, title, text, marks, acts, why="", click=None):
        b, w = len(s.blacks), len(s.whites)
        stats = [("PV", str(s.pv), "#ff9a8a"), ("PA", str(s.pa), "#6fd3ff"), ("PM", str(s.pm), "#8dffb0"),
                 ("Noirs", str(b), None), ("Blancs", str(w), None)]
        return Step(title, text, [Mark(s.me, base.ME)] + marks, click=click, board=self.colors(s), state=s, acts=acts,
                    why=why, stats=stats)

    def steps(self, s, acts):
        out, goal = [], None
        final = s
        for a in acts:
            final = J.play(final, a)
        goal = J.BLANC if not final.blacks else J.NOIR
        for i, a in enumerate(acts):
            t, kind = J.play(s, a), a[0]
            pre = f"Tour {s.turn} · "
            if kind == "walk":
                go = J.DIR_FR[a[1]]
                out.append(self.step(s, pre + "Avancez d'une case", "Allez sur la case 1 (votre PM).",
                                     [Mark(t.me, base.TARGET, "1")], [("walk", f"Aller {ARROWS[go]}")], click=t.me))
            elif kind == "end":
                st = self.step(s, pre + "Passez votre tour", "Passez votre tour.", [], [("pass", "Passer")])
                st.ends_turn = True
                out.append(st)
            else:
                arr = J.arrival(s, a[1], a[2]) if kind == "vib" else s.me
                black = a[1] in s.blacks
                flips = [q for q in s.blacks | s.whites if q != a[1] and J.aligned(q, arr)]
                marks = [Mark(a[1], base.TARGET, "1")]
                if arr not in (a[1], s.me):
                    marks.append(Mark(arr, base.LAND))
                marks += [Mark(q, base.MEMO, "B" if q in s.blacks else "N", MEMO_COL[J.BLANC if q in s.blacks else J.NOIR])
                          for q in sorted(flips)]
                n = len(t.blacks if goal == J.BLANC else t.whites)
                why = f"Change {len(flips) + 1} souffle{'s' if flips else ''} ; il en restera {n} à rendre {J.FR[goal]}{'s' if n > 1 else ''}."
                if n == 0:
                    why = f"Tous les souffles deviennent {J.FR[goal]}s."
                if kind == "vib":
                    move = "bloqué, il ne bouge pas" if arr == a[1] else "il s'éloigne d'une case" if black else "il vient d'une case vers vous"
                    txt = f"Vibration Paradoxale sur le souffle {'noir' if black else 'blanc'} 1 ({move})."
                    ic = ("vib", "Vibration")
                else:
                    txt = f"Réciprocité sur le souffle {'noir' if black else 'blanc'} 1 : vous échangez vos places."
                    ic = ("recip", "Réciprocité")
                out.append(self.step(s, pre + ("Vibration" if kind == "vib" else "Réciprocité"), txt, marks, [ic], why, a[1]))
            s = t
        out.append(self.step(s, f"Tous {J.FR[goal]}s 🎉", f"Passez votre tour : le combat doit se terminer ({s.pv} PV restants).", [],
                             [("win", "Gagné : passe")]))
        out[-1].ends_turn = True
        return out

    def verify(self, rgb, idx):
        """Compare les souffles lus à ceux attendus avant l'étape."""
        s = self.ctl.steps[idx].state
        got, doubt = self.read(rgb, s)
        if len(got) != len(s.blacks) + len(s.whites):
            return (f"{len(got)} souffles lus à l'écran, {len(s.blacks) + len(s.whites)} attendus : animation en cours, ou étape pas encore "
                    "jouée (F5 pour revenir).", [], None)
        bad = [q for q in J.FLOOR if q not in doubt
               and got.get(q) != (J.NOIR if q in s.blacks else J.BLANC if q in s.whites else None)]
        if not bad:
            return "Le plateau est conforme.", [], None
        return f"{len(bad)} cases diffèrent du plan : sort pas encore joué, ou F6 pour relire et recalculer.", sorted(bad), None
