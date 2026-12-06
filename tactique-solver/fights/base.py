"""Ce que chaque combat fournit à l'application.

L'application ne connaît aucune règle : elle demande au combat
  - sa grille (taille, cases jouables) et deux cases repères pour la calibration à la main ;
  - de lire l'écran (s'il sait le faire) ;
  - de calculer un plan : une liste d'Étapes ;
et elle affiche chaque Étape par-dessus le jeu et dans le petit plateau du panneau.
"""
from dataclasses import dataclass, field

# Sortes de marques dessinées (couleurs dans app.py)
ME, TARGET, LAND, NEXT, DANGER, INFO, FIRE, GLYPH, WALL, GOAL, PILLAR, MEMO = (
    "me", "target", "land", "next", "danger", "info", "fire", "glyph", "wall", "goal", "pillar", "memo")


@dataclass
class Mark:
    cell: tuple          # (r, c)
    kind: str
    label: str = ""
    color: str = ""      # pastilles MEMO


@dataclass
class Step:
    title: str                                   # « Bond 3/47 · tour 1, PA 3/12 »
    text: str                                    # consigne en clair
    marks: list = field(default_factory=list)    # dessins sur le jeu et le petit plateau
    click: tuple = None                          # case à cliquer (suivi automatique au clic)
    end_turn_before: bool = False                # « passez votre tour » avant cette étape
    board: dict = field(default_factory=dict)    # (r, c) -> couleur "#rrggbb" du petit plateau
    state: object = None                         # état du combat avant l'étape (propre au combat)
    acts: list = field(default_factory=list)     # gestes de l'étape : [(icône, texte court)]
    ends_turn: bool = False                      # cette étape finit le tour
    new_plan: bool = False                       # étape de fin : elle n'appartient pas au tour affiché
    why: str = ""                                # pourquoi ce coup, en une phrase
    ask: bool = False                            # attend une réponse du joueur (bouton, F10)
    stats: list = field(default_factory=list)    # chiffres utiles : [(nom, valeur, couleur ou None)]


class Fight:
    key = ""
    title = ""
    rows = cols = 0
    help = ""                   # consigne courte affichée dans le panneau
    calib_refs = ()             # ((r, c), "texte du clic"), deux cases repères
    calib_me = 0                # clic dont la case est donnée à on_calibrated
    calib_fit = True            # recaler la salle d'après le sol visible
    has_map = True              # sinon : ni calibration, ni petit plateau, ni correction de cases
    can_read_screen = False
    can_verify = False
    needs_geo = False           # rien ne se lit sans calibration : le bouton principal la lance d'abord
    primary_label = "Calculer  (F6)"

    def __init__(self, ctl):
        self.ctl = ctl          # le contrôleur de l'application (say(), conf, geo...)
        self.geo = None         # IsoMap en pixels de capture

    # -- grille
    def playable(self, r, c):
        return 0 <= r < self.rows and 0 <= c < self.cols

    def board_colors(self):
        """Couleurs du petit plateau quand aucune étape n'est affichée : {(r, c): couleur}."""
        return {}

    # -- interface propre au combat (boutons de saisie...)
    def build_controls(self, layout):
        pass

    # -- actions
    def primary(self, rgb):
        """Bouton principal (F6). rgb : capture d'écran (numpy) ou None si le combat n'en a pas besoin.
        Renvoie un message, et lance le calcul via self.ctl.start_solve(...) si besoin."""
        raise NotImplementedError

    def solve(self, progress):
        """Calcul (dans un fil à part). Renvoie (liste d'Étapes, message) ; liste vide si échec."""
        raise NotImplementedError

    def edit_cell(self, cell, sens):
        """Clic sur le petit plateau ; renvoie True si le plan doit être recalculé."""
        return False

    def verify(self, rgb, step_idx):
        """Compare l'écran à l'étape ; renvoie (message, cases en écart, nouvelle étape ou None)."""
        return "", [], None

    def board_marks(self):
        """Marques du petit plateau quand aucune étape n'est affichée."""
        return []

    def doubtful(self):
        return []

    def hud(self, step, idx):
        """Chiffres affichés sous la bande du tour."""
        return step.stats

    def keep_clear(self):
        """Cases que la bande du tour évite si possible de cacher (en plus de celles du plan)."""
        return []

    def on_calibrated(self, cell):
        """Après calibration. cell : case du clic calib_me dans la grille retenue."""

    def on_step(self, idx):
        """Appelé quand une étape devient la courante."""

    def on_solved(self):
        """Appelé quand un plan vient d'être affiché."""

    def resume(self):
        """« Recalculer » en cours de plan : l'étape affichée devient l'état de départ. False : rien à recalculer."""
        return True

    def confirm(self):
        """« Suivant » sur une étape qui attend une réponse."""

    def search_more(self, progress):
        return self.solve(progress)

    def reset(self):
        pass
