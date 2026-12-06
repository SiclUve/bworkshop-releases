"""Esprit de Bolgrot : manger tous les feux."""
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QSpinBox

from icons import ARROWS

import i18n
from .. import base
from ..base import Mark, Step
from . import detect, rules as B, solver

DIR = {0: "bas-droite", 1: "haut-gauche", 2: "bas-gauche", 3: "haut-droite"}
ICON = ("astral", "double", "immo")
SHORT = ("Astral", "Double", "Immobilisme")
DIAG_FR = {8: "bas", 9: "haut", 10: "droite", 11: "gauche"}


def rc(i):
    return divmod(i, B.W)


class Bolgrot(base.Fight):
    key = "bolgrot"
    title = "Bolgrot (feux)"
    rows = cols = B.W
    help = ("1. Réglez vos PV et calibrez une fois (Bolgrot → votre case).\n"
            "2. Au début de CHAQUE tour (dès le tour 1) : F6.\n"
            "3. Vérifiez les 6 glyphes et feux (clic ou F10 : vide → feu → glyphe).")
    calib_refs = ((rc(B.BOLGROT), "la case ORANGE sous le Bolgrot (son centre)"), (None, "le centre de VOTRE case"))
    calib_me = 1                # le 2e clic donne la case du joueur
    calib_fit = False           # la case du Bolgrot ne bouge jamais : pas de recalage de la salle
    can_read_screen = True
    needs_geo = True
    can_verify = True
    primary_label = "Lire le plateau  (F6)"

    def __init__(self, ctl):
        super().__init__(ctl)
        self.spins = {}
        self.vals = {}
        self.widths = None
        self.reset()

    def reset(self):
        self.base_state = B.State(B.PLAYER0, frozenset(), frozenset(), turn=1)
        self.doubt = set()
        self.hidden = []
        self.started = False         # au moins une action jouée : la position et les feux sont prévus
        self._set_vals(turn=1, pv=self.vals.get("pv0", B.PV_MAX), pa=B.PA)

    def _set_vals(self, **kw):
        self.vals.update(kw)
        for k, v in kw.items():
            if k in self.spins:
                self.spins[k].setValue(v)

    def on_calibrated(self, cell):
        """Le 2e clic est la case du joueur."""
        if cell and self.playable(*cell) and self.ctl.step_idx == 0:
            i = cell[0] * B.W + cell[1]
            self.base_state = self._stats(player=i, fires=self.base_state.fires - {i})

    def on_step(self, idx):
        s = self.ctl.steps[idx].state
        self.base_state, self.started = s, True
        self._set_vals(turn=s.turn, pv=s.pv, pa=s.pa)

    def playable(self, r, c):
        return 0 <= r < B.H and 0 <= c < B.W and r * B.W + c in B.OPEN

    def colors(self, s):
        out = {rc(i): "#8a3f9e" for i in s.glyphs}
        out.update({rc(i): "#52f2fc" for i in s.fires})
        out[rc(B.BOLGROT)] = "#b84e24"
        return out

    def board_colors(self):
        return self.colors(self.base_state)

    def board_marks(self):
        return [Mark(rc(self.base_state.player), base.ME)]

    def doubtful(self):
        return [rc(i) for i in self.doubt] + [rc(i) for i in self.hidden]

    def keep_clear(self):
        return [rc(i) for i in self.base_state.fires | self.base_state.glyphs]

    def build_controls(self, lay):
        row = QHBoxLayout()
        for key, txt, lo, hi, val in (("turn", i18n.c("bolgrot_turn"), 1, 60, self.vals["turn"]),
                                      ("pv", i18n.c("bolgrot_hp"), 1, 999, self.vals["pv"]),
                                      ("pa", i18n.c("bolgrot_ap"), 0, 10, self.vals["pa"])):
            sp = QSpinBox()
            sp.setRange(lo, hi)
            sp.setValue(val)
            sp.valueChanged.connect(lambda v, k=key: self.vals.__setitem__(k, v))
            self.spins[key] = sp
            row.addWidget(QLabel(txt))
            row.addWidget(sp)
        lay.addLayout(row)

    def _stats(self, **kw):
        s, v = self.base_state, self.vals
        return B.State(kw.get("player", s.player), kw.get("fires", s.fires), kw.get("glyphs", s.glyphs),
                       v["pv"], v["pa"], s.doubles if v["turn"] == s.turn else 0, v["turn"])

    def primary(self, rgb):
        if self.geo is None:
            return "Calibrez d'abord (2 clics)."
        if rgb is None:
            return "Capture d'écran impossible (jeu en plein écran exclusif ?)."
        st = self.ctl.current_step()
        if st is not None and st.title.endswith("Passez votre tour"):
            self.ctl.advance(1)                         # F6 sur « passez votre tour » : c'est fait
        s, turn = self.base_state, self.vals["turn"]
        known = self.started and s.turn == turn         # position et feux prévus par le plan
        fires, glyphs, self.doubt, self.hidden = detect.read(rgb, self.geo, s.player)
        msg, gap = "", set()
        if known:
            gap = (fires ^ s.fires) - self.doubt - set(self.hidden)
            if not gap:
                fires = set(s.fires)
        elif turn == 1:
            fires = set()
        want = B.WAVE if turn <= B.WAVES else 0
        if known and s.glyphs and len(glyphs - fires) != want:
            glyphs = set(s.glyphs)                      # déjà relevés et contrôlés à ce tour
        elif not want:
            glyphs = set()
        glyphs -= fires
        self.doubt = (self.doubt & (fires | glyphs)) | gap
        self.base_state = self._stats(fires=frozenset(fires), glyphs=frozenset(glyphs))
        n, g = len(fires), len(glyphs)
        msg = f"Tour {turn} : {n} feux, {g} glyphes lus."
        if gap:
            msg += f" {len(gap)} case(s) « ? » ne correspondent pas à la prévision : corrigez ou « Recalculer »."
            self.ctl.clear_plan()
            return msg
        if g != want:
            msg += (f" Il faut {want} glyphes : corrigez dans le petit plateau, ou « Recalculer » si un feu en cache un "
                    "ou si l'interface le recouvre. Écartez la frise des tours du plateau.")
            self.ctl.clear_plan()
            return msg
        if self.doubt:
            msg += f" {len(self.doubt)} case(s) « ? » à contrôler."
        self.ctl.start_solve()
        return msg

    def edit_cell(self, cell, sens):
        i = cell[0] * B.W + cell[1]
        if i not in B.OPEN or self.ctl.step_idx > 0:
            if self.ctl.step_idx > 0:
                self.ctl.say("Corrigez au début d'un plan : F6 relit l'écran à tout moment.")
            return False
        s = self.base_state
        f, g = set(s.fires), set(s.glyphs)
        k = (1 if i in f else 2 if i in g else 0)
        k = (k + sens) % 3
        f.discard(i)
        g.discard(i)
        if k == 1:
            f.add(i)
        elif k == 2:
            g.add(i)
        self.doubt.discard(i)
        self.hidden = [h for h in self.hidden if h != i]
        self.base_state = self._stats(fires=frozenset(f), glyphs=frozenset(g))
        turn = self.vals["turn"]
        want = B.WAVE if turn <= B.WAVES else 0
        self.ctl.say(f"Tour {turn} : {len(f)} feux, {len(g)} glyphes ({want} attendus).")
        return len(g) == want

    def solve(self, progress):
        s = self._stats()
        if B.won(s):
            return [], "Aucun feu ni glyphe : lisez l'écran (F6)."
        if s.turn == 1:
            self.vals["pv0"] = s.pv                       # repris par « Recommencer »
        kw = {"widths": self.widths} if self.widths else {}
        self.widths = None
        try:
            acts, states, secs = solver.plan(s, progress=progress, **kw)
        except ValueError as exc:
            return [], str(exc)
        if not acts:
            return [], f"Pas de coup sûr trouvé ({secs:.1f} s). Vérifiez le plateau, les PV et les PA."
        end = states[-1]
        info = f"{len(acts)} actions, {end.pv} PV ensuite"
        if not (B.won(end) and end.turn >= B.WAVES):
            info += f", {len(end.fires)} feux au tour {end.turn}"
        if acts == [B.END] and s.fires:
            info += " · passer est jugé meilleur que manger ce tour-ci"
        return self.make_steps(acts, states), f"{info} · calcul {secs:.1f} s"

    def search_more(self, progress):
        self.widths = (1500, 6000)
        return self.solve(progress)

    @staticmethod
    def count(a, b):
        return str(a) if a == b else f"{a} → {b}"

    def make_steps(self, acts, states):
        steps, end = [], states[-1]
        for k, a in enumerate(acts):
            s = states[k]
            t = B.target(s, a)
            marks = [Mark(rc(s.player), base.ME)]
            if a == B.END:
                txt, title = "Passez votre tour, puis F6.", "Passez votre tour"
                if s.turn >= B.WAVES:
                    txt = "Passez votre tour (1 PV), puis F6."
                ico, why = [("pass", "Passer")], ""
                if len(acts) == 1 and s.fires:
                    why = "Aucun bond n'est jugé meilleur que d'attendre ce tour-ci."
            else:
                marks.append(Mark(rc(t), base.TARGET, "1"))
                name = "Bond astral" if a < 4 else "Bond double" if a < 8 else "Immobilisme"
                d = DIR[a % 4] if a < 8 else DIAG_FR[a]
                eat = t in s.fires and a < 8
                txt = f"{name} vers {d}" + (" : mange un feu" if eat else " (les feux approchent, vous ne bougez pas, "
                                            "-5 PV)" if a >= 8 else "")
                title = name
                ico = [(ICON[a // 4], f"{SHORT[a // 4]} {ARROWS[d]}")]
                n_safe = sum(B.step(states[k + 1], x) is not None for x in range(8))
                why = f"Après ce coup : {n_safe} bond{'s' if n_safe > 1 else ''} sans risque connu."
                risk = B.risky(s) - {t}
                if risk:
                    why += " Hachures rouges : y bondir serait mortel ou risqué."
                marks += [Mark(rc(i), base.DANGER) for i in risk]
            j, n = k + 1, 2
            while j < len(acts) and n <= 3 and a != B.END and acts[j] != B.END:
                marks.append(Mark(rc(B.target(states[j], acts[j])), base.NEXT, str(n)))
                j, n = j + 1, n + 1
            steps.append(Step(f"{k + 1}/{len(acts)} · tour {s.turn}, PA {s.pa} · {s.pv} PV · {title}", txt, marks,
                              click=rc(t) if t is not None else None, board=self.colors(s), state=s, acts=ico,
                              ends_turn=a == B.END, why=why,
                              stats=[("Tour", str(s.turn), None), ("PV", self.count(s.pv, end.pv), "#ff9a8a"),
                                     ("PA", str(s.pa), "#8fd0ff"),
                                     ("Feux", self.count(len(s.fires), len(end.fires)), "#ffb45e")]))
        s = states[-1]
        if B.won(s) and s.turn >= B.WAVES:
            t, txt = "Tous les feux sont mangés 🎉", f"{s.pv} PV restants."
        else:
            t, txt = f"Tour {s.turn} : F6 pour lire les nouveaux glyphes", f"{s.pv} PV, {len(s.fires)} feux prévus."
        steps.append(Step(t, txt, [Mark(rc(s.player), base.ME)], board=self.colors(s), state=s, new_plan=True))
        return steps

    def verify(self, rgb, step_idx):
        st = self.ctl.steps[step_idx].state
        fires, _, doubt, hidden = detect.read(rgb, self.geo, st.player)
        skip = doubt | set(hidden) | {st.player}
        bad = sorted((fires ^ set(st.fires)) - skip)
        if not bad:
            return "Feux conformes à la prévision ✔", [], None
        return (f"{len(bad)} case(s) différentes de la prévision (en rouge). NE JOUEZ PAS la suite sans contrôler : "
                "si le jeu diffère, F6 relit tout et recalcule.", [rc(i) for i in bad], None)
