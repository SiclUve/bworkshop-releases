"""Traduction FR / EN de l'interface et tutoriels détaillés des 9 combats."""
import re

_LANG = "fr"
_HK = {}
_HK_RE = re.compile(r"\b(F5|F6|F7|F8|F9|F10|F11)\b")


def get_lang():
    return _LANG


def set_lang(lang):
    global _LANG
    _LANG = "en" if str(lang).lower().startswith("en") else "fr"
    return _LANG


def set_hotkeys(hk_map):
    """hk_map : {'F6': 'Ctrl+F6', 'F7': 'F2', ...} pour adapter tutoriels, guides et boutons."""
    global _HK
    _HK = dict(hk_map or {})


def apply_hotkeys(text):
    if not _HK or not text or not isinstance(text, str):
        return text
    return _HK_RE.sub(lambda m: _HK.get(m.group(1), m.group(1)), text)


UI = {
    "fr": {
        "tip_help": "Légende & raccourcis",
        "tip_compact": "Mode minimal (combat)",
        "tip_full": "Mode complet ({key})",
        "tip_fold": "Replier",
        "tip_unfold": "Déplier",
        "tip_close": "Quitter",
        "tip_lang": "Changer de langue (Français / English)",
        "guide_title": "MARCHE À SUIVRE",
        "btn_tutorial": "Tutoriel",
        "tip_tutorial": "Expliquer comment fonctionne le solveur de ce combat",
        "btn_prev": "◀  {k}",
        "btn_next": "Fait  {k} ▶",
        "btn_verify": "Vérifier  {k}",
        "btn_solve": "Recalculer",
        "btn_more": "Chercher plus",
        "btn_reset": "Recommencer",
        "btn_calib": "Calibrer (2 clics)",
        "btn_opts_closed": "Options ▸",
        "btn_opts_open": "Options ▾",
        "cb_follow": "Avancer tout seul quand je clique la case visée",
        "cb_verify": "Vérifier le plateau après chaque action",
        "cb_sound": "Bip discret (fin de calcul > 2 s ou écart F9)",
        "cb_focus": "Raccourcis et suivi actifs uniquement sur Dofus",
        "mode_simple": "Affichage simple",
        "mode_detail": "Affichage détaillé",
        "cb_why": "Pourquoi",
        "tip_why": "Une phrase d'explication sous la bande (affichage détaillé)",
        "btn_place": "Placer la bande",
        "lbl_screen": "Écran",
        "lbl_lang": "Langue",
        "btn_hotkeys": "Raccourcis…",
        "btn_clear_calib": "Effacer calib",
        "btn_conf_dir": "Dossier config",
        "pill_solving": "Calcul…",
        "pill_calib_ok": "Calibré",
        "pill_calib_need": "À calibrer",
        "pill_ready": "Prêt",
        "kc_read": "Lire",
        "kc_prev": "Préc.",
        "kc_next": "Fait",
        "kc_toggle": "Overlay",
        "kc_edit": "Corriger",
        "kc_compact": "Minimal",
        "hk_title": "Raccourcis clavier",
        "hk_read": "Lire / calculer",
        "hk_next": "Étape suivante",
        "hk_prev": "Étape précédente",
        "hk_toggle": "Afficher / cacher l'overlay",
        "hk_edit": "Corriger sous la souris",
        "hk_verify": "Vérifier l'écran",
        "hk_compact": "Mode minimal (panneau)",
        "hk_info": "Choisissez une touche dans la liste (ou tapez une combinaison pynput, ex. <ctrl>+r).",
        "hk_default": "Par défaut",
        "hk_save": "Enregistrer",
        "hk_cancel": "Annuler",
        "close": "Fermer",
        "legend_title": "Légende & raccourcis",
        "legend_colors": "Couleurs sur la carte",
        "legend_keys": "Raccourcis clavier",
        "legend_body": (
            "<b style='color:#5ef0ff'>■ Cyan « 1 »</b> : case à viser maintenant<br>"
            "<b style='color:#f1e9d2'>■ Clair « 2 », « 3 »</b> : coups suivants du tour<br>"
            "<b style='color:#ff7ad9'>■ Rose</b> : case d'arrivée / échange<br>"
            "<b style='color:#ffffff'>□ Blanc pointillé</b> : votre position<br>"
            "<b style='color:#8dffb0'>■ Vert</b> : objectif / sortie<br>"
            "<b style='color:#ff8a7a'>▨ Hachures rouges</b> : case mortelle ou risquée<br>"
            "<b style='color:#ffffff'>?</b> : lecture incertaine (vérifiez avant de jouer)<br>"
            "<b style='color:#ff8a7a'>≠</b> : écart détecté avec l'écran"
        ),
        "legend_keys_body": (
            "<b>{read}</b> : lire l'écran et calculer<br>"
            "<b>{next} / {prev}</b> : étape suivante / précédente<br>"
            "<b>{toggle}</b> : afficher ou cacher l'overlay<br>"
            "<b>{edit}</b> : corriger la case sous la souris<br>"
            "<b>{verify}</b> : vérifier l'écran par rapport au plan<br>"
            "<b>{compact}</b> : basculer le mode minimal du panneau"
        ),
        "tut_title": "Tutoriel — {fight}",
        "tut_how": "Comment fonctionne le solveur",
        "tut_steps": "Étapes en combat",
        "tut_tips": "Astuces & points d'attention",
        "tut_note": "100 % passif : aucun OCR, aucun clic automatique, aucune interaction avec les fichiers ou la mémoire du jeu.",
        "place_prompt": "Cliquez où placer le haut de la bande du tour\nEspace : placement automatique · Échap : annuler",
        "calib_confirm": "La grille colle aux cases ?  Entrée : valider · flèches : déplacer · + / - : taille · Retour arrière : recommencer · Échap : annuler",
        "calib_click": "Cliquez {ref}   (Échap : annuler)",
        "hud_pass_turn": "Passer le tour",
        "hud_pass": "Passer",
        "hud_end_first": "Passez votre tour d'abord. Ensuite : ",
        "say_hk_unavail": "Raccourcis clavier indisponibles ({err}) : utilisez les boutons.",
        "say_hk_dup": "Touche en double ({dup}) : choisissez des touches différentes.",
        "say_hk_invalid": "Raccourcis invalides ({err}).",
        "say_hk_saved": "Raccourcis enregistrés et actifs.",
        "say_calib_cleared": "Calibration effacée pour ce combat.",
        "say_calib_cancel": "Calibration annulée.",
        "say_calib_saved": "Calibration enregistrée.",
        "say_place_cancel": "Placement annulé.",
        "say_place_saved": "Placement enregistré.",
        "say_capture_fail": "Capture d'écran impossible (jeu en plein écran exclusif ?).",
        "say_overlay_on": "Overlay affiché",
        "say_overlay_off": "Overlay caché",
        "say_solving": "Calcul en cours…",
        "say_reset": "Combat remis à zéro.",
        "btn_cancel_solve": "Annuler",
        "step_end_turn": "Passez votre tour",
    },
    "en": {
        "tip_help": "Legend & hotkeys",
        "tip_compact": "Minimal mode (in combat)",
        "tip_full": "Full mode ({key})",
        "tip_fold": "Collapse",
        "tip_unfold": "Expand",
        "tip_close": "Quit",
        "tip_lang": "Switch language (Français / English)",
        "guide_title": "HOW TO PLAY",
        "btn_tutorial": "Tutorial",
        "tip_tutorial": "Explain how this fight's solver works",
        "btn_prev": "◀  {k}",
        "btn_next": "Done  {k} ▶",
        "btn_verify": "Verify  {k}",
        "btn_solve": "Recalculate",
        "btn_more": "Search more",
        "btn_reset": "Restart",
        "btn_calib": "Calibrate (2 clicks)",
        "btn_opts_closed": "Options ▸",
        "btn_opts_open": "Options ▾",
        "cb_follow": "Auto-advance when clicking the target cell",
        "cb_verify": "Verify board after each action",
        "cb_sound": "Subtle beep (solve > 2s or F9 mismatch)",
        "cb_focus": "Hotkeys and tracking active only on Dofus",
        "mode_simple": "Simple view",
        "mode_detail": "Detailed view",
        "cb_why": "Why",
        "tip_why": "Show a short explanation below the turn strip (detailed view)",
        "btn_place": "Place strip",
        "lbl_screen": "Screen",
        "lbl_lang": "Language",
        "btn_hotkeys": "Hotkeys…",
        "btn_clear_calib": "Clear calib",
        "btn_conf_dir": "Config folder",
        "pill_solving": "Solving…",
        "pill_calib_ok": "Calibrated",
        "pill_calib_need": "Calibrate",
        "pill_ready": "Ready",
        "kc_read": "Read",
        "kc_prev": "Prev",
        "kc_next": "Done",
        "kc_toggle": "Overlay",
        "kc_edit": "Fix",
        "kc_compact": "Minimal",
        "hk_title": "Keyboard Shortcuts",
        "hk_read": "Read / calculate",
        "hk_next": "Next step",
        "hk_prev": "Previous step",
        "hk_toggle": "Show / hide overlay",
        "hk_edit": "Fix cell under mouse",
        "hk_verify": "Verify screen",
        "hk_compact": "Toggle minimal mode",
        "hk_info": "Pick a key from the list (or type a pynput combo, e.g. <ctrl>+r).",
        "hk_default": "Defaults",
        "hk_save": "Save",
        "hk_cancel": "Cancel",
        "close": "Close",
        "legend_title": "Legend & Shortcuts",
        "legend_colors": "Colors on the board",
        "legend_keys": "Keyboard shortcuts",
        "legend_body": (
            "<b style='color:#5ef0ff'>■ Cyan \"1\"</b>: cell to target right now<br>"
            "<b style='color:#f1e9d2'>■ Cream \"2\", \"3\"</b>: next actions this turn<br>"
            "<b style='color:#ff7ad9'>■ Pink</b>: landing / swap cell<br>"
            "<b style='color:#ffffff'>□ Dotted white</b>: your position<br>"
            "<b style='color:#8dffb0'>■ Green</b>: goal / exit<br>"
            "<b style='color:#ff8a7a'>▨ Red stripes</b>: lethal or risky cell<br>"
            "<b style='color:#ffffff'>?</b>: uncertain reading (check before playing)<br>"
            "<b style='color:#ff8a7a'>≠</b>: mismatch detected with screen"
        ),
        "legend_keys_body": (
            "<b>{read}</b>: read board and calculate<br>"
            "<b>{next} / {prev}</b>: next / previous step<br>"
            "<b>{toggle}</b>: show or hide the overlay<br>"
            "<b>{edit}</b>: fix the cell under the mouse<br>"
            "<b>{verify}</b>: check screen against the plan<br>"
            "<b>{compact}</b>: toggle minimal panel mode"
        ),
        "tut_title": "Tutorial — {fight}",
        "tut_how": "How this solver works",
        "tut_steps": "Step-by-step in combat",
        "tut_tips": "Tips & things to watch out for",
        "tut_note": "100% passive: no OCR, no automated clicks, no interaction with game files or memory.",
        "place_prompt": "Click where to place the top of the turn strip\nSpace: automatic placement · Esc: cancel",
        "calib_confirm": "Does the grid match the tiles?  Enter: confirm · Arrows: nudge · + / -: scale · Backspace: restart · Esc: cancel",
        "calib_click": "Click {ref}   (Esc: cancel)",
        "hud_pass_turn": "End turn",
        "hud_pass": "Pass",
        "hud_end_first": "End your turn first. Then: ",
        "say_hk_unavail": "Global hotkeys unavailable ({err}): use the buttons.",
        "say_hk_dup": "Duplicate hotkey ({dup}): pick different keys.",
        "say_hk_invalid": "Invalid hotkeys ({err}).",
        "say_hk_saved": "Hotkeys saved and active.",
        "say_calib_cleared": "Calibration cleared for this fight.",
        "say_calib_cancel": "Calibration cancelled.",
        "say_calib_saved": "Calibration saved.",
        "say_place_cancel": "Placement cancelled.",
        "say_place_saved": "Placement saved.",
        "say_capture_fail": "Screen capture failed (exclusive fullscreen?).",
        "say_overlay_on": "Overlay shown",
        "say_overlay_off": "Overlay hidden",
        "say_solving": "Calculating…",
        "say_reset": "Fight reset.",
        "btn_cancel_solve": "Cancel",
        "step_end_turn": "End your turn",
    },
}


def t(key, **kw):
    s = UI.get(_LANG, UI["fr"]).get(key) or UI["fr"].get(key, key)
    out = s.format(**kw) if kw else s
    return apply_hotkeys(out) if not kw else out


FIGHT_META = {
    "bolgrot": {
        "fr": {
            "title": "Bolgrot (feux)",
            "sub": "Dofus Turquoise · Feux",
            "primary": "Lire le plateau  (F6)",
            "help": (
                "1. Réglez vos PV et calibrez une fois (Bolgrot → votre case).\n"
                "2. Au début de CHAQUE tour (dès le tour 1) : F6.\n"
                "3. Vérifiez les 6 glyphes et feux (clic ou F10 : vide → feu → glyphe)."
            ),
            "calib": ("la case ORANGE sous le Bolgrot (son centre)", "le centre de VOTRE case"),
        },
        "en": {
            "title": "Bolgrot (flames)",
            "sub": "Turquoise Dofus · Flames",
            "primary": "Read board  (F6)",
            "help": (
                "1. Set your HP and calibrate once (Bolgrot → your cell).\n"
                "2. At the start of EVERY turn (from turn 1): press F6.\n"
                "3. Check the 6 glyphs & flames (click or F10: empty → flame → glyph)."
            ),
            "calib": ("the ORANGE tile under Bolgrot (center)", "the center of YOUR cell"),
        },
    },
    "furye": {
        "fr": {
            "title": "Furye (Turquoise)",
            "sub": "Dofus Turquoise · Vagues",
            "primary": "Lire les monstres  (F6)",
            "help": (
                "1. Calibrez une fois (globe gauche → case rouge droite).\n"
                "2. Au début de chaque tour (après les monstres) : F6.\n"
                "3. Monstre faux ou manquant : F10 sur la case (clic droit = PV)."
            ),
            "calib": ("le globe le plus à GAUCHE", "la case rouge la plus à DROITE"),
        },
        "en": {
            "title": "Furye (Turquoise)",
            "sub": "Turquoise Dofus · Waves",
            "primary": "Read monsters  (F6)",
            "help": (
                "1. Calibrate once (leftmost orb → rightmost red tile).\n"
                "2. At the start of each turn (after monsters act): press F6.\n"
                "3. Wrong or missing monster: F10 on the tile (right-click = HP)."
            ),
            "calib": ("the LEFTMOST orb", "the RIGHTMOST red tile"),
        },
    },
    "minogolem": {
        "fr": {
            "title": "Minogolem (labyrinthe)",
            "sub": "Dofus Pourpre · Labyrinthe",
            "primary": "Calculer  (F6)",
            "help": (
                "0. Au placement, restez sur la case la plus basse du labyrinthe (celle proposée par le jeu).\n"
                "1. Passez le 1er tour sans bouger (sauf si les états sont déjà là au tour 1).\n"
                "2. Pour chaque bloc de 4 états, saisissez les 2 premiers (le reste se déduit).\n"
                "3. Même durée : la ligne sans sablier est l'état déjà joué."
            ),
            "calib": ("la case la plus BASSE du labyrinthe (départ)", "la SORTIE (haut du labyrinthe)"),
        },
        "en": {
            "title": "Minogolem (maze)",
            "sub": "Crimson Dofus · Maze",
            "primary": "Calculate  (F6)",
            "help": (
                "0. During prep, stay on the lowest maze tile (default starting cell).\n"
                "1. Pass turn 1 without moving (unless states already appear on turn 1).\n"
                "2. For each block of 4 states, enter the first 2 (the rest is deduced).\n"
                "3. Same duration: the line without an hourglass is the state already played."
            ),
            "calib": ("the LOWEST tile of the maze (start)", "the EXIT (top of the maze)"),
        },
    },
    "rainikrone": {
        "fr": {
            "title": "Rainikrone (glyphes de couleur)",
            "sub": "Dofus Ivoire · Glyphes",
            "primary": "Lire le plateau  (F6)",
            "help": (
                "1. Tour 1, souris hors du plateau (mode créature conseillé) : F6.\n"
                "2. L'appli trouve le plateau seule et calcule toute la suite.\n"
                "3. Corrigez les éventuelles cases « ? » au clic (ou F10)."
            ),
            "calib": ("le coin ROSE du HAUT", "le coin ROSE du BAS"),
        },
        "en": {
            "title": "Rainikrone (color glyphs)",
            "sub": "Ivory Dofus · Glyphs",
            "primary": "Read board  (F6)",
            "help": (
                "1. Turn 1, mouse outside the board (creature mode recommended): F6.\n"
                "2. The app auto-detects the board and solves the full sequence.\n"
                "3. Fix any \"?\" tile with a click (or F10)."
            ),
            "calib": ("the TOP PINK corner", "the BOTTOM PINK corner"),
        },
    },
    "grougalorasalar": {
        "fr": {
            "title": "Grougalorasalar (piliers)",
            "sub": "Dofus Ébène · Piliers",
            "primary": "Lire le tour et calculer  (F6)",
            "help": (
                "1. Calibrez une fois (centre de la carte) et réglez vos lancers.\n"
                "2. Sans sort sélectionné, appuyez sur F6 au début de CHAQUE tour.\n"
                "3. Contrôlez les piliers et le motif central (clic si besoin) puis jouez."
            ),
            "calib": ("le CENTRE de la carte (votre case de départ)", "le centre d'une autre case, loin sur la droite ou la gauche"),
        },
        "en": {
            "title": "Grougalorasalar (pillars)",
            "sub": "Ebony Dofus · Pillars",
            "primary": "Read turn & solve  (F6)",
            "help": (
                "1. Calibrate once (center of the map) and set your remaining casts.\n"
                "2. With no spell selected, press F6 at the start of EVERY turn.\n"
                "3. Check pillars and center pattern (click to fix) then play."
            ),
            "calib": ("the CENTER of the map (your starting tile)", "the center of another tile, far left or right"),
        },
    },
    "ambre": {
        "fr": {
            "title": "Ocre d'ambre (Memory)",
            "sub": "Le Serment de l'Ambre",
            "primary": "Commencer / lire les glyphes  (F6)",
            "help": (
                "1. Calibrez une fois (votre case de départ), puis F6.\n"
                "2. Après Prescience : F6 lit les glyphes verts (F10 corrige) puis F7.\n"
                "3. Après Intuition / Perception : cliquez le type de la case « 1 », « 2 »…"
            ),
            "calib": ("votre case de DÉPART (centre de l'îlot central)", "le centre d'une autre case, loin sur la droite ou la gauche"),
        },
        "en": {
            "title": "Amber Ochre (Memory)",
            "sub": "The Amber Oath · Memory",
            "primary": "Start / read glyphs  (F6)",
            "help": (
                "1. Calibrate once (your starting tile), then press F6.\n"
                "2. After Prescience: F6 reads green glyphs (F10 fixes) then F7.\n"
                "3. After Intuition / Perception: click the type of tile \"1\", \"2\"…"
            ),
            "calib": ("your STARTING tile (center of middle island)", "the center of another tile, far left or right"),
        },
    },
    "jardin": {
        "fr": {
            "title": "Wukin et Wukang (jardin)",
            "sub": "Dofus Tacheté · Souffles",
            "primary": "Lire les souffles et calculer  (F6)",
            "help": (
                "1. Calibrez une fois depuis votre case de départ.\n"
                "2. Quand les 20 souffles apparaissent : F6 (F10 corrige une couleur).\n"
                "3. Suivez la bande (pastille N/B = couleur que prendra ce souffle)."
            ),
            "calib": ("votre case de DÉPART (sur la carte)", "le centre d'une autre case, loin sur la droite ou la gauche"),
        },
        "en": {
            "title": "Wukin & Wukang (garden)",
            "sub": "Spotted Dofus · Breaths",
            "primary": "Read breaths & solve  (F6)",
            "help": (
                "1. Calibrate once from your starting tile.\n"
                "2. When the 20 breaths appear: F6 (F10 fixes a color).\n"
                "3. Follow the strip (N/B badge = color that breath will take)."
            ),
            "calib": ("your STARTING tile (on the map)", "the center of another tile, far left or right"),
        },
    },
    "cra": {
        "fr": {
            "title": "Malédiction de Crâ",
            "sub": "Le Destin de Kalisthe",
            "primary": "Calculer  (F6)",
            "help": (
                "1. Calibrez une fois (élémentaires extrêmes gauche → droite) puis F6.\n"
                "2. Quand demandé : choisissez les 4 chiffres romains de la Malédiction (ou F10 dessus).\n"
                "3. Erreur de placement : F10 sur votre case ou un élémentaire."
            ),
            "calib": ("l'élémentaire le plus à GAUCHE", "l'élémentaire le plus à DROITE"),
        },
        "en": {
            "title": "Cra's Curse",
            "sub": "Kalisthe's Destiny",
            "primary": "Calculate  (F6)",
            "help": (
                "1. Calibrate once (leftmost elemental → rightmost elemental) then F6.\n"
                "2. When prompted: pick the 4 Roman numerals above the Curse (or F10 on it).\n"
                "3. Position mismatch: F10 on your tile or an elemental."
            ),
            "calib": ("the LEFTMOST elemental", "the RIGHTMOST elemental"),
        },
    },
    "vulbis": {
        "fr": {
            "title": "Invocation d'Osamodas (Vulbis)",
            "sub": "Dofus Vulbis · Mastermind",
            "primary": "Commencer  (F6)",
            "help": (
                "1. Pas de calibration : appuyez sur F6 pour démarrer.\n"
                "2. Lancez les 4 sorts de la bande dans l'ordre (8 PA), sans autre sort.\n"
                "3. Cliquez ici le nombre de ronds blancs et noirs affichés sur le boss."
            ),
            "calib": (),
        },
        "en": {
            "title": "Osamodas Invocation (Vulbis)",
            "sub": "Vulbis Dofus · Mastermind",
            "primary": "Start  (F6)",
            "help": (
                "1. No calibration needed: press F6 to start.\n"
                "2. Cast the 4 spells shown on the strip in order (8 AP), no other spell.\n"
                "3. Click the number of white and black circles shown on the boss."
            ),
            "calib": (),
        },
    },
}


def fight_meta(key, field, default=""):
    d = FIGHT_META.get(key, {}).get(_LANG) or FIGHT_META.get(key, {}).get("fr") or {}
    v = d.get(field, default)
    return apply_hotkeys(v) if isinstance(v, str) else v


TUTORIALS = {
    "bolgrot": {
        "fr": (
            "Le moteur C analyse les feux existants et les 6 nouveaux glyphes violets pour trouver une séquence de bonds qui te maintient en vie sans finir sur une case mortelle.",
            [
                "Règle tes PV dans le panneau (ils dépendent de ton personnage).",
                "Calibre la grille une seule fois : clique la case orange sous Bolgrot, puis ta propre case, et valide avec Entrée.",
                "Au début de CHAQUE tour (dès le tour 1), appuie sur F6 : l'outil lit les feux et les 6 glyphes.",
                "Vérifie dans le petit plateau que les 6 glyphes sont bons (clic gauche ou F10 pour corriger : vide → feu → glyphe), puis suis les cases cyan « 1 », « 2 »… et passe ton tour.",
            ],
            [
                "Écarte la frise des tours et les fenêtres de chat du plateau : une icône colorée peut être prise pour un glyphe.",
                "S'il ne détecte pas exactement 6 glyphes, le calcul ne part pas tant que tu n'as pas corrigé ou cliqué sur « Recalculer ».",
                "Les cases marquées « ? » signalent un doute visuel : vérifie-les d'un coup d'œil avant de cliquer.",
            ],
        ),
        "en": (
            "The native C engine analyzes all active flames and the 6 new purple glyphs to compute a safe leap sequence that keeps you alive without landing on lethal tiles.",
            [
                "Set your HP in the panel (it depends on your character).",
                "Calibrate the grid once: click the orange tile under Bolgrot, then your own cell, and press Enter.",
                "At the start of EVERY turn (from turn 1), press F6 to read flames and the 6 glyphs.",
                "Check the mini-board to confirm all 6 glyphs (left-click or F10 to cycle: empty → flame → glyph), follow the cyan \"1\", \"2\"… targets, then end your turn.",
            ],
            [
                "Move the timeline and chat windows away from the board so UI icons aren't mistaken for glyphs.",
                "If it doesn't detect exactly 6 glyphs, it waits for you to fix them or press \"Recalculate\".",
                "Tiles marked with \"?\" are uncertain readings: double-check them before moving.",
            ],
        ),
    },
    "furye": {
        "fr": (
            "Le solveur lit les positions des monstres par analyse visuelle (couleurs/formes), simule 3 000 suites possibles pour déduire les PV et esprits perdus, puis choisit les meilleurs sorts du tour.",
            [
                "Calibre la grille une fois : clique le globe le plus à gauche, puis la case rouge la plus à droite.",
                "Au début de chacun de tes tours (une fois que tous les monstres ont joué), appuie sur F6.",
                "Contrôle les monstres lus (V = Ventrue, D = Dévorante, P = Piquante, O = Osseuse, F = Furye) et suis la bande du tour.",
            ],
            [
                "Si un monstre est faux ou manquant, place ta souris dessus et appuie sur F10 (le mode « Auto » ajoute ou retire un monstre ; sinon choisis le type exact dans la liste).",
                "Clic droit sur une case du petit plateau pour corriger ses PV.",
                "Écarte la souris et les infobulles du plateau avant d'appuyer sur F6. Furye elle-même (tours 31 à 36) n'est pas lue automatiquement.",
            ],
        ),
        "en": (
            "The solver reads monster positions via color/shape matching, simulates 3,000 continuations to infer HP and lost spirits, and picks the optimal spells for the turn.",
            [
                "Calibrate once: click the leftmost orb, then the rightmost red tile.",
                "At the start of each of your turns (after all monsters finish acting), press F6.",
                "Check the detected monsters (V = Ventrue, D = Dévorante, P = Piquante, O = Osseuse, F = Furye) and follow the turn strip.",
            ],
            [
                "If a monster is wrong or missing, hover it and press F10 (\"Auto\" toggles a monster; otherwise pick the exact type from the dropdown).",
                "Right-click a tile on the mini-board to adjust its HP.",
                "Keep your mouse and tooltips off the board when pressing F6. Furye herself (turns 31–36) is not read automatically.",
            ],
        ),
    },
    "minogolem": {
        "fr": (
            "Ce combat ne nécessite aucune lecture d'écran : tu saisis simplement les états annoncés dans le chat/effets, et le solveur calcule le chemin optimal dans le labyrinthe en tenant compte des murs à venir et du Déplacement rapide.",
            [
                "Au placement, reste sur la case la plus basse du labyrinthe (ou clique « Départ : haut-gauche » si tu es sur la case juste à côté).",
                "Passe le 1er tour sans bouger (sauf si les états apparaissent déjà au tour 1).",
                "Pour chaque bloc de 4 états, clique les 2 premiers dans le panneau : le solveur déduit automatiquement les 2 suivants.",
                "Appuie sur F6 pour afficher la route (calibre si tu veux voir les cases directement sur le jeu).",
            ],
            [
                "Quand deux lignes d'états ont la même durée restante, celle SANS sablier est l'état déjà joué.",
                "Le bouton « ⌫ » efface le dernier état saisi en cas d'erreur.",
            ],
        ),
        "en": (
            "No screen reading is needed here: simply click the announced states in the panel and the solver computes the optimal maze path, accounting for upcoming walls and Fast Move.",
            [
                "During prep, stay on the lowest tile of the maze (or toggle \"Start: top-left\" if you placed on the adjacent cell).",
                "Pass turn 1 without moving (unless states already show up on turn 1).",
                "For each block of 4 states, enter the first 2 in the panel: the remaining 2 are deduced automatically.",
                "Press F6 to compute the route (calibrate if you want the path overlaid directly on the game).",
            ],
            [
                "When two state lines show the same remaining duration, the one WITHOUT an hourglass is the state already played.",
                "Use the \"⌫\" button to undo the last state entered.",
            ],
        ),
    },
    "rainikrone": {
        "fr": (
            "Le solveur détecte automatiquement le plateau 11×11 et la couleur de chaque glyphe, puis son moteur C trouve une suite complète de « Pirouette majestueuse » (1 PA par bond) pour tout valider.",
            [
                "Règle tes PA par tour dans le panneau (généralement 20 PA sur Dofus 3).",
                "Au tour 1, sans bouger et souris hors du plateau (mode créature conseillé), appuie sur F6.",
                "L'outil repère le plateau tout seul et calcule l'enchaînement complet jusqu'à la victoire.",
                "Suis les cases cyan « 1 », « 2 »… ; le suivi avance tout seul quand tu cliques la case visée.",
            ],
            [
                "N'appuie pas sur F6 pendant une animation de sort.",
                "Si une case porte un « ? », vérifie sa couleur et clique-la dans le petit plateau (ou F10) : le plan se recalcule aussitôt.",
            ],
        ),
        "en": (
            "The solver auto-detects the 11×11 glyph grid and every tile color, then its C engine finds a complete \"Majestic Pirouette\" (1 AP leap) sequence to clear the fight.",
            [
                "Set your AP per turn in the panel (usually 20 AP in Dofus 3).",
                "On turn 1, before moving and with your mouse off the board (creature mode recommended), press F6.",
                "The app detects the board automatically and calculates the full winning sequence.",
                "Follow the cyan \"1\", \"2\"… tiles; tracking auto-advances when you click the target tile.",
            ],
            [
                "Avoid pressing F6 during a spell animation.",
                "If a tile shows \"?\", verify its color and click it on the mini-board (or press F10) to recalculate immediately.",
            ],
        ),
    },
    "grougalorasalar": {
        "fr": (
            "À chaque tour, l'outil lit les piliers actifs, le motif central et ta position (en utilisant la symétrie pour déduire les cases cachées), puis calcule le meilleur tour avec tes charges de sorts.",
            [
                "Calibre la grille une fois depuis le centre de la carte, et vérifie tes lancers restants / PA.",
                "Sans aucun sort sélectionné (pour éviter que la portée bleue ne cache le motif), appuie sur F6 au début de CHAQUE tour.",
                "Vérifie les piliers et le motif dans le petit plateau (corrige au clic si besoin), puis joue les étapes affichées.",
            ],
            [
                "Un pilier dans un rayon de lumière ou derrière un muret peut parfois être manqué : un clic sur le petit plateau suffit à l'ajouter.",
                "Les cases du motif déduites par symétrie apparaissent avec « ? ».",
            ],
        ),
        "en": (
            "Each turn, the tool reads the pillars, center pattern, and your position (using symmetry to infer hidden tiles), then computes the best turn using your remaining spell charges.",
            [
                "Calibrate once from the center of the map, and check your remaining casts and AP.",
                "With NO spell selected (so spell range tiles don't hide the pattern), press F6 at the start of EVERY turn.",
                "Verify the pillars and pattern on the mini-board (click to fix if needed), then play the suggested steps.",
            ],
            [
                "A pillar hidden in a light beam or behind a low wall can occasionally be missed: click the mini-board to toggle it.",
                "Pattern tiles deduced via symmetry are marked with \"?\".",
            ],
        ),
    },
    "ambre": {
        "fr": (
            "Le solveur garde en mémoire les 32 Malters du Memory, planifie les sorts de repérage (Prescience, Intuition, Perception) et les paires à associer tout en te protégeant du Malter rouge.",
            [
                "Calibre une fois depuis ta case de départ (centre de l'îlot central), puis appuie sur F6.",
                "Après Prescience : appuie sur F6 pour lire les glyphes verts (F10 corrige une case), puis « Valider » (ou F7).",
                "Après Intuition ou Perception : clique dans le panneau le type de la case « 1 », puis « 2 »… (Malbois, Malépik, Maltrio, Malzerb ou Vide).",
                "Tous les 2 tours, quand le Malter rouge bouge, pointe sa nouvelle case avec F10.",
            ],
            [
                "La carte affiche des pastilles mémoire : un point = Malter repéré, B / É / T / Z = son type exact.",
                "Option « Repérer en survolant » : avec Perception sélectionnée sans la lancer, le survol d'un Malter caché annonce +1 PV en prévisualisation.",
                "Le bouton « ⌫ » annule la dernière réponse saisie.",
            ],
        ),
        "en": (
            "The solver memorizes all 32 Malters in the Memory board, schedules scouting spells (Prescience, Intuition, Perception) and pairs to match while keeping you safe from the Red Malter.",
            [
                "Calibrate once from your starting tile (center of the middle island), then press F6.",
                "After Prescience: press F6 to read green glyphs (F10 fixes a tile), then click \"Validate\" (or F7).",
                "After Intuition or Perception: click the type of tile \"1\", then \"2\"… in the panel (Malbois, Malépik, Maltrio, Malzerb, or Empty).",
                "Every 2 turns, when the Red Malter moves, mark its new tile with F10.",
            ],
            [
                "The overlay keeps memory badges on the floor: dot = detected Malter, B / É / T / Z = known type.",
                "\"Hover detection\" option: hovering with Perception selected (without casting) previews +1 HP on hidden Malters.",
                "Use \"⌫\" to undo your last answer.",
            ],
        ),
    },
    "jardin": {
        "fr": (
            "Le solveur lit la couleur (noir ou blanc) des 20 souffles sur la carte et calcule la suite de coups la plus rapide pour les passer tous de la même couleur.",
            [
                "Calibre une fois depuis ta case de départ.",
                "Dès que les 20 souffles apparaissent, appuie sur F6.",
                "Vérifie les couleurs lues (F10 ou clic sur le petit plateau : noir / blanc / rien) puis suis la bande du tour.",
                "À chaque tour suivant, appuie sur F6 pour tout relire et recalculer si besoin.",
            ],
            [
                "Les pastilles N / B sur la carte indiquent la couleur que prendra chaque souffle après l'action.",
                "Si 1 ou 2 souffles sont cachés par l'interface du jeu, corrige-les simplement dans le petit plateau.",
                "Tu peux choisir la couleur cible (Auto, Tout noir, Tout blanc) dans la liste du panneau.",
            ],
        ),
        "en": (
            "The solver reads the color (black or white) of all 20 breaths on the map and computes the shortest sequence of moves to turn them all into the same color.",
            [
                "Calibrate once from your starting tile.",
                "Once the 20 breaths appear, press F6.",
                "Verify the detected colors (F10 or click on the mini-board: black / white / empty) then follow the turn strip.",
                "On each subsequent turn, press F6 to re-read and recalculate.",
            ],
            [
                "N / B badges on the board show the color each breath will become after the cast.",
                "If 1 or 2 breaths are obscured by game UI, fix them directly on the mini-board.",
                "You can pick the target color (Auto, All black, All white) in the panel dropdown.",
            ],
        ),
    },
    "cra": {
        "fr": (
            "Le placement initial des élémentaires est déjà connu : le solveur suit leurs échanges et les déplacements cycliques de la Malédiction de Crâ pour te dire où te placer et quel élémentaire cibler.",
            [
                "Calibre une fois en cliquant l'élémentaire le plus à gauche, puis l'élémentaire le plus à droite.",
                "Appuie sur F6 pour démarrer le plan.",
                "Quand le panneau demande la position de la Malédiction, sélectionne les 4 chiffres romains affichés au-dessus d'elle (ils donnent ses 8 prochaines cases), ou fais F10 sur sa case.",
            ],
            [
                "Sur le plateau : cyan = case à cibler, rose = élémentaire avec lequel elle échange.",
                "En cas de décalage, F10 sur ta bande de cases corrige ta position, et F10 sur un élémentaire corrige son élément.",
                "Le bouton « ⌫ » permet de revenir avant la dernière saisie.",
            ],
        ),
        "en": (
            "The starting elemental layout is already known: the solver tracks every swap and Cra's Curse movement cycle to tell you where to stand and which elemental to target.",
            [
                "Calibrate once by clicking the leftmost elemental, then the rightmost elemental.",
                "Press F6 to start the plan.",
                "When asked where the Curse is, select the 4 Roman numerals shown above it (revealing its next 8 positions), or press F10 on its tile.",
            ],
            [
                "On the board: cyan = target cell, pink = elemental it swaps with.",
                "If anything desyncs, press F10 on your row to fix your position, or F10 on an elemental to fix its element.",
                "Use \"⌫\" to undo the last entry or fix.",
            ],
        ),
    },
    "vulbis": {
        "fr": (
            "C'est un solveur de Mastermind optimal (3,6 essais en moyenne, 5 maximum) pour trouver le code secret de 4 sorts de l'Invocation d'Osamodas. Aucune calibration n'est nécessaire.",
            [
                "Appuie sur F6 pour afficher la première combinaison de 4 sorts.",
                "Lance les 4 sorts dans l'ordre exact indiqué sur la bande, dans le même tour (8 PA).",
                "Regarde le nombre de ronds blancs (bien placés) et de ronds noirs (mal placés) sur le boss, puis clique ces chiffres dans le panneau.",
                "Le solveur propose aussitôt la combinaison suivante jusqu'à trouver le code.",
            ],
            [
                "Ne lance AUCUN autre sort sur le boss avant d'avoir trouvé le code, sinon il compte comme un coup.",
                "Si tu t'es trompé de sort en jeu, clique le sort concerné dans la ligne « Essai » pour corriger ce que tu as vraiment lancé.",
                "Le bouton « ⌫ » efface le dernier essai saisi.",
            ],
        ),
        "en": (
            "An optimal Mastermind solver (3.6 tries on average, 5 max) to crack the 4-spell secret code of Osamodas Invocation. No calibration needed.",
            [
                "Press F6 to display the first 4-spell combination.",
                "Cast the 4 spells in the exact order shown on the strip, within the same turn (8 AP).",
                "Check the white circles (right spot) and black circles (wrong spot) on the boss, then click those numbers in the panel.",
                "The solver immediately gives you the next optimal combination until the code is cracked.",
            ],
            [
                "Do NOT cast any other spell on the boss before finding the code, as it counts as an attempt.",
                "If you cast the wrong spell by mistake, click that slot in the \"Try\" row to match what you actually cast.",
                "Use \"⌫\" to erase the last entered try.",
            ],
        ),
    },
}


def tutorial(key):
    d = TUTORIALS.get(key, {})
    ov, steps, tips = d.get(_LANG) or d.get("fr") or ("", [], [])
    return apply_hotkeys(ov), [apply_hotkeys(s) for s in steps], [apply_hotkeys(s) for s in tips]


# Traductions des contrôles spécifiques des 9 combats
CTRL = {
    "fr": {
        "ambre_empty": "Vide",
        "ambre_validate": "Valider",
        "ambre_validate_tip": "Valider les cases pointées (glyphes ou îlot survolé)",
        "ambre_idk": "Je ne sais pas",
        "ambre_idk_tip": "Passer cette question",
        "ambre_undo_tip": "Revenir avant la dernière réponse",
        "ambre_turn": "Tour",
        "ambre_hp": "PV",
        "ambre_modes": ("F10 : glyphe vert", "F10 : Malter démoniaque (rouge)", "F10 : type d'une case"),
        "ambre_mode_tip": "Ce que font un clic dans le petit plateau et F10. Sur l'îlot central : votre position.",
        "ambre_hover": "Repérer en survolant avec Perception (gratuit, plus long)",
        "ambre_hover_tip": "Sans lancer le sort : l'infobulle de votre personnage annonce +1 PV sur un Malter.",
        "bolgrot_turn": "Tour",
        "bolgrot_hp": "PV",
        "bolgrot_ap": "PA",
        "cra_hp": "PV",
        "cra_ap": "PA",
        "cra_mp": "PM",
        "cra_reach": "Portée",
        "cra_undo_tip": "Revenir avant la dernière réponse ou correction",
        "cra_not_read": "pas lues",
        "cra_icons_lbl": "Chiffres au-dessus d'elle",
        "cra_icons_tip": "Les 4 chiffres romains au-dessus de la Malédiction, de gauche à droite : ils donnent ses 8 prochaines cases",
        "furye_f10": "F10 pose",
        "furye_brush": ("Auto", "Ventrue", "Dévorante", "Piquante", "Osseuse", "Rien (vide)"),
        "furye_brush_tip": "Auto : monstre en trop ou qui manque. Sinon, ce qu'il y a vraiment sur la case.",
        "furye_undo_tip": "Annuler la dernière correction ou revenir au tour précédent",
        "furye_ap": "PA",
        "furye_hp": "PV",
        "furye_hp_tip": "PV de la dernière case désignée par F10",
        "groug_ap": "PA",
        "groug_cast_tip": "Lancers restants de {name}",
        "groug_modes": ("Clic : pilier", "Clic : motif central", "Clic : ma position"),
        "jardin_hp": "PV",
        "jardin_ap": "PA",
        "jardin_mp": "PM",
        "jardin_cd": "Réciprocité dans",
        "jardin_modes": ("Clic / F10 : souffle (noir / blanc / rien)", "Clic / F10 : ma position", "Clic / F10 : Reflet / obstacle"),
        "jardin_mode_tip": "Ce que font un clic dans le petit plateau et F10",
        "jardin_targets": (("Couleur : auto", None), ("Tout noir", 1), ("Tout blanc", 0)),
        "mino_undo_tip": "Effacer le dernier état saisi",
        "mino_start_tip": "Basculer la case de départ (case la plus basse ou 1 case en haut-gauche)",
        "mino_start_low": "Départ : case basse",
        "mino_start_alt": "Départ : haut-gauche",
        "rk_pa_turn": "PA par tour",
        "vulbis_try": "Essai",
        "vulbis_spell_tip": "Si vous avez lancé un autre sort, cliquez pour le changer",
        "vulbis_white": "○ Blancs (bien placés)",
        "vulbis_black": "● Noirs (mal placés)",
        "vulbis_undo_tip": "Effacer le dernier essai saisi",
    },
    "en": {
        "ambre_empty": "Empty",
        "ambre_validate": "Validate",
        "ambre_validate_tip": "Confirm marked tiles (glyphs or hovered island)",
        "ambre_idk": "I don't know",
        "ambre_idk_tip": "Skip this question",
        "ambre_undo_tip": "Undo last answer",
        "ambre_turn": "Turn",
        "ambre_hp": "HP",
        "ambre_modes": ("F10: green glyph", "F10: Red Malter", "F10: tile type"),
        "ambre_mode_tip": "Action of mini-board click and F10. On the center island: your position.",
        "ambre_hover": "Detect by hovering with Perception (free, slower)",
        "ambre_hover_tip": "Without casting: hovering a hidden Malter previews +1 HP on your character.",
        "bolgrot_turn": "Turn",
        "bolgrot_hp": "HP",
        "bolgrot_ap": "AP",
        "cra_hp": "HP",
        "cra_ap": "AP",
        "cra_mp": "MP",
        "cra_reach": "Range",
        "cra_undo_tip": "Undo last answer or fix",
        "cra_not_read": "not read",
        "cra_icons_lbl": "Numerals above Curse",
        "cra_icons_tip": "The 4 Roman numerals above the Curse, left to right: they give its next 8 tiles",
        "furye_f10": "F10 sets",
        "furye_brush": ("Auto", "Ventrue", "Dévorante", "Piquante", "Osseuse", "Nothing (empty)"),
        "furye_brush_tip": "Auto: toggle extra/missing monster. Otherwise set what is actually on the tile.",
        "furye_undo_tip": "Undo last fix or go back to previous turn",
        "furye_ap": "AP",
        "furye_hp": "HP",
        "furye_hp_tip": "HP of the last tile targeted with F10",
        "groug_ap": "AP",
        "groug_cast_tip": "Remaining casts of {name}",
        "groug_modes": ("Click: pillar", "Click: center pattern", "Click: my position"),
        "jardin_hp": "HP",
        "jardin_ap": "AP",
        "jardin_mp": "MP",
        "jardin_cd": "Reciprocity in",
        "jardin_modes": ("Click / F10: breath (black / white / empty)", "Click / F10: my position", "Click / F10: Reflection / obstacle"),
        "jardin_mode_tip": "Action of mini-board click and F10",
        "jardin_targets": (("Color: auto", None), ("All black", 1), ("All white", 0)),
        "mino_undo_tip": "Erase last entered state",
        "mino_start_tip": "Toggle starting cell (lowest tile or 1 tile up-left)",
        "mino_start_low": "Start: bottom tile",
        "mino_start_alt": "Start: top-left",
        "rk_pa_turn": "AP per turn",
        "vulbis_try": "Try",
        "vulbis_spell_tip": "If you cast a different spell, click to change it",
        "vulbis_white": "○ Whites (right spot)",
        "vulbis_black": "● Blacks (wrong spot)",
        "vulbis_undo_tip": "Erase last entered try",
    },
}


def c(key, **kw):
    v = CTRL.get(_LANG, CTRL["fr"]).get(key)
    if v is None:
        v = CTRL["fr"].get(key, key)
    if isinstance(v, str):
        return apply_hotkeys(v.format(**kw) if kw else v)
    if isinstance(v, tuple):
        return tuple(apply_hotkeys(x) if isinstance(x, str) else x for x in v)
    return v


# Traduction légère des textes dynamiques (étapes, actions, stats, messages) quand la langue est EN
_PHRASES_EN = (
    ("Passez votre tour d'abord. Ensuite : ", "End your turn first. Then: "),
    ("Passez votre tour", "End your turn"),
    ("Passer le tour", "End turn"),
    ("Passer", "Pass"),
    ("Gagné !", "Victory!"),
    ("Gagné", "Won"),
    ("Vérifiez les", "Check the"),
    ("Corrigez", "Fix"),
    ("Recalculer", "Recalculate"),
    ("Lire le plateau", "Read board"),
    ("Lire les monstres", "Read monsters"),
    ("Lire les souffles", "Read breaths"),
    ("Lire le tour", "Read turn"),
    ("Fin du tour", "End of turn"),
    ("au tour ", "on turn "),
    ("Tour ", "Turn "),
    ("tour ", "turn "),
    ("Bond ", "Leap "),
    ("bonds", "leaps"),
    ("Marchez", "Walk"),
    ("Marcher", "Walk"),
    ("Avancez", "Move"),
    ("Restez", "Stay"),
    ("Rester", "Stay"),
    ("Déplacement rapide", "Fast Move"),
    ("Pirouette majestueuse", "Majestic Pirouette"),
    ("Sur vous", "On self"),
    ("Vide", "Empty"),
    ("Feu", "Fire"),
    ("Eau", "Water"),
    ("Terre", "Earth"),
    ("Air", "Air"),
    ("Noir", "Black"),
    ("Blanc", "White"),
    ("noir", "black"),
    ("blanc", "white"),
    ("souffles", "breaths"),
    ("souffle", "breath"),
    ("glyphes", "glyphs"),
    ("glyphe", "glyph"),
    ("piliers", "pillars"),
    ("pilier", "pillar"),
    ("feux", "flames"),
    ("case ", "tile "),
    ("cases", "tiles"),
    ("lancers", "casts"),
    ("essais", "tries"),
    ("essai", "try"),
    ("code trouvé", "code found"),
    ("Code trouvé", "Code found"),
    ("Aucune solution", "No solution"),
    ("Calibrez d'abord", "Calibrate first"),
    ("Calibration", "Calibration"),
    ("Écart détecté", "Mismatch detected"),
)
_WORD_EN = (
    (re.compile(r"\bPV\b"), "HP"),
    (re.compile(r"\bPA\b"), "AP"),
    (re.compile(r"\bPM\b"), "MP"),
)


def tr_text(s):
    if _LANG != "en" or not s or not isinstance(s, str):
        return s
    out = s
    for fr, en in _PHRASES_EN:
        if fr in out:
            out = out.replace(fr, en)
    for rx, en in _WORD_EN:
        out = rx.sub(en, out)
    return out
