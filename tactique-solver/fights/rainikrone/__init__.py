"""Rainikrone (quête « Le bonheur est dans le spray ») : 4 coins roses à prendre en bondissant sur des glyphes."""
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QSpinBox

from icons import ARROWS

import i18n
from .. import base
from ..base import Mark, Step
from . import detect, rules as R, solver

TURN_PA = 20                # vu sur une vidéo de Dofus 3 (2025) ; un guide indique 12 : réglable dans le panneau
GLYPH_QC = {R.YELLOW: "#f4d35e", R.RED: "#f08a5d", R.GREEN: "#9bd770", R.BLACK: "#6b5e4a", R.PINK: "#ff5fb4",
            R.EMPTY: "#3a2f55"}
ORDER = [R.YELLOW, R.RED, R.GREEN, R.BLACK]


def rc(i):
    return divmod(i, R.W)


class Rainikrone(base.Fight):
    key = "rainikrone"
    title = "Rainikrone (glyphes de couleur)"
    rows, cols = R.H, R.W
    help = ("1. Tour 1, souris hors du plateau (mode créature conseillé) : F6.\n"
            "2. L'appli trouve le plateau seule et calcule toute la suite.\n"
            "3. Corrigez les éventuelles cases « ? » au clic (ou F10).")
    calib_refs = (((0, 0), "le coin ROSE du HAUT"), ((10, 10), "le coin ROSE du BAS"))
    can_read_screen = True
    can_verify = True
    primary_label = "Lire le plateau  (F6)"

    def __init__(self, ctl):
        super().__init__(ctl)
        self.reading = None
        self.start_grid = None
        self.solve_from = None       # état de départ du prochain calcul
        self.offset = 0              # bonds déjà joués avant ce plan
        self.widths = None
        self.budget = None
        self.pa = TURN_PA

    def playable(self, r, c):
        return 0 <= r < R.H and 0 <= c < R.W and r * R.W + c not in R.WALL

    def build_controls(self, lay):
        row = QHBoxLayout()
        sp = QSpinBox()
        sp.setRange(1, 60)
        sp.setValue(self.pa)
        sp.valueChanged.connect(self.set_pa)
        row.addWidget(QLabel(i18n.c("rk_pa_turn")))
        row.addWidget(sp)
        row.addStretch(1)
        lay.addLayout(row)

    def set_pa(self, v):
        self.pa = v
        for n, st in enumerate(self.ctl.steps[:-1], self.offset):
            st.title, st.end_turn_before = self.step_title(n, self.offset + len(self.ctl.steps) - 1), n > 0 and n % v == 0
        self.ctl.refresh()

    def step_title(self, n, total):
        return f"Pirouette {n + 1}/{total} · tour {n // self.pa + 1}, PA {n % self.pa + 1}/{self.pa}"

    def hud(self, step, idx):
        steps = self.ctl.steps
        if step.new_plan:
            return []
        n, total, s = self.offset + idx, self.offset + len(steps) - 1, step.state
        out = [("Pirouette", f"{n + 1}/{total}", None), ("Pirouettes avant de passer", str(min(self.pa - n % self.pa, total - n)), "#8fd0ff"),
               ("Coins restants", str(s.pinks), "#ff8fdc")]
        for j in range(idx + 1, len(steps)):
            if steps[j].state.pinks < s.pinks:
                out.append(("Prochain coin dans", f"{j - idx} pirouette{'s' if j - idx > 1 else ''}", None))
                break
        return out

    def board_colors(self):
        g = self.start_grid
        if g is None:
            return {}
        return {rc(i): GLYPH_QC[g[i]] for i in range(R.N) if i not in R.WALL}

    def doubtful(self):
        if self.reading is None or self.offset or (self.solve_from and self.solve_from.traj != (R.START,)):
            return []
        return [rc(i) for i in self.reading.doubtful() if self.reading.doubt.get(i, 1) < 0.25]

    # -- lecture
    def primary(self, rgb):
        if rgb is None:
            return "Capture d'écran impossible (jeu en plein écran exclusif ?)."
        try:
            geo = detect.find_geometry(rgb)
        except detect.DetectError as exc:
            if self.geo is None:
                return f"Plateau non trouvé : {exc}. Utilisez « Calibrer à la main »."
            geo = self.geo
        self.geo = geo
        self.reading = detect.read_board(rgb, geo)
        self.start_grid = self.reading.grid
        self.solve_from, self.offset = R.start_state(self.start_grid), 0
        self.ctl.start_solve()
        n = len(self.doubtful())
        return "Plateau lu." + (f" {n} case(s) douteuse(s) « ? » : vérifiez-les." if n else "")

    def edit_cell(self, cell, sens):
        if self.start_grid is None:
            return False
        if self.offset or (self.ctl.step_idx > 0):
            self.ctl.say("Les couleurs se corrigent avant la première pirouette (sinon : Recommencer).")
            return False
        i = cell[0] * R.W + cell[1]
        if i not in R.PLAYABLE:
            return False
        g = bytearray(self.start_grid)
        g[i] = ORDER[(ORDER.index(g[i]) + sens) % 4] if g[i] in ORDER else R.YELLOW
        self.start_grid = bytes(g)
        if self.reading:
            self.reading.doubt[i] = 1.0
        self.solve_from, self.offset = R.start_state(self.start_grid), 0
        return True

    def reset(self):
        if self.start_grid is not None:
            self.solve_from, self.offset = R.start_state(self.start_grid), 0

    def resume(self):
        st = self.ctl.current_step()
        if st.new_plan:
            self.ctl.say("Les 4 coins sont pris : rien à recalculer.")
            return False
        self.solve_from, self.offset = st.state, self.offset + self.ctl.step_idx
        return True

    # -- calcul
    def solve(self, progress):
        if self.solve_from is None:
            return [], "Lisez d'abord le plateau."
        kw = {}
        if self.widths:
            kw["widths"] = self.widths
        res = solver.solve(self.solve_from, budget_s=self.budget or float(self.ctl.conf.get("budget_s", 12)),
                           progress=lambda w, b: progress(
                               f"Recherche (faisceau {w:,}) : {len(b.moves)} bonds" if b.ok else
                               f"Recherche (faisceau {w:,})…"), **kw)
        self.widths = self.budget = None
        if not res.ok:
            return [], "Pas de solution trouvée : vérifiez les couleurs lues."
        steps = self.make_steps(self.solve_from, res.moves, self.offset)
        total = self.offset + len(res.moves)
        return steps, (f"{len(res.moves)} pirouettes à jouer ({(total + self.pa - 1) // self.pa} tours de {self.pa} PA) · "
                       f"calcul {res.seconds:.1f} s, moteur {res.engine}")

    def search_more(self, progress):
        self.widths, self.budget = (100000, 400000), 90
        return self.solve(progress)

    def make_steps(self, start, moves, offset):
        before, final = solver.states_along(start, moves)
        total = offset + len(moves)
        steps = []
        for k, (s0, d, log) in enumerate(before):
            n = offset + k
            tgt = R.STEP[s0.pos, d]
            land = before[k + 1][0].pos if k + 1 < len(before) else final.pos
            name = R.DIRS[d][0]
            eff = ", ".join(dict.fromkeys(e for e, _ in log)) or "case vide"
            marks = [Mark(rc(s0.pos), base.ME), Mark(rc(tgt), base.TARGET, "1")]
            if land != tgt:
                marks.append(Mark(rc(land), base.LAND, "arrivée"))
            for j in (1, 2):
                if k + j < len(before):
                    sj, dj, _ = before[k + j]
                    marks.append(Mark(rc(R.STEP[sj.pos, dj]), base.NEXT, str(j + 1)))
            steps.append(Step(
                title=self.step_title(n, total),
                text=f"Pirouette majestueuse : visez la case {R.DIR_FR[name]} ({R.NAMES[s0.grid[tgt]]}) → {eff}",
                marks=marks, click=rc(tgt), end_turn_before=(n > 0 and n % self.pa == 0),
                board={rc(i): GLYPH_QC[s0.grid[i]] for i in range(R.N) if i not in R.WALL}, state=s0,
                acts=[("bond", f"Pirouette {ARROWS[R.DIR_FR[name]]}")], why=self.reason(s0, tgt, land)))
        steps.append(Step(title=f"Terminé : 4 coins pris en {total} pirouettes 🎉", text="Rainikrone est consolée.",
                          marks=[Mark(rc(final.pos), base.ME)],
                          board={rc(i): GLYPH_QC[final.grid[i]] for i in range(R.N) if i not in R.WALL},
                          state=final, new_plan=True))
        return steps

    @staticmethod
    def reason(s, tgt, land):
        c = s.grid[tgt]
        if c == R.PINK:
            return "Ce bond prend un coin rose."
        if c == R.GREEN:
            return "Vert : vous revenez sur la case précédente, cette case devient jaune."
        if c == R.BLACK:
            return "Noir : retour à la dernière case vide visitée, cette case devient rouge."
        if c == R.RED:
            return "Rouge : vous restez ici et les 4 cases voisines changent de couleur."
        if c == R.YELLOW:
            return "Jaune : vous avancez encore d'une case, et l'effet suivant s'enchaîne."
        return "Case vide : sans effet."

    # -- vérification après un bond
    def verify(self, rgb, step_idx):
        steps = self.ctl.steps
        if not steps or self.reading is None or self.geo is None:
            return "", [], None
        centers = self.reading.centers

        def bad_for(state):
            return detect.mismatches(rgb, self.geo, state.grid, centers, detect.hidden_by_player(state.pos))

        cur = steps[step_idx].state
        bad = bad_for(cur)
        if len(bad) <= 1:
            return "Plateau conforme à la prévision ✔", [], None
        prev = steps[step_idx - 1].state if step_idx > 0 else None
        cands = []
        for b, label in ((prev, "autre bond"), (cur, "bond en plus")):
            if b is None:
                continue
            for d in range(4):
                n = R.jump(b, d)
                if n is not None:
                    cands.append((n, label))
        if prev is not None:
            cands.append((prev, "pas fait"))
        scored = sorted(((len(bad_for(s)), i, s, lab) for i, (s, lab) in enumerate(cands)), key=lambda t: t[:2])
        if scored and scored[0][0] <= 1 and scored[0][0] < len(bad):
            _, _, s, lab = scored[0]
            if lab == "pas fait":
                return "Le bond n'a pas encore eu lieu : je reviens d'un cran.", [], ("back", 1)
            done = self.offset + step_idx + (1 if lab == "bond en plus" else 0)
            self.solve_from, self.offset = s, done
            return f"Écart repéré ({lab}) : je me recale et je recalcule la suite.", [], ("resolve", None)
        return (f"{len(bad)} case(s) ne correspondent pas à la prévision (en rouge). Animation en cours ? "
                "Réessayez F9.", [rc(i) for i in bad], None)
