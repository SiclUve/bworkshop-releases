"""Minogolem séculaire : labyrinthe, états annoncés par blocs de 4 (on saisit les 2 premiers de chaque bloc)."""
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton

from icons import ARROWS

from .. import base
from ..base import Mark, Step
from . import rules as M

COL = {"Sang": "#c9483e", "Sel": "#e9e4d4", "Or": "#e0b62c"}


class Minogolem(base.Fight):
    key = "minogolem"
    title = "Minogolem (labyrinthe)"
    rows, cols = M.H, M.W
    help = ("0. Au placement, restez sur la case la plus basse du labyrinthe (celle proposée par le jeu).\n"
            "1. Passez le 1er tour sans bouger (sauf si les états sont déjà là au tour 1).\n"
            "2. Pour chaque bloc de 4 états, saisissez les 2 premiers (le reste se déduit).\n"
            "3. Même durée : la ligne sans sablier est l'état déjà joué.")
    calib_refs = ((M.START, "la case la plus BASSE du labyrinthe (départ)"), (M.GOAL, "la SORTIE (haut du labyrinthe)"))
    primary_label = "Calculer  (F6)"

    def __init__(self, ctl):
        super().__init__(ctl)
        self.lbl = None
        self.reset()

    def reset(self):
        self.start_pos = getattr(self, "start_pos", M.START)
        self.states = []             # états connus depuis le tour 2
        self.pending = []            # 1er état d'un bloc en cours de saisie
        self.hist = [(M.start_state(self.start_pos), tuple(sorted(M.ENEMY0)))]   # position au début de chaque tour joué
        if hasattr(self, "btn_start") and self.btn_start is not None:
            self._sync_start_btn()
        self.show()

    def playable(self, r, c):
        return 0 <= r < M.H and 0 <= c < M.W and M.GRID[r][c] != "#"

    def colors(self, walls):
        out = {w: "#c97d32" for w in walls}
        out[M.GOAL] = "#3fae6a"
        return out

    def board_colors(self):
        return self.colors(self.hist[-1][0].walls)

    def board_marks(self):
        return [Mark(self.hist[-1][0].pos, base.ME)]

    def build_controls(self, lay):
        row = QHBoxLayout()
        for s in M.STATES:
            b = QPushButton(s)
            b.setStyleSheet(f"color: {COL[s]}; font-weight: 700;")
            b.clicked.connect(lambda _=False, k=s: self.add(k))
            row.addWidget(b)
        b = QPushButton("⌫")
        b.setToolTip("Effacer le dernier état saisi")
        b.clicked.connect(self.undo)
        row.addWidget(b)
        self.btn_start = QPushButton("")
        self.btn_start.setToolTip("Basculer la case de départ (case la plus basse ou 1 case en haut-gauche)")
        self.btn_start.clicked.connect(self.toggle_start)
        row.addWidget(self.btn_start)
        self._sync_start_btn()
        lay.addLayout(row)
        self.lbl = QLabel("")
        self.lbl.setWordWrap(True)
        lay.addWidget(self.lbl)
        self.show()

    def _sync_start_btn(self):
        alt = self.start_pos == M.START_ALT
        self.btn_start.setText("Départ : haut-gauche" if alt else "Départ : case basse")
        self.btn_start.setEnabled(len(self.hist) == 1 and not self.states and not self.pending)

    def toggle_start(self):
        if len(self.hist) != 1 or self.states or self.pending:
            return
        self.start_pos = M.START_ALT if self.start_pos == M.START else M.START
        self.hist = [(M.start_state(self.start_pos), tuple(sorted(M.ENEMY0)))]
        self._sync_start_btn()
        self.ctl.refresh()

    def show(self):
        if self.lbl is None:
            return
        done = len(self.hist) - 1
        txt = []
        for i, s in enumerate(self.states):
            x = f"<span style='color:{COL[s]}'>{s}</span>"
            txt.append(f"<s>{x}</s>" if i < done else x)
            if i % 4 == 3:
                txt.append("|")
        txt += [f"<span style='color:{COL[s]}'>{s}</span>…" for s in self.pending]
        self.lbl.setText("États : " + (" ".join(txt) or "entrez les 2 premiers du bloc"))

    def add(self, s):
        if self.ctl.solving is not None:
            return
        if self.pending and s == self.pending[0]:
            self.ctl.say("Les 2 premiers états d'un bloc sont toujours différents.")
            return
        self.ctl.say("")
        self.pending.append(s)
        if len(self.pending) == 2:
            self.states += M.complete_block(*self.pending)
            self.pending = []
            self.catch_up()
            self._sync_start_btn()
            self.ctl.start_solve()
        self.show()

    def undo(self):
        if self.ctl.solving is not None:
            return
        if self.pending:
            self.pending.pop()
        elif len(self.states) - 4 >= len(self.hist) - 1 + self.ctl.step_idx and self.states:
            self.states = self.states[:-4]
            self.catch_up()
            if len(self.states) > len(self.hist) - 1:
                self.ctl.start_solve()
            else:
                self.ctl.clear_plan()
        else:
            self.ctl.say("Ce bloc est déjà en partie joué : Recommencer pour tout reprendre.")
        self.show()

    def catch_up(self):
        """Les tours déjà joués du plan affiché deviennent de l'histoire."""
        steps = self.ctl.steps
        for st in steps[:self.ctl.step_idx]:
            self.hist.append(st.state)
        self.ctl.clear_plan()

    def resume(self):
        self.catch_up()
        self.show()
        if len(self.states) <= len(self.hist) - 1:
            self.ctl.say("Tous les états connus sont joués : entrez les 2 premiers du bloc suivant.")
            return False
        return True

    def primary(self, rgb):
        if not self.states:
            return "Entrez d'abord les états annoncés (Sang / Sel / Or)."
        if self.resume():
            self.ctl.start_solve()
        return ""

    def solve(self, progress):
        s, en = self.hist[-1]
        done = len(self.hist) - 1
        infos = self.states[done:done + 8]
        plan = M.solve(s, en, infos, width=400)
        if not plan:
            return [], "Pas de suite possible : vérifiez les états, ou Recommencer."
        steps = []
        for k, a in enumerate(plan):
            s2, en2, wall = M.play_turn(s, a, en, infos[k])
            far, t = M.turns_to_goal(s), M.tick(s)
            stats = [("PV", f"{s.hp} → {s2.hp}", "#ff9a8a"),
                     ("Sortie", "bouchée" if far >= 999 else f"au mieux {far} tour{'s' if far > 1 else ''}", "#8dffb0"),
                     ("Dépl. rapide", f"dans {t.cd_move} t." if t.cd_move else "prêt", "#8dffb0" if not t.cd_move else None),
                     ("Décalage", f"dans {t.cd_push} t." if t.cd_push else "prêt", "#ffb055" if not t.cd_push else None)]
            d = next((d for d in M.DIRS if M.add(s2.pos, d) == wall), None)
            if s2.pos == M.GOAL:
                why = "C'est la sortie."
            elif wall in s2.walls - s.walls:
                why = f"Ensuite un mur apparaît en {M.DIR_FR[d]} de votre case."
            else:
                why = f"Ensuite aucun mur : la case {M.DIR_FR[d]} est déjà bouchée."
            ico = [("calm", f"Placidité ×{a.placid}")] if a.placid else []
            go = "".join(ARROWS[M.DIR_FR[x]] for x in a.dirs)
            ico.append({"MOVE": ("walk", f"Avancer {go}"), "MOVE2": ("run", f"Dépl. rapide {go}"),
                        "PUSH": ("push", f"Décalage {go}"), "WAIT": ("stay", "Rester")}[a.kind])
            ico.append(("pass", "Passer"))
            marks = [Mark(s.pos, base.ME), Mark(M.GOAL, base.GOAL, "sortie")]
            if s2.pos != s.pos:
                marks.append(Mark(s2.pos, base.TARGET, "1"))
            if s2.walls - s.walls and wall in s2.walls:
                marks.append(Mark(wall, base.WALL, "mur"))
            for j, (n, x) in enumerate(self._next(s2, en2, plan[k + 1:k + 3], infos[k + 1:])):
                marks.append(Mark(x, base.NEXT, str(j + 2)))
            steps.append(Step(f"Tour {done + k + 2} · {infos[k]} · {s.hp} PV",
                              a.describe() + ", puis passez le tour.", marks,
                              click=s2.pos if s2.pos != s.pos else None,
                              board=self.colors(s.walls), state=(s2, en2), acts=ico, ends_turn=True,
                              why=why, stats=stats))
            s, en = s2, en2
            if s.pos == M.GOAL:
                break
        won = s.pos == M.GOAL
        steps.append(Step("Sorti du labyrinthe 🎉" if won else "Entrez le bloc suivant",
                          f"Il reste {s.hp} PV." if won else
                          "Les états connus sont joués : entrez les 2 premiers états du prochain bloc.",
                          [Mark(s.pos, base.ME), Mark(M.GOAL, base.GOAL, "")], board=self.colors(s.walls), state=None, new_plan=True))
        left = len(infos)
        return steps, ("Plan jusqu'à la sortie." if won else
                       f"Plan sur {left} tours connus. Entrez le bloc suivant dès qu'il s'affiche, le plan s'affine.")

    def _next(self, s, en, acts, infos):
        for a, info in zip(acts, infos):
            s, en, _ = M.play_turn(s, a, en, info)
            yield s, s.pos
            if s.pos == M.GOAL:
                return
