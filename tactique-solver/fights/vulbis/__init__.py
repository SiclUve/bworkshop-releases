"""Le temps des secrets (Dofus Vulbis) : trouver le code de 4 sorts. Pas de carte : la bande dit quoi lancer, le joueur compte
les ronds et les saisit dans le panneau."""
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton

import i18n
from .. import base
from ..base import Step
from . import rules as V, solver as S

COL = ("#9ff0c8", "#ff8a3c", "#5db4ff", "#d19a5c")
ICON = ("air", "fire", "water", "earth")


class Vulbis(base.Fight):
    key = "vulbis"
    title = "Invocation d'Osamodas (Vulbis)"
    has_map = False                      # ni calibration ni petit plateau
    help = ("1. Pas de calibration : appuyez sur F6 pour démarrer.\n"
            "2. Lancez les 4 sorts de la bande dans l'ordre (8 PA), sans autre sort.\n"
            "3. Cliquez ici le nombre de ronds blancs et noirs affichés sur le boss.")
    primary_label = "Commencer  (F6)"

    def __init__(self, ctl):
        super().__init__(ctl)
        self.history = []                # [(essai, blancs, noirs)]
        self.guess = None                # essai joué ce tour-ci
        self.got = [None, None]
        self.btn_g, self.btn_n, self.lbl = [], [[], []], None

    # -- saisie
    def build_controls(self, lay):
        self.btn_g, self.btn_n = [], [[], []]
        row = QHBoxLayout()
        row.addWidget(QLabel(i18n.c("vulbis_try")))
        for i in range(4):
            b = QPushButton("-")
            b.setToolTip(i18n.c("vulbis_spell_tip"))
            b.clicked.connect(lambda _=False, i=i: self.ctl.guard(self.turn_spell, i))
            b.setFixedHeight(28)
            self.btn_g.append(b)
            row.addWidget(b, 1)
        lay.addLayout(row)
        for k, txt in enumerate((i18n.c("vulbis_white"), i18n.c("vulbis_black"))):
            row = QHBoxLayout()
            row.addWidget(QLabel(txt), 1)
            for n in range(5):
                b = QPushButton(str(n))
                b.setCheckable(True)
                b.setFixedSize(46, 28)
                b.clicked.connect(lambda _=False, k=k, n=n: self.ctl.guard(self.count, k, n))
                self.btn_n[k].append(b)
                row.addWidget(b)
            lay.addLayout(row)
        row = QHBoxLayout()
        self.lbl = QLabel("")
        row.addWidget(self.lbl, 1)
        b = QPushButton("⌫")
        b.setToolTip(i18n.c("vulbis_undo_tip"))
        b.clicked.connect(lambda: self.ctl.guard(self.undo))
        row.addWidget(b)
        lay.addLayout(row)
        self.show()

    def show(self):
        if self.lbl is None:
            return
        for i, b in enumerate(self.btn_g):
            b.setEnabled(self.guess is not None)
            b.setText(V.ELEM[self.guess[i]].capitalize() if self.guess else "-")
            b.setStyleSheet(f"color: {COL[self.guess[i]]}; font-weight: 700; padding: 2px;" if self.guess else "")
        for k in range(2):
            for n, b in enumerate(self.btn_n[k]):
                b.setEnabled(self.guess is not None)
                b.setChecked(self.got[k] == n)
                b.setStyleSheet("padding: 2px;")
        self.lbl.setText("<br>".join(
            f"{i}. " + " ".join(f"<span style='color:{COL[x]}'>{V.ELEM[x].capitalize()}</span>" for x in g)
            + f" → {w} blanc{'s' * (w > 1)}, {b} noir{'s' * (b > 1)}" for i, (g, w, b) in enumerate(self.history, 1)))
        self.lbl.setMinimumHeight(self.lbl.sizeHint().height())

    def turn_spell(self, i):
        if self.guess is not None and self.ctl.solving is None and self.ctl.steps:
            g = list(self.guess)
            g[i] = (g[i] + 1) % 4
            self.guess = tuple(g)
            self.show()

    def count(self, k, n):
        if self.guess is None or self.ctl.solving is not None or not self.ctl.steps:
            self.show()
            return
        self.got[k] = n
        if k == 0 and n == 4:
            self.got[1] = 0
        self.show()
        if None in self.got:
            return
        w, b = self.got
        if w + b > 5 or (w == 4 and b):          # 5 : les données du jeu peuvent montrer un rond de trop
            self.got = [None, None]
            self.show()
            self.ctl.say("Trop de ronds : 4 sorts, donc 4 ronds en tout. Recomptez.")
            return
        self.ctl.say("")
        self.history.append((self.guess, w, b))
        self.guess, self.got = None, [None, None]
        self.show()
        self.ctl.start_solve()

    def undo(self):
        if self.ctl.solving is None and self.history:
            self.history.pop()
            self.guess, self.got = None, [None, None]
            self.ctl.say("")
            self.show()
            self.ctl.start_solve()

    def confirm(self):
        self.ctl.say("Cliquez dans le panneau le nombre de ronds blancs et de ronds noirs.")

    def primary(self, rgb):
        self.ctl.start_solve()
        return ""

    def reset(self):
        self.history, self.guess, self.got = [], None, [None, None]
        self.show()

    def on_solved(self):
        """Dans le fil de l'interface : montrer l'essai proposé."""
        st = self.ctl.current_step()
        self.guess = st.state if st is not None else None
        self.got = [None, None]
        self.show()

    # -- plan
    def solve(self, progress):
        h = list(self.history)
        stats = [("Essai", str(len(h) + 1), None)]
        if h and h[-1][1] == 4:
            return [Step("Code trouvé 🎉", "Code trouvé : le boss perd 80 % de résistances mais tape 80 % plus fort. "
                         "Tuez-le en restant loin de lui.", acts=[("win", "Code trouvé")],
                         why="Son sort Turbulence repousse aussi de 2 cases, en ligne jusqu'à 7 cases.")], f"Code trouvé en {len(h)} essais."
        g, n, sure = S.best(h)
        if g is None:
            return [Step("Saisies contradictoires", "Aucun code ne donne ces ronds blancs : effacez le dernier essai (⌫) et recomptez.",
                         acts=[("read", "Recompter")])], "Saisies contradictoires."
        acts = [(ICON[x], V.ELEM[x].capitalize()) for x in g]
        text = "Lancez ces 4 sorts sur le boss dans cet ordre et dans le même tour (8 PA), puis comptez ses ronds."
        if n == 1:
            why = "C'est le seul code possible."
        else:
            why = f"{n} codes encore possibles."
        if not sure:
            why += " Les ronds noirs saisis se contredisent : seuls les blancs comptent maintenant. Vérifiez vos saisies."
        elif not h:
            why += " Aucun autre de vos sorts sur le boss ce tour-ci : il compterait comme un essai."
        stats.append(("Codes possibles", str(n), "#8dffb0" if n == 1 else None))
        return [Step(f"Essai {len(h) + 1}", text, state=g, acts=acts, why=why, ask=True, stats=stats)], f"{n} codes possibles."
