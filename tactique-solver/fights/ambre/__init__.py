"""Le serment de l'ambre (Ocre d'ambre) : Memory de 32 Malters. Le plan avance au rythme des réponses du joueur."""
from PyQt6.QtWidgets import QCheckBox, QComboBox, QHBoxLayout, QLabel, QPushButton, QSpinBox

from .. import base
from ..base import Mark, Step
from . import brain as B, detect, rules as R

COL = {"bois": "#e0a458", "epik": "#8dd35f", "trio": "#e77ad0", "zerb": "#6fb7ff", B.MALTER: "#f1e9d2"}
LETTER = {"bois": "B", "epik": "É", "trio": "T", "zerb": "Z", B.MALTER: "·"}
ZONE_COL = {"n": "#6e3e26", "o": "#6e3e26", "s": "#6e3e26", "e": "#6e3e26", "c": "#42662b", "d": "#472718"}
MODES = ("Malter repéré / vide", "Malter démoniaque", "Corriger un type")
NAMES = {"n": "îlot nord", "o": "îlot ouest", "s": "îlot sud", "e": "îlot est", "d": "perchoir"}


class Ambre(base.Fight):
    key = "ambre"
    title = "Ocre d'ambre (Memory)"
    rows, cols = R.H, R.W
    help = ("1. Calibrez une fois (votre case de départ), puis F6.\n"
            "2. Après Prescience : F6 lit les glyphes verts (F10 corrige) puis F7.\n"
            "3. Après Intuition / Perception : cliquez le type de la case « 1 », « 2 »…")
    calib_refs = ((R.START, "votre case de DÉPART (centre de l'îlot central)"),
                  (None, "le centre d'une autre case, loin sur la droite ou la gauche"))
    calib_fit = True
    can_read_screen = True
    primary_label = "Commencer / lire les glyphes  (F6)"

    def __init__(self, ctl):
        super().__init__(ctl)
        self.s = B.State(hover=False)
        self.ask = None                  # question en cours : {"kind", "cells", "got"}
        self.doubt = []
        self.past = []                   # états d'avant chaque réponse (⌫)
        self.skip = set()                # questions ignorées ce tour-ci
        self.mode = self.sp_turn = self.sp_pv = self.cb_hover = self.lbl = None
        self.silent = False

    # -- plateau
    def playable(self, r, c):
        return (r, c) in R.ZONE

    def board_colors(self):
        return self.colors(self.s)

    def colors(self, s):
        out = {c: ZONE_COL[z] for c, z in R.ZONE.items()}
        for c, v in s.know.items():
            out[c] = "#1d1712" if v == B.EMPTY or c in s.dead else COL[v]
        return out

    def board_marks(self):
        return [Mark(self.s.me, base.ME)] + ([Mark(self.s.demon, base.DANGER)] if self.s.demon else [])

    def memory(self, s, skip=()):
        """Ce qu'on sait, posé sur la carte : une pastille par Malter encore en jeu."""
        return [Mark(c, base.MEMO, LETTER[s.know[c]], COL[s.know[c]]) for c in sorted(s.alive()) if c not in skip]

    def doubtful(self):
        return self.doubt

    def keep_clear(self):
        more = self.ask["cells"] if self.ask and self.ask["kind"] in ("glyph", "hover", "demon") else []
        return self.s.alive() + ([self.s.demon] if self.s.demon else []) + more

    def on_calibrated(self, cell):
        if self.s.turn == 1 and cell in R.CENTER and not self.s.obs:
            self.s.me = cell

    # -- boutons
    def build_controls(self, lay):
        row = QHBoxLayout()
        for t in R.TYPES + (B.EMPTY,):
            b = QPushButton(R.FR.get(t, "Vide"))
            b.setStyleSheet(f"color: {COL.get(t, '#d8ccb8')}; font-weight: 700; padding: 5px 4px;")
            b.clicked.connect(lambda _=False, k=t: self.ctl.guard(self.answer, k))
            row.addWidget(b)
        lay.addLayout(row)
        row = QHBoxLayout()
        for txt, tip, fn in (("Valider", "Valider les cases pointées (glyphes ou îlot survolé)", self.validate),
                             ("Je ne sais pas", "Passer cette question", self.ignore),
                             ("⌫", "Revenir avant la dernière réponse", self.undo)):
            b = QPushButton(txt)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, f=fn: self.ctl.guard(f))
            row.addWidget(b)
        lay.addLayout(row)
        row = QHBoxLayout()
        self.sp_turn, self.sp_pv = QSpinBox(), QSpinBox()
        for w, n, hi, k in ((self.sp_turn, "Tour", 31, "turn"), (self.sp_pv, "PV", R.PV, "pv")):
            w.setRange(1, hi)
            w.valueChanged.connect(lambda v, k=k: self.set_val(k, v))
            row.addWidget(QLabel(n))
            row.addWidget(w)
        self.mode = QComboBox()
        self.mode.addItems(MODES)
        self.mode.setToolTip("Ce que font un clic dans le petit plateau et F10. Sur l'îlot central : votre position.")
        row.addWidget(self.mode, 1)
        lay.addLayout(row)
        self.cb_hover = QCheckBox("Repérer en survolant avec Perception (gratuit, plus long)")
        self.cb_hover.setChecked(self.s.hover)
        self.cb_hover.setToolTip("Sans lancer le sort : l'infobulle de votre personnage annonce +1 PV sur un Malter.")
        self.cb_hover.toggled.connect(self.set_hover)
        lay.addWidget(self.cb_hover)
        self.lbl = QLabel("")
        self.lbl.setWordWrap(True)
        lay.addWidget(self.lbl)
        self.show()

    def show(self):
        if self.lbl is None:
            return
        self.silent = True
        self.sp_turn.setValue(min(31, self.s.turn))
        self.sp_pv.setValue(max(1, self.s.pv))
        self.silent = False
        s = self.s
        self.lbl.setText(f"Paires : {len(s.dead) // 2}/16 · repérés : "
                         + ", ".join(f"{R.NAME[z]} {len(s.found(z))}/8" for z in "nose"))

    def set_val(self, k, v):
        if not self.silent and self.ctl.solving is None:
            self.sync()
            old = self.s.turn
            self.s = self.s.copy(**{k: v})
            if k == "turn":
                self.s.cd = max(0, self.s.cd - max(0, v - old))      # tours sautés : la relance du Bouclier avance
                self.s.demon = R.PERCH if R.demon_zone(v) == "d" else None
                self.skip = set()
            self.ctl.start_solve()

    def set_hover(self, v):
        if self.ctl.solving is None:
            self.sync()
            self.s = self.s.copy(hover=v)
            if self.ctl.steps:
                self.ctl.start_solve()
        elif self.s.hover != v:
            self.cb_hover.setChecked(self.s.hover)

    def sync(self):
        """L'étape affichée devient l'état réel : les sorts d'avant ont été joués."""
        st = self.ctl.current_step()
        if self.ctl.step_idx > 0 and st is not None and st.state is not None and not st.new_plan:
            self.s = st.state.copy()

    def resume(self):
        self.past.append((self.s, set(self.skip)))
        self.sync()
        self.show()
        return True

    # -- réponses
    def commit(self, s):
        """Nouvel état connu : on refait le plan du tour."""
        self.past.append((self.s, set(self.skip)))
        self.s, self.ask, self.doubt = s, None, []
        self.show()
        self.ctl.start_solve()

    def asking(self):
        """La question de la dernière étape du plan."""
        steps = self.ctl.steps
        return self.ask if steps and steps[-1].ask and self.ctl.solving is None else None

    def qstep(self):
        """Répondre vaut pour les étapes d'avant : elles ont été jouées."""
        self.ctl.step_idx = len(self.ctl.steps) - 1
        return self.ctl.steps[-1]

    def answer(self, what):
        q = self.asking()
        if not q or q["kind"] not in ("intuition", "perception"):
            if self.ctl.solving is None:
                self.ctl.say("Rien à identifier pour l'instant : suivez l'étape affichée.")
            return
        self.ctl.say("")
        cell = q["cells"][len(q["got"])]
        if what == B.EMPTY and self.s.know.get(cell, B.EMPTY) != B.EMPTY:
            self.ctl.say("Un Malter était repéré sur cette case : noté vide.")
        q["got"][cell] = what
        if len(q["got"]) < len(q["cells"]):
            self.ask_step(self.qstep(), q)
            self.ctl.refresh()
            return
        s = self.qstep().state
        if q["kind"] == "perception":
            s = B.perceive(s, cell, what)
        else:
            s = s.copy(intuition=True)
            for c, v in q["got"].items():
                s.learn(c, v)
        if self.s.by_isle and not s.by_isle:
            self.ctl.say("Plus de 2 Malters du même type sur un îlot : les paires sont cherchées sur toute la carte.")
        self.commit(s)

    def validate(self):
        q = self.asking()
        if not q or q["kind"] not in ("glyph", "hover"):
            return
        s = self.qstep().state
        if q["kind"] == "glyph":
            s = B.glyphs(B.cast_prescience(s, q["at"], q["pm"]), q["at"], set(q["got"]))
        else:
            s = s.copy(noted=s.noted | {q["zone"]})
            for c in R.ISLES[q["zone"]]:
                if s.obs.get(c) not in R.TYPES:
                    s.obs[c] = B.MALTER if c in q["got"] else B.EMPTY
            s.rebuild()
        over = [R.NAME[z] for z in "nose" if len(s.found(z)) > R.PER_ISLE]
        if over:
            self.ctl.say(f"Plus de 8 Malters sur l'îlot {over[0]} : corrigez avant de valider.")
            return
        self.ctl.say("")
        self.commit(s)

    def confirm(self):
        q = self.asking()
        if q and q["kind"] == "glyph" and not q["got"]:
            self.ctl.say("Aucun glyphe pointé. S'il n'y en a vraiment aucun : bouton Valider.")
        else:
            self.validate()

    def ignore(self):
        q = self.asking()
        if q:
            s = self.qstep().state
            if q["kind"] == "perception":        # sort non lancé ou oublié : on n'insiste pas ce tour-ci
                s = s.copy(casts=R.MAX_PERCEPTION)
            self.past.append((self.s, set(self.skip)))
            self.skip.add(q["kind"])
            self.s, self.ask, self.doubt = s, None, []
            self.ctl.start_solve()

    def undo(self):
        if self.ctl.solving is not None:
            return
        if self.ask and self.ask["got"] and self.asking():
            self.ask["got"].popitem()
            self.ask_step(self.qstep(), self.ask)
            self.ctl.refresh()
        elif self.past:
            self.s, self.skip = self.past.pop()
            self.ask = None
            self.show()
            self.ctl.start_solve()

    def edit_cell(self, cell, sens):
        if cell not in R.ZONE:
            return False
        z, q = R.ZONE[cell], self.asking()
        mode = self.mode.currentIndex() if self.mode else 0
        if z == "c":
            self.sync()
            self.s = self.s.copy(me=cell)
            return bool(self.ctl.steps)
        if q and q["kind"] == "demon" or mode == 1:
            if q and q["kind"] != "demon":
                self.past.append((self.s, set(self.skip)))
            if q:
                self.qstep()
            self.sync()
            self.s = self.s.copy(demon=cell)
            self.ask = None
            self.ctl.start_solve()
            return False
        if z == "d":
            return False
        if q and q["kind"] in ("glyph", "hover") and mode == 0:
            if cell in q["cells"]:
                if cell in q["got"]:
                    del q["got"][cell]
                else:
                    q["got"][cell] = B.MALTER
                self.doubt = [d for d in self.doubt if d != cell]
                self.ask_step(self.qstep(), q)
            return False
        self.sync()
        cyc = [None, B.MALTER, B.EMPTY] if mode == 0 else [None, B.MALTER, *R.TYPES, B.EMPTY]
        self.past.append((self.s, set(self.skip)))
        s = self.s.copy()
        cur = s.obs.get(cell)
        s.learn(cell, cyc[((cyc.index(cur) if cur in cyc else 1) + sens) % len(cyc)])
        s.dead -= {cell}
        s.shown -= set() if s.know.get(cell, B.EMPTY) != B.EMPTY else {cell}
        s.now = tuple(c for c in s.now if c != cell)
        self.s = s
        self.show()
        return bool(self.ctl.steps)

    def primary(self, rgb):
        q = self.asking()
        if not q or q["kind"] != "glyph":
            self.sync()
            self.ctl.start_solve()
            return "" if self.geo is not None else "Pas de calibration : le plan n'est montré que dans le panneau."
        if self.geo is None:
            return "Calibrez d'abord (2 clics), ou pointez les glyphes dans le petit plateau puis Valider."
        if rgb is None:
            return "Capture d'écran impossible (jeu en plein écran exclusif ?)."
        got, self.doubt, out = detect.read_glyphs(rgb, self.geo, q["cells"])
        q["got"] = {c: B.MALTER for c in got}
        self.ask_step(self.qstep(), q)
        msg = f"{len(got)} glyphes lus. Corrigez avec F10 si besoin, puis Valider."
        if not got:
            msg = "Aucun glyphe lu : ont-ils disparu ? Pointez-les avec F10, ou Valider s'il n'y en a pas."
        return msg + (f" {len(out)} cases hors de l'écran." if out else "")

    def reset(self):
        self.s = B.State(hover=self.s.hover)
        self.ask, self.doubt, self.past, self.skip = None, [], [], set()
        self.show()

    # -- plan du tour
    def solve(self, progress):
        s = self.s.copy()
        self.ask = None
        if s.won():
            return [Step("Toutes les paires sont trouvées 🎉", "Passez votre tour : le combat se termine.",
                         [Mark(s.me, base.ME)], state=s, board=self.colors(s), acts=[("win", "Gagné : passe")])], ""
        if s.turn > R.LAST_TURN:
            return [], "Tour 31 : le combat est perdu."
        steps = []
        if s.demon is None and "demon" not in self.skip:
            z = R.demon_zone(s.turn)
            return self.finish([], s, dict(kind="demon", cells=list(R.ISLES[z]), got={}),
                               "Où est le Malter démoniaque ?",
                               f"Le Malter rouge a changé de place ({NAMES[z]}) : F10 sur sa case.", [("read", "Malter rouge")],
                               "Finir le tour dans sa vue coûte 10 PV.")
        if B.want_shield(s):
            steps.append(self.step(s, "Bouclier d'ambre", "Lancez Bouclier d'ambre sur vous.", [Mark(s.me, base.TARGET, "1")],
                                   [("shield", "Bouclier")], "Aucune case à l'abri à portée ce tour-ci.", s.me))
            s = B.cast_shield(s)
        z = B.hover_isle(s)
        if z and "hover" not in self.skip:
            return self.finish(steps, s, dict(kind="hover", zone=z, cells=list(R.ISLES[z]),
                                              got={c: B.MALTER for c in s.found(z)}),
                               f"Survolez l'{NAMES[z]}",
                               f"Choisissez Perception SANS lancer et survolez l'{NAMES[z]} : F10 sur chaque case où votre "
                               "infobulle annonce +1 PV, puis Valider.", [("read", "Survoler")], "8 Malters par îlot.")
        b = B.best_prescience(s) if "glyph" not in self.skip else None
        if b:
            cell, pm, gain = b
            if cell != s.me:
                steps.append(self.step(s, "Déplacez-vous", "Allez sur la case 1.", [Mark(cell, base.TARGET, "1")],
                                       [("walk", "Aller")], "De là, on voit le plus de cases inconnues.", cell))
                s = s.copy(me=cell, pm=pm)
            return self.finish(steps, s, dict(kind="glyph", at=cell, pm=pm, cells=B.glyph_cells(s, cell), got={}),
                               "Prescience de Terrakourial",
                               "Lancez Prescience, puis F6 pour lire les glyphes ; corrigez (F10) et Valider.",
                               [("sense", "Prescience")], f"Environ {gain:.0f} Malters attendus.")
        b = B.best_intuition(s) if not s.intuition and "intuition" not in self.skip else None
        if b:
            return self.finish(steps, s, dict(kind="intuition", at=b[0], cells=b[1], got={}), "Intuition fossile", "",
                               [("cross", "Intuition")], "La croix qui renseigne le plus.")
        n = 0
        while (b := B.next_perception(s)) is not None:
            cell, p, why = b
            n += 1
            known = s.know.get(cell)
            if known not in R.TYPES:
                return self.finish(steps, s, dict(kind="perception", cells=[cell], got={}),
                                   f"Perception ambrée {n if len(s.now) + 1 == n else len(s.now) + 1}", "",
                                   [("reveal", "Perception")], why)
            marks = [Mark(cell, base.TARGET, str(len(s.now) + 1))]
            other = [y if x == cell else x for x, y in B.pairs(s) if cell in (x, y)] if not s.now else []
            if other:
                marks.append(Mark(other[0], base.NEXT, "2"))
            steps.append(self.step(s, f"Perception : {R.FR[known]}", f"Perception ambrée sur le {R.FR[known]} connu "
                                   f"(case {len(s.now) + 1}).", marks, [("reveal", R.FR[known])], why, cell))
            s = B.perceive(s, cell, known)
        p, d = B.shelter(s)
        if p != s.me:
            steps.append(self.step(s, "À l'abri", "Finissez votre tour sur la case 1.", [Mark(p, base.TARGET, "1")],
                                   [("walk", "S'abriter")], self.danger_text(s, d), p))
            s = B.move(s, p)
        st = self.step(s, "Passez votre tour", "Passez votre tour ici.", [], [("pass", "Passer le tour")],
                       self.danger_text(s, d), None)
        st.ends_turn = True
        steps.append(st)
        nx = B.end_turn(s)
        steps.append(Step(f"Tour {nx.turn}", "Calcul du tour suivant…", [Mark(nx.me, base.ME)], state=nx,
                          board=self.colors(nx), new_plan=True))
        return steps, f"Tour {s.turn} sur {R.LAST_TURN} · {len(s.dead) // 2} paires sur 16."

    @staticmethod
    def danger_text(s, d):
        if s.shield:
            return "Bouclier actif : aucun dégât."
        if d < 0.5:
            return "Hors de vue du Malter démoniaque et des Malters révélés."
        if s.demon is None:
            return f"Place du Malter démoniaque inconnue : risque moyen de {d:.0f} PV."
        return f"Dégâts prévus ici : {d:.0f} PV."

    def step(self, s, title, text, marks, acts, why, click):
        ms = [Mark(s.me, base.ME)] + marks
        if s.demon:
            ms.append(Mark(s.demon, base.DANGER, "!"))
        ms += self.memory(s, {m.cell for m in marks})
        left = R.LAST_TURN - s.turn + 1
        stats = [("PV", str(s.pv), "#ff9a8a"), ("Paires", f"{len(s.dead) // 2}/16", "#8dffb0"),
                 ("Tours restants", str(left), "#ff9a8a" if left <= 16 - len(s.dead) // 2 else None),
                 ("Bouclier", "actif" if s.shield else f"dans {s.cd} t." if s.cd else "prêt", "#6fd3ff" if not s.cd else None)]
        return Step(f"Tour {s.turn} · {title}", text, ms, click=click, board=self.colors(s), state=s, acts=acts, why=why,
                    stats=stats)

    def finish(self, steps, s, q, title, text, acts, why):
        """Dernière étape : elle attend une réponse du joueur."""
        st = self.step(s, title, text, [], acts, why, None)
        st.ask = True
        self.ask = q
        self.ask_step(st, q)
        return steps + [st], "En attente de votre réponse (boutons de type, F10 ou Valider)."

    def ask_step(self, st, q):
        """Remet les marques et la consigne d'une étape-question selon ce qui est déjà répondu."""
        s, kind = st.state, q["kind"]
        marks = [Mark(s.me, base.ME)]
        if s.demon:
            marks.append(Mark(s.demon, base.DANGER, "!"))
        if kind in ("intuition", "perception"):
            left = [c for c in q["cells"] if c not in q["got"]]
            if kind == "intuition":
                marks += [Mark(c, base.INFO) for c in R.cross(q["at"]) if c not in q["cells"]]
                marks.append(Mark(q["at"], base.GOAL, "viser"))
                st.text = (f"Intuition fossile centrée sur la case « viser », puis dites ce qu'il y a en "
                           f"{q['cells'].index(left[0]) + 1}" + (f" (encore {len(left)} cases)." if len(left) > 1 else "."))
            else:
                st.text = "Perception ambrée sur la case 1, puis dites quel Malter apparaît."
            marks += [Mark(c, base.TARGET if c == left[0] else base.NEXT, str(q["cells"].index(c) + 1)) for c in left]
        elif kind in ("glyph", "hover"):
            marks += [Mark(c, base.LAND) for c in q["got"]]
            marks += [Mark(c, base.INFO) for c in q["cells"] if c not in q["got"]] if kind == "hover" else []
        else:
            marks += [Mark(c, base.INFO) for c in q["cells"]]
        used = {m.cell for m in marks} if kind != "hover" else set(q["got"])
        marks += self.memory(s, used)
        marks += [Mark(c, base.MEMO, LETTER.get(v, "–"), COL.get(v, "#a9b8ba")) for c, v in q["got"].items()
                  if kind == "intuition"]
        board = self.colors(s)
        board.update({c: COL.get(v, "#1d1712") for c, v in q["got"].items()})
        st.marks, st.board = marks, board

    def on_step(self, idx):
        """Les étapes sans question se jouent en avançant ; au bout du tour, le suivant se calcule."""
        st = self.ctl.steps[idx]
        if st.new_plan:
            self.past.append((self.s, set(self.skip)))
            self.skip = set()
            self.s, self.ask, self.doubt = st.state, None, []
            self.show()
            self.ctl.start_solve()
