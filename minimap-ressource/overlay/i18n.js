"use strict";
/*
 * Textes de l'interface, en français et en anglais. Partagé par le processus principal
 * (require) et les fenêtres (balise <script>, variable globale I18N).
 * Les {x} sont remplacés par les valeurs passées à t().
 */
(function (root) {
  const STRINGS = {
    fr: {
      "app.title": "Minimap Ressource",
      "win.min": "Réduire", "win.close": "Fermer (l'application reste près de l'horloge)",
      "switch.title": "Afficher ou masquer les icônes sur le jeu",
      "switch.on": "affichée", "switch.off": "masquée",
      "tab.res": "Ressources", "tab.harvest": "Récoltes", "tab.keys": "Raccourcis", "tab.display": "Affichage",

      "res.lead": "Cochez ce que vous voulez voir sur la minimap.",
      "res.search": "Chercher une ressource (ex. frêne, fer)…",
      "res.lvlMax": "Jusqu'au niveau",
      "res.all": "Tout cocher", "res.none": "Tout décocher",
      "res.only": "seul", "res.onlyTitle": "N'afficher que ce métier",
      "res.lvl": "niv. {n}", "res.maps": "{n} maps",

      "harvest.howTitle": "Comment marquer une map récoltée",
      "harvest.step1": "Passez la souris sur la map, dans la minimap.",
      "harvest.step2": "Appuyez sur {key}.",
      "harvest.step3": "La map disparaît le temps que les ressources repoussent.",
      "harvest.howHint": "Rappuyez sur la même touche pour annuler. Les raccourcis se changent dans l'onglet Raccourcis.",
      "harvest.hide": "Cacher les maps récoltées", "harvest.hideNote": "(sinon : transparentes)",
      "harvest.auto": "Détection automatique des récoltes",
      "harvest.autoNote": "(clic sur une ressource, ou map quittée sans récolte)",
      "harvest.delays": "Temps de repousse",
      "harvest.delaysHint": "Le jeu ne donne pas ce temps : c'est une estimation, ajustez-la selon ce que vous voyez en jeu.",
      "harvest.reset": "Oublier toutes les récoltes",
      "harvest.pending": "En repousse", "harvest.pendingN": "En repousse : {n} map(s)",
      "harvest.none": "Aucune map marquée pour l'instant.",
      "harvest.in": "dans {t}", "harvest.partial": "en partie revenue", "harvest.more": "+ {n} autres",
      "keys.disabled": "(raccourci désactivé)",

      "keys.lead": "Cliquez sur un raccourci puis appuyez sur la combinaison voulue.",
      "keys.hint": "Utilisez Ctrl, Alt ou Maj avec une lettre, ou une touche F1 à F12. Échap annule, Retour arrière désactive.",
      "keys.reset": "Remettre les raccourcis par défaut",
      "keys.none": "aucun", "keys.press": "appuyez…", "keys.off": "Désactiver ce raccourci",
      "keys.taken": "Cette combinaison est déjà prise par le système ou un autre programme : choisissez-en une autre.",
      "keys.bad": "Cette touche n'est pas utilisable.",
      "keys.needMod": "Ajoutez Ctrl, Alt ou Maj (sinon la touche ne marcherait plus dans le jeu).",
      "keys.dup": "Déjà utilisé pour « {name} ».",
      "mod.ctrl": "Ctrl", "mod.alt": "Alt", "mod.shift": "Maj",

      "act.mark": "Marquer la map sous la souris",
      "act.mark.help": "Survolez une map de la minimap puis appuyez : elle passe en « récoltée ». Rappuyez pour annuler.",
      "act.toggle": "Afficher / masquer l'overlay", "act.toggle.help": "Cache les icônes sans quitter l'application.",
      "act.harvestMode": "Mode clic (marquer à la souris)",
      "act.harvestMode.help": "L'overlay capte les clics : chaque clic sur une map la marque. Rappuyez pour rendre la souris au jeu.",
      "act.showHarvested": "Montrer / cacher les maps récoltées",
      "act.showHarvested.help": "Bascule entre cacher les maps récoltées et les afficher en transparence.",
      "act.settings": "Ouvrir les réglages",

      "disp.tooltip": "Détail au survol d'une map", "disp.tooltipNote": "(ressources, quantités, repousse)",
      "disp.bigMap": "Afficher aussi sur la grande carte du monde",
      "disp.openOnStart": "Ouvrir cette fenêtre au démarrage",
      "disp.autoStart": "Lancer avec l'ordinateur",
      "disp.opacity": "Opacité", "disp.size": "Taille des icônes",
      "disp.lang": "Langue", "lang.auto": "Automatique", "lang.fr": "Français", "lang.en": "English",
      "disp.closeHint": "Fermer cette fenêtre ne quitte pas l'application : elle reste dans la zone de notification. Clic sur son icône pour revenir ici, clic droit pour quitter.",

      "state.ok": "✓ Minimap repérée : {world}", "state.okTitle": "{n} points de repère · {ms} ms",
      "state.world": "monde {n}",
      "state.no-window": "Dofus introuvable (le jeu doit être ouvert, pas réduit).",
      "err.dataPackaged": "Données de l'application manquantes :\n{dir}\n\nRéinstallez Minimap Ressource.",
      "err.dataDev": "Données introuvables dans :\n{dir}\n\nConstruisez-les avec : python tools/engine.py setup",
      "state.no-minimap": "Dofus trouvé, minimap non reconnue (ouvrez-la, ou agrandissez-la).",
      "state.starting": "Démarrage du détecteur…", "state.ready": "Détecteur prêt, recherche de Dofus…",
      "state.detector-crashed": "Le détecteur s'est arrêté, relance…",
      "state.detector-failed": "Le détecteur ne démarre pas.",
      "state.no-permission": "Autorisez l'enregistrement de l'écran (Réglages système > Confidentialité).",

      "tip.lvl": "niv. {n}", "tip.wait": "repousse {t}", "tip.more": "+ {n} autres", "tip.markHint": "{key} : marquer récoltée",
      "flash.marked": "✓ récoltée", "flash.unmarked": "↺ démarquée",
      "harvestBar": "Mode clic : cliquez une map pour la marquer", "harvestBar.back": " — {key} pour rendre la souris au jeu",
      "min": "{n} min", "lessMin": "< 1 min",

      "tray.show": "Afficher l'overlay", "tray.hide": "Masquer l'overlay",
      "tray.clickOn": "Mode clic : marquer les maps à la souris", "tray.clickOff": "Quitter le mode clic",
      "tray.showHarvested": "Montrer les maps récoltées", "tray.hideHarvested": "Cacher les maps récoltées",
      "tray.forget": "Oublier toutes les récoltes", "tray.settings": "Réglages et raccourcis…", "tray.quit": "Quitter",
      "tray.hidden": " (masqué)",

      "job.Bûcheron": "Bûcheron", "job.Mineur": "Mineur", "job.Paysan": "Paysan", "job.Alchimiste": "Alchimiste",
      "job.Pêcheur": "Pêcheur", "job.Base": "Divers", "job.Autre": "Autre",

    },
    en: {
      "app.title": "Minimap Ressource",
      "win.min": "Minimize", "win.close": "Close (the app stays near the clock)",
      "switch.title": "Show or hide the icons over the game",
      "switch.on": "shown", "switch.off": "hidden",
      "tab.res": "Resources", "tab.harvest": "Harvests", "tab.keys": "Shortcuts", "tab.display": "Display",

      "res.lead": "Tick what you want to see on the minimap.",
      "res.search": "Search a resource (e.g. ash, iron)…",
      "res.lvlMax": "Up to level",
      "res.all": "Tick all", "res.none": "Untick all",
      "res.only": "only", "res.onlyTitle": "Show this profession only",
      "res.lvl": "lvl {n}", "res.maps": "{n} maps",

      "harvest.howTitle": "How to mark a harvested map",
      "harvest.step1": "Hover the map on the minimap.",
      "harvest.step2": "Press {key}.",
      "harvest.step3": "The map disappears while the resources grow back.",
      "harvest.howHint": "Press the same key again to undo. Shortcuts can be changed in the Shortcuts tab.",
      "harvest.hide": "Hide harvested maps", "harvest.hideNote": "(otherwise: faded)",
      "harvest.auto": "Automatic harvest detection",
      "harvest.autoNote": "(clicking a resource, or map left without harvesting)",
      "harvest.delays": "Respawn time",
      "harvest.delaysHint": "The game does not tell this time: it is an estimate, adjust it to what you see in game.",
      "harvest.reset": "Forget all harvests",
      "harvest.pending": "Growing back", "harvest.pendingN": "Growing back: {n} map(s)",
      "harvest.none": "No map marked yet.",
      "harvest.in": "in {t}", "harvest.partial": "partly back", "harvest.more": "+ {n} more",
      "keys.disabled": "(shortcut disabled)",

      "keys.lead": "Click a shortcut, then press the keys you want.",
      "keys.hint": "Use Ctrl, Alt or Shift with a letter, or a key from F1 to F12. Esc cancels, Backspace disables.",
      "keys.reset": "Reset shortcuts to default",
      "keys.none": "none", "keys.press": "press…", "keys.off": "Disable this shortcut",
      "keys.taken": "This combination is already used by the system or another program: pick another one.",
      "keys.bad": "This key cannot be used.",
      "keys.needMod": "Add Ctrl, Alt or Shift (otherwise the key would stop working in the game).",
      "keys.dup": "Already used for “{name}”.",
      "mod.ctrl": "Ctrl", "mod.alt": "Alt", "mod.shift": "Shift",

      "act.mark": "Mark the map under the mouse",
      "act.mark.help": "Hover a map on the minimap and press: it becomes “harvested”. Press again to undo.",
      "act.toggle": "Show / hide the overlay", "act.toggle.help": "Hides the icons without quitting the app.",
      "act.harvestMode": "Click mode (mark with the mouse)",
      "act.harvestMode.help": "The overlay takes the clicks: each click on a map marks it. Press again to give the mouse back to the game.",
      "act.showHarvested": "Show / hide harvested maps",
      "act.showHarvested.help": "Switches between hiding harvested maps and showing them faded.",
      "act.settings": "Open settings",

      "disp.tooltip": "Details when hovering a map", "disp.tooltipNote": "(resources, amounts, respawn)",
      "disp.bigMap": "Also show on the big world map",
      "disp.openOnStart": "Open this window on start",
      "disp.autoStart": "Start with the computer",
      "disp.opacity": "Opacity", "disp.size": "Icon size",
      "disp.lang": "Language", "lang.auto": "Automatic", "lang.fr": "Français", "lang.en": "English",
      "disp.closeHint": "Closing this window does not quit the app: it stays in the notification area. Click its icon to come back, right-click to quit.",

      "state.ok": "✓ Minimap found: {world}", "state.okTitle": "{n} landmarks · {ms} ms",
      "state.world": "world {n}",
      "state.no-window": "Dofus not found (the game must be open, not minimized).",
      "err.dataPackaged": "Application data is missing:\n{dir}\n\nPlease reinstall Minimap Ressource.",
      "err.dataDev": "No data found in:\n{dir}\n\nBuild it with: python tools/engine.py setup",
      "state.no-minimap": "Dofus found, minimap not recognized (open it, or make it bigger).",
      "state.starting": "Starting the detector…", "state.ready": "Detector ready, looking for Dofus…",
      "state.detector-crashed": "The detector stopped, restarting…",
      "state.detector-failed": "The detector does not start.",
      "state.no-permission": "Allow screen recording (System Settings > Privacy).",

      "tip.lvl": "lvl {n}", "tip.wait": "respawn {t}", "tip.more": "+ {n} more", "tip.markHint": "{key}: mark harvested",
      "flash.marked": "✓ harvested", "flash.unmarked": "↺ unmarked",
      "harvestBar": "Click mode: click a map to mark it", "harvestBar.back": " — {key} to give the mouse back to the game",
      "min": "{n} min", "lessMin": "< 1 min",

      "tray.show": "Show the overlay", "tray.hide": "Hide the overlay",
      "tray.clickOn": "Click mode: mark maps with the mouse", "tray.clickOff": "Leave click mode",
      "tray.showHarvested": "Show harvested maps", "tray.hideHarvested": "Hide harvested maps",
      "tray.forget": "Forget all harvests", "tray.settings": "Settings and shortcuts…", "tray.quit": "Quit",
      "tray.hidden": " (hidden)",

      "job.Bûcheron": "Lumberjack", "job.Mineur": "Miner", "job.Paysan": "Farmer", "job.Alchimiste": "Alchemist",
      "job.Pêcheur": "Fisherman", "job.Base": "Misc.", "job.Autre": "Other",

    },
  };

  function make(lang) {
    const dict = STRINGS[lang] || STRINGS.fr;
    const t = (key, vars) => {
      let s = dict[key] ?? STRINGS.fr[key] ?? key;
      if (vars) for (const k in vars) s = s.split("{" + k + "}").join(vars[k]);
      return s;
    };
    // remplit les éléments marqués data-i18n (texte), data-i18n-ph (placeholder), data-i18n-title
    const apply = (doc) => {
      doc.documentElement.lang = lang;
      doc.querySelectorAll("[data-i18n]").forEach(el => { el.textContent = t(el.dataset.i18n); });
      doc.querySelectorAll("[data-i18n-ph]").forEach(el => { el.placeholder = t(el.dataset.i18nPh); });
      doc.querySelectorAll("[data-i18n-title]").forEach(el => { el.title = t(el.dataset.i18nTitle); });
    };
    return { lang, t, apply };
  }
  const api = { STRINGS, make, langs: Object.keys(STRINGS) };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.I18N = api;
})(typeof window !== "undefined" ? window : globalThis);
