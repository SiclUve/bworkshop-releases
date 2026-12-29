"use strict";
/*
 * Minimap Ressource — overlay.
 *
 * - Lance le moteur d'analyse (tools/engine.py en développement, exécutable fourni une fois
 *   installé), qui capture la fenêtre Dofus et renvoie une ligne JSON par analyse : monde,
 *   échelle et translation carte -> écran, rectangle de la minimap.
 * - Fenêtre overlay transparente, sans cadre, toujours au premier plan, qui laisse passer
 *   les clics, posée sur la zone client de Dofus. Elle ne dessine que les ressources.
 * - Fenêtre de réglages, fenêtre de préparation (premier lancement), icône de notification,
 *   raccourcis globaux. Interface en français et en anglais.
 *
 * Mode démo : `npm run demo -- <capture.png>` affiche la capture dans une fausse fenêtre de
 * jeu et pose l'overlay dessus (analyse unique), pour vérifier sans le jeu.
 */
const { app, BrowserWindow, Tray, Menu, globalShortcut, ipcMain, screen, nativeImage, dialog } = require("electron");
const { spawn } = require("child_process");
const path = require("path");
const fs = require("fs");
const os = require("os");
const readline = require("readline");
const I18N = require("./i18n");

const MAC = process.platform === "darwin", WIN = process.platform === "win32";
const ROOT = path.join(__dirname, "..");
const TOOLS = path.join(ROOT, "tools");
// données (cartes, points de repère, icônes, ressources) : fournies avec l'application une fois
// installée ; en développement, le cache construit par `python tools/engine.py setup`
const CACHE = process.env.MR_CACHE || (app.isPackaged
  ? path.join(process.resourcesPath, "gamedata")
  : path.join(os.homedir(), ".minimap-ressource", "cache"));
const PYTHON = process.env.MR_PYTHON || (WIN ? "python" : "python3");
const SETUP_VERSION = 2;                 // même valeur que tools/engine.py
const DEMO = process.argv.includes("--demo");
const DEMO_IMAGE = DEMO ? process.argv[process.argv.indexOf("--demo") + 1] : null;
// --snapshot <dossier> (démo) : enregistre la fausse fenêtre de jeu et l'overlay, puis quitte
const SNAPSHOT = process.argv.includes("--snapshot") ? process.argv[process.argv.indexOf("--snapshot") + 1] : null;

const APP_ICON = path.join(__dirname, "build", WIN ? "icon.ico" : "icon.png");
const SETTINGS_FILE = () => path.join(app.getPath("userData"), "settings.json");
const DEFAULTS = {
  enabled: null,          // null = toutes les ressources
  lvlMax: 200,
  opacity: 0.95,
  markerScale: 1,
  hideHarvested: true,
  autoHarvest: true,       // détecte les récoltes via l'infobulle des ressources (moteur)
  respawn: 20,            // délai de repousse par défaut (min)
  respawnJobs: { "Paysan": 10 },   // céréales : ~10 min ; le reste est une estimation
  visible: true,
  bigMap: true,           // afficher aussi sur la grande carte du monde
  openOnStart: true,      // ouvrir les réglages au démarrage
  tooltip: true,          // infobulle au survol d'une map (ressources, quantités)
  keys: {},               // raccourcis modifiés (id d'action -> combinaison, "" = désactivé)
  lang: "auto",           // auto | fr | en
  autoStart: false,       // lancer avec l'ordinateur
};
let lastGood = null, lastGoodAt = 0, hideTimer = null, topAt = 0;

let overlay = null, settingsWin = null, demoWin = null, tray = null, detector = null;
let settings = { ...DEFAULTS };
let harvested = {};
let lastState = { ok: false, reason: "starting" };
let harvestMode = false;
let L = I18N.make("fr"), t = L.t;

// ------------------------------------------------------------------ réglages

function loadSettings() {
  // reprise des réglages de la première version (autre nom de dossier)
  const ud = app.getPath("userData"), old = path.join(app.getPath("appData"), "minimap-ressource-overlay");
  if (!fs.existsSync(SETTINGS_FILE()) && fs.existsSync(path.join(old, "settings.json"))) {
    fs.mkdirSync(ud, { recursive: true });
    for (const f of ["settings.json", "harvested.json"]) {
      try { fs.copyFileSync(path.join(old, f), path.join(ud, f)); } catch { /* absent */ }
    }
    try {                                          // cette version n'existait qu'en français
      const s = JSON.parse(fs.readFileSync(SETTINGS_FILE(), "utf8"));
      if (!s.lang) fs.writeFileSync(SETTINGS_FILE(), JSON.stringify({ ...s, lang: "fr" }, null, 1));
    } catch { /* ignoré */ }
  }
  try { settings = { ...DEFAULTS, ...JSON.parse(fs.readFileSync(SETTINGS_FILE(), "utf8")) }; } catch { /* défauts */ }
  try { harvested = JSON.parse(fs.readFileSync(path.join(app.getPath("userData"), "harvested.json"), "utf8")); } catch { harvested = {}; }
  pruneHarvested();
  // anciens raccourcis « Control+… » : même touche que « CommandOrControl+… » (contrôle des doublons)
  if (!MAC && settings.keys) for (const [id, acc] of Object.entries(settings.keys))
    if (typeof acc === "string") settings.keys[id] = acc.replace(/(^|\+)Control(?=\+)/, "$1CommandOrControl");
}
// délais de repousse (ms) : défaut + par métier
function delayMs() {
  return [Number(settings.respawn) || 0,
    ...Object.values(settings.respawnJobs || {}).map(Number)].filter(n => n > 0).map(n => n * 60000);
}
// ressources de chaque map (key -> { resId: quantité }), depuis les données du cache
let mapResCache = null;
function mapResources() {
  if (mapResCache) return mapResCache;
  mapResCache = new Map();
  try {
    for (const m of readData().maps || []) {
      const k = m.world + ":" + m.x + "," + m.y;
      // coords partagées par plusieurs maps (intérieurs de mines…) : on fusionne les quantités,
      // comme le fait l'overlay pour l'affichage
      const cur = mapResCache.get(k) || {};
      for (const [id, q] of Object.entries(m.res || {})) cur[id] = (cur[id] || 0) + q;
      mapResCache.set(k, cur);
    }
  } catch { /* cache absent */ }
  return mapResCache;
}
// ressource affichée sur la minimap ? (même règle que l'overlay : liste activée + niveau max)
let resByIdCache = null;
function resourceShown(id) {
  if (!resByIdCache) {
    resByIdCache = new Map();
    try { for (const r of readData().resources || []) resByIdCache.set(String(r.id), r); } catch { /* cache absent */ }
  }
  const r = resByIdCache.get(String(id));
  if (!r) return false;
  if (settings.enabled && !settings.enabled.includes(String(id))) return false;
  return (r.level ?? 0) <= settings.lvlMax;
}
// entrée harvested[key] sous forme { resId: [ts...] } ; null si la map est inconnue des données
function harvestEntry(key) {
  if (!mapResources().has(key)) return null;
  const v = harvested[key];
  return v && typeof v === "object" && !Array.isArray(v) ? v : {};
}
// oublie les unités dont le délai est écoulé (le fichier ne grossit plus sans fin)
function pruneHarvested() {
  const dms = delayMs();
  if (!dms.length) return;
  const maxMs = Math.max(...dms);
  const now = Date.now();
  let n = 0;
  for (const [k, v] of Object.entries(harvested)) {
    if (!v || typeof v !== "object" || Array.isArray(v)) { delete harvested[k]; n++; continue; }
    for (const [id, arr] of Object.entries(v)) {
      const keep = Array.isArray(arr) ? arr.filter(t => typeof t === "number" && now - t <= maxMs) : [];
      if (keep.length !== (arr || []).length) n++;
      if (keep.length) v[id] = keep; else { delete v[id]; n++; }
    }
    if (!Object.keys(v).length) { delete harvested[k]; n++; }
  }
  if (n) saveHarvested();
}
function saveSettings() {
  fs.mkdirSync(path.dirname(SETTINGS_FILE()), { recursive: true });
  fs.writeFileSync(SETTINGS_FILE(), JSON.stringify(settings, null, 1));
}
function saveHarvested() {
  fs.writeFileSync(path.join(app.getPath("userData"), "harvested.json"), JSON.stringify(harvested));
}
function currentLang() {
  if (settings.lang === "fr" || settings.lang === "en") return settings.lang;
  // automatique : première langue du système parmi celles de l'application
  const prefs = [...(app.getPreferredSystemLanguages?.() || []), app.getLocale() || ""];
  for (const l of prefs) {
    const k = l.toLowerCase().slice(0, 2);
    if (k === "fr" || k === "en") return k;
  }
  return "en";
}
function applyLang() { L = I18N.make(currentLang()); t = L.t; }
// les autres fenêtres doivent aussi connaître les raccourcis (textes d'aide)
function broadcast(channel, payload) {
  for (const w of [overlay, settingsWin]) if (w && !w.isDestroyed()) w.webContents.send(channel, payload);
}

// ------------------------------------------------------------------ données

function cacheReady() {
  try {
    const s = JSON.parse(fs.readFileSync(path.join(CACHE, "setup.json"), "utf8"));
    return s.version >= SETUP_VERSION
      && fs.existsSync(path.join(CACHE, "resources.json"))
      && fs.existsSync(path.join(CACHE, "worldmaps", "index.json"));
  } catch { return false; }
}
function readData() {
  const res = JSON.parse(fs.readFileSync(path.join(CACHE, "resources.json"), "utf8"));
  const worlds = JSON.parse(fs.readFileSync(path.join(CACHE, "worldmaps", "index.json"), "utf8"));
  return { ...res, projection: worlds, iconsDir: path.join(CACHE, "icons") };
}

// ------------------------------------------------------------------ moteur d'analyse

// installé : exécutable fourni avec l'application ; en développement : Python + tools/engine.py
function engine(args) {
  // MR_STATE : dernière position connue de la minimap (dossier modifiable de l'utilisateur)
  const env = { ...process.env, PYTHONIOENCODING: "utf-8", MR_CACHE: CACHE, MR_STATE: app.getPath("userData") };
  if (app.isPackaged) {
    const exe = path.join(process.resourcesPath, "engine", WIN ? "mr-engine.exe" : "mr-engine");
    return spawn(exe, args, { env, cwd: path.dirname(exe), windowsHide: true });
  }
  return spawn(PYTHON, [path.join(TOOLS, "engine.py"), ...args], { env, cwd: TOOLS, windowsHide: true });
}

function startDetector() {
  detector = engine(DEMO ? ["image", DEMO_IMAGE] : ["serve"]);
  readline.createInterface({ input: detector.stdout }).on("line", line => {
    let st;
    try { st = JSON.parse(line); } catch { return; }
    onState(st);
  });
  const started = Date.now();
  detector.stderr.on("data", d => console.error("[moteur]", d.toString().trim()));
  detector.on("error", e => {
    console.error("Moteur introuvable :", e.message);
    onState({ ok: false, reason: app.isPackaged ? "no-engine" : "no-python" });
  });
  detector.on("exit", code => {
    detector = null;
    if (DEMO || code === null || app.isQuitting) return;
    // arrêt rapide = erreur de configuration : on ne relance pas en boucle
    startDetector.fails = Date.now() - started < 15000 ? (startDetector.fails || 0) + 1 : 0;
    if (startDetector.fails >= 3) {
      onState({ ok: false, reason: "detector-failed" });
      return;
    }
    onState({ ok: false, reason: "detector-crashed" });
    setTimeout(startDetector, 3000);
  });
}
function stopDetector() {
  if (detector) { const d = detector; detector = null; d.removeAllListeners("exit"); d.kill(); }
}

function onState(st) {
  if (st.event === "harvest") {                              // événement du moteur, pas un état
    harvestLog("JS <- " + JSON.stringify(st));
    onAutoHarvest(st);
    return;
  }
  if (DEMO && demoWin) {
    // en démo, la "fenêtre du jeu" est la zone client de la fausse fenêtre
    const b = demoWin.getContentBounds();
    const sf = WIN ? screen.getDisplayMatching(b).scaleFactor : 1;
    st.window = [Math.round(b.x * sf), Math.round(b.y * sf), Math.round(b.width * sf), Math.round(b.height * sf)];
    st.focused = true;
  }
  // une analyse ratée isolée (infobulle, animation) ne doit pas faire clignoter l'overlay :
  // on garde le dernier bon résultat un court instant
  const now = Date.now();
  if (st.ok) { lastGood = st; lastGoodAt = now; }
  else if (st.reason === "no-minimap" && lastGood && now - lastGoodAt < 1500) {
    st = { ...lastGood, window: st.window, focused: st.focused };
  }
  lastState = st;
  placeOverlay(st);
  broadcast("state", st);
  if (SNAPSHOT && DEMO && st.reason !== "ready" && !onState.snapped) {
    onState.snapped = true;
    // test : MR_DEMO_HOVER=1 survole le centre de la minimap ; =2 la marque aussi
    if (process.env.MR_DEMO_HOVER && st.ok) {
      const sf = screen.getPrimaryDisplay().scaleFactor, [rx, ry, rw, rh] = st.rect;
      const p = { x: (rx + rw / 2) / sf, y: (ry + rh / 2) / sf };
      setTimeout(() => {
        if (process.env.MR_DEMO_HOVER === "2") overlay.webContents.send("mark-at", p);
        overlay.webContents.send("cursor", p);
      }, 800);
    }
    setTimeout(async () => {
      fs.mkdirSync(SNAPSHOT, { recursive: true });
      // test : MR_DEMO_SETTINGS=1 capture chaque onglet des réglages
      if (process.env.MR_DEMO_SETTINGS && settingsWin && !settingsWin.isDestroyed()) {
        const wc = settingsWin.webContents, wait = ms => new Promise(r => setTimeout(r, ms));
        settingsWin.setAlwaysOnTop(true, "screen-saver"); settingsWin.focus(); await wait(300);
        for (const tab of ["res", "harvest", "keys", "display"]) {
          await wc.executeJavaScript(`document.querySelector('[data-tab=${tab}]').click()`);
          wc.invalidate(); await wait(500);
          fs.writeFileSync(path.join(SNAPSHOT, `settings_${tab}.png`), (await wc.capturePage()).toPNG());
        }
      }
      fs.writeFileSync(path.join(SNAPSHOT, "game.png"), (await demoWin.webContents.capturePage()).toPNG());
      fs.writeFileSync(path.join(SNAPSHOT, "overlay.png"), (await overlay.webContents.capturePage()).toPNG());
      fs.writeFileSync(path.join(SNAPSHOT, "state.json"), JSON.stringify(st));
      app.quit();
    }, 2000);
  }
}

// fenêtre overlay = zone client de Dofus (Windows : px physiques -> px logiques ; macOS : points)
function placeOverlay(st) {
  if (!overlay) return;
  const shouldShow = settings.visible && st.window && (st.focused || harvestMode || isOwnWindowFocused());
  if (!shouldShow) {
    // masquage différé : une perte de focus d'un instant ne fait pas clignoter
    if (overlay.isVisible() && !hideTimer) {
      const delay = settings.visible && st.window ? 400 : 0;
      hideTimer = setTimeout(() => { hideTimer = null; if (overlay && !overlay.isDestroyed()) overlay.hide(); }, delay);
    }
    return;
  }
  if (hideTimer) { clearTimeout(hideTimer); hideTimer = null; }
  const [x, y, w, h] = st.window;
  const dip = WIN ? screen.screenToDipRect(null, { x, y, width: w, height: h }) : { x, y, width: w, height: h };
  const cur = overlay.getBounds();
  if (cur.x !== dip.x || cur.y !== dip.y || cur.width !== dip.width || cur.height !== dip.height) overlay.setBounds(dip);
  if (!overlay.isVisible()) {
    overlay.showInactive();
    topAt = 0;
  }
  if (Date.now() - topAt > 3000) {             // pas à chaque image : ça peut faire scintiller
    overlay.setAlwaysOnTop(true, "screen-saver");
    topAt = Date.now();
  }
}

function isOwnWindowFocused() {
  return [settingsWin, demoWin].some(w => w && !w.isDestroyed() && w.isFocused());
}

// ------------------------------------------------------------------ fenêtres

function createOverlay() {
  overlay = new BrowserWindow({
    width: 800, height: 600, show: false,
    transparent: true, frame: false, resizable: false, movable: false,
    focusable: false, skipTaskbar: true, hasShadow: false, alwaysOnTop: true,
    backgroundColor: "#00000000",
    webPreferences: { preload: path.join(__dirname, "preload.js"), backgroundThrottling: false },
  });
  overlay.setIgnoreMouseEvents(true);
  overlay.setAlwaysOnTop(true, "screen-saver");
  if (MAC) overlay.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  overlay.loadFile(path.join(__dirname, "renderer", "overlay.html"));
}

// fenêtres de l'application : sans barre de titre système, la barre fait partie du cadre en bois
function framedWindow(opts) {
  return new BrowserWindow({
    autoHideMenuBar: true, backgroundColor: "#2a1d10", icon: APP_ICON, title: "Minimap Ressource",
    ...(MAC ? { titleBarStyle: "hiddenInset", trafficLightPosition: { x: 14, y: 16 } } : { frame: false }),
    webPreferences: { preload: path.join(__dirname, "preload.js") },
    ...opts,
  });
}

function openSettings() {
  if (settingsWin && !settingsWin.isDestroyed()) { settingsWin.show(); settingsWin.focus(); return; }
  settingsWin = framedWindow({ width: 400, height: 760, minWidth: 360, minHeight: 480 });
  settingsWin.loadFile(path.join(__dirname, "renderer", "settings.html"));
}

function openDemo() {
  const img = nativeImage.createFromPath(path.resolve(DEMO_IMAGE));
  const { width, height } = img.getSize();
  const sf = screen.getPrimaryDisplay().scaleFactor;
  demoWin = new BrowserWindow({
    useContentSize: true, width: Math.round(width / sf), height: Math.round(height / sf),
    title: "Démo", autoHideMenuBar: true, resizable: false,
  });
  demoWin.loadURL(require("url").pathToFileURL(path.resolve(DEMO_IMAGE)).href);
  demoWin.webContents.on("did-finish-load", () =>
    demoWin.webContents.insertCSS("html,body{margin:0;overflow:hidden;background:#000} img{display:block;width:100vw;height:100vh}"));
  demoWin.on("move", () => onState({ ...lastState }));
  demoWin.on("closed", () => app.quit());
}

// ------------------------------------------------------------------ raccourcis (configurables)

const ACTIONS = [
  { id: "mark", def: "CommandOrControl+Alt+X", run: markUnderCursor },
  { id: "toggle", def: "CommandOrControl+Alt+M", run: () => toggleVisible() },
  { id: "harvestMode", def: "CommandOrControl+Alt+R", run: () => setHarvestMode(!harvestMode) },
  { id: "showHarvested", def: "", run: () => setSetting("hideHarvested", !settings.hideHarvested) },
  { id: "settings", def: "", run: () => openSettings() },
];
let keyStatus = {};
const keyOf = id => (settings.keys && id in settings.keys) ? settings.keys[id] : ACTIONS.find(a => a.id === id).def;
function prettyKey(acc) {
  if (!acc) return "";
  const names = { CommandOrControl: MAC ? "⌘" : "Ctrl", Control: "Ctrl", Command: "⌘", Alt: MAC ? "⌥" : "Alt", Shift: t("mod.shift") };
  return acc.split("+").map(k => names[k] || k).join(" + ");
}

function registerShortcuts() {
  globalShortcut.unregisterAll();
  keyStatus = {};
  for (const a of ACTIONS) {
    const acc = keyOf(a.id);
    if (!acc) { keyStatus[a.id] = "off"; continue; }
    let ok = false;
    try { ok = globalShortcut.register(acc, a.run); } catch { ok = false; }
    keyStatus[a.id] = ok ? "ok" : "taken";      // « taken » : déjà pris par un autre programme
  }
  broadcast("keys", keysInfo());
  buildTray();
}
function keysInfo() {
  return {
    actions: ACTIONS.map(({ id, def }) => {
      const help = t(`act.${id}.help`);
      return { id, def, label: t("act." + id), help: help === `act.${id}.help` ? "" : help, key: keyOf(id), pretty: prettyKey(keyOf(id)) };
    }),
    status: keyStatus,
  };
}
function setSetting(k, v) {
  settings[k] = v;
  saveSettings();
  broadcast("settings", settings);
  buildTray();
}
function markUnderCursor() {
  if (!overlay || overlay.isDestroyed() || !overlay.isVisible()) return;
  const p = screen.getCursorScreenPoint(), b = overlay.getBounds();
  overlay.webContents.send("mark-at", { x: p.x - b.x, y: p.y - b.y });
}

function toggleVisible() {
  settings.visible = !settings.visible;
  saveSettings();
  placeOverlay(lastState);
  broadcast("settings", settings);
  buildTray();
}

function setHarvestMode(on) {
  if (!overlay) return;
  harvestMode = on;
  overlay.setIgnoreMouseEvents(!on);
  overlay.setFocusable(on);
  broadcast("harvest-mode", on);
  placeOverlay(lastState);
  buildTray();
}

function trayIcon() {
  // macOS : petite icône de barre des menus ; Windows : 16/32 px selon l'écran
  const img = nativeImage.createFromPath(path.join(__dirname, "icon.png"));
  return MAC ? img.resize({ width: 18, height: 18 }) : img;
}

function buildTray() {
  if (!tray) {
    tray = new Tray(trayIcon());
    tray.on("click", openSettings);             // un clic sur l'icône ouvre les réglages
  }
  tray.setToolTip("Minimap Ressource" + (settings.visible ? "" : t("tray.hidden")));
  const k = id => keyOf(id) ? `   (${prettyKey(keyOf(id))})` : "";
  tray.setContextMenu(Menu.buildFromTemplate([
    { label: (settings.visible ? t("tray.hide") : t("tray.show")) + k("toggle"), click: toggleVisible },
    { label: (harvestMode ? t("tray.clickOff") : t("tray.clickOn")) + k("harvestMode"), click: () => setHarvestMode(!harvestMode) },
    { label: (settings.hideHarvested ? t("tray.showHarvested") : t("tray.hideHarvested")) + k("showHarvested"),
      click: () => setSetting("hideHarvested", !settings.hideHarvested) },
    { label: t("tray.forget"), click: () => { harvested = {}; saveHarvested(); broadcast("harvested", harvested); } },
    { type: "separator" },
    { label: t("tray.settings"), click: openSettings },
    { type: "separator" },
    { label: t("tray.quit"), click: () => app.quit() },
  ]));
}

function applyAutoStart() {
  if (!app.isPackaged) return;                  // en développement, on ne touche pas au démarrage du système
  try { app.setLoginItemSettings({ openAtLogin: !!settings.autoStart }); } catch { /* ignoré */ }
}

// ------------------------------------------------------------------ IPC

ipcMain.handle("get-data", () => readData());
ipcMain.handle("get-settings", () => settings);
ipcMain.handle("get-state", () => lastState);
ipcMain.handle("get-harvested", () => harvested);
ipcMain.handle("get-lang", () => currentLang());
ipcMain.on("set-settings", (_e, patch) => {
  const langChanged = "lang" in patch && patch.lang !== settings.lang;
  settings = { ...settings, ...patch };
  saveSettings();
  if ("autoStart" in patch) applyAutoStart();
  if (langChanged) {
    applyLang();
    registerShortcuts();
    for (const w of [overlay, settingsWin]) if (w && !w.isDestroyed()) w.webContents.reload();
    return;
  }
  broadcast("settings", settings);
  placeOverlay(lastState);
  buildTray();
});
// `on` vient de l'overlay, qui sait si la map est encore en repousse (délai selon ses ressources)
ipcMain.on("toggle-harvest", (_e, key, on) => {
  if (on === undefined) {
    const maxMs = Math.max(...delayMs(), 0);
    const v = harvestEntry(key);
    on = !(v && Object.values(v).some(arr => arr.some(t => Date.now() - t < maxMs)));
  }
  if (on) markMap(key, Date.now()); else delete harvested[key];
  saveHarvested();
  broadcast("harvested", harvested);
});
// marquage manuel : toutes les unités de toutes les ressources de la map
function markMap(key, at) {
  const res = mapResources().get(key);
  if (!res) return harvestLog("marquage ignoré (map inconnue " + key + ")");
  const h = {};
  for (const [id, q] of Object.entries(res)) h[id] = Array(Math.max(1, q | 0)).fill(at);
  harvested[key] = h;
}
ipcMain.on("reset-harvest", () => { harvested = {}; saveHarvested(); broadcast("harvested", harvested); });

// journal de debug partagé avec le moteur (mr-harvest.log dans le dossier d'état)
function harvestLog(msg) {
  try {
    fs.appendFileSync(path.join(app.getPath("userData"), "mr-harvest.log"),
      new Date().toTimeString().slice(0, 8) + " " + msg + "\n");
  } catch { /* journal indisponsible */ }
}

// récolte détectée par le moteur (infobulle de ressource, voir tools/harvest.py) : les timers
// sont par ressource et par unité — harvested[key] = { resId: [ts...] }
function onAutoHarvest(st) {
  if (!settings.autoHarvest || !st.key || !st.res) return harvestLog("ignoré (réglage off ou clé absente)");
  const now = Date.now();
  const dms = delayMs();
  if (!dms.length) return harvestLog("ignoré (aucun délai)");
  const maxMs = Math.max(...dms), minMs = Math.min(...dms);
  const key = st.key, id = String(st.res);
  const base = harvestEntry(key);
  if (!base) return harvestLog("ignoré (map inconnue " + key + ")");
  const qty = (mapResources().get(key) || {})[id] || 1;
  let arr = (Array.isArray(base[id]) ? base[id] : []).filter(t => now - t < maxMs);
  if (st.kind === "skip") {
    // map quittée sans récolte : ne marque que les ressources AFFICHÉES (règle utilisateur :
    // ce qu'on n'affiche pas n'est pas considéré comme déjà récolté) ; complète les unités
    // non marquées avec le timer raccourci
    if (!resourceShown(id)) return harvestLog("skip ignoré (ressource non affichée) " + key + " res=" + id);
    if (arr.length >= qty) return harvestLog("skip ignoré (déjà complet) " + key + " res=" + id);
    while (arr.length < qty) arr.push(now - minMs / 2);
  } else {
    // click (timer complet dès le clic) ou transition (milieu estimé) : une unité de plus ;
    // si toutes sont déjà marquées, on recycle la plus ancienne
    let at;
    if (st.kind === "click") at = st.t1;
    else if (st.kind === "transition") at = Math.round(((st.t0 || now) + st.t1) / 2);
    else return harvestLog("ignoré (type inconnu " + st.kind + ")");
    if (arr.length >= qty) arr.splice(arr.indexOf(Math.min(...arr)), 1);
    arr.push(at);
  }
  harvested[key] = { ...base, [id]: arr };
  harvestLog("marque " + st.kind + " " + key + " res=" + id + " unites=" + arr.length);
  saveHarvested();
  broadcast("harvested", harvested);
}
ipcMain.handle("get-keys", () => keysInfo());
// barre de titre intégrée
ipcMain.on("win", (e, what) => {
  const w = BrowserWindow.fromWebContents(e.sender);
  if (!w) return;
  if (what === "min") w.minimize();
  else if (what === "close") w.close();
});
ipcMain.handle("platform", () => process.platform);
ipcMain.on("reset-keys", () => { settings.keys = {}; saveSettings(); registerShortcuts(); });
// pendant qu'on enregistre une touche, les raccourcis sont suspendus (sinon ils l'interceptent)
ipcMain.on("keys-recording", (_e, on) => { if (on) globalShortcut.unregisterAll(); else registerShortcuts(); });
ipcMain.handle("set-key", (_e, id, acc) => {
  if (!ACTIONS.some(a => a.id === id)) return { error: "?" };
  if (acc) {
    const other = ACTIONS.find(a => a.id !== id && keyOf(a.id) === acc);
    if (other) return { error: t("keys.dup", { name: t("act." + other.id) }) };
  }
  settings.keys = { ...(settings.keys || {}), [id]: acc };
  saveSettings();
  registerShortcuts();
  if (acc && keyStatus[id] === "taken") return { error: t("keys.taken") };
  return { ok: true };
});
// ------------------------------------------------------------------ démarrage

function startApp() {
  createOverlay();
  buildTray();
  // position du curseur (lecture seule) pour l'infobulle : l'overlay laisse passer les clics,
  // il ne reçoit donc pas les survols ; on lui transmet la position relative à sa fenêtre
  let lastCur = "";
  setInterval(() => {
    if (!overlay || overlay.isDestroyed() || !overlay.isVisible() || !settings.tooltip) return;
    if (DEMO && process.env.MR_DEMO_HOVER) return;   // test : survol simulé, pas la vraie souris
    const p = screen.getCursorScreenPoint(), b = overlay.getBounds();
    const key = p.x + "," + p.y;
    if (key === lastCur) return;
    lastCur = key;
    overlay.webContents.send("cursor", { x: p.x - b.x, y: p.y - b.y });
  }, 50);
  registerShortcuts();
  if (DEMO) {
    openDemo();
    demoWin.webContents.once("did-finish-load", startDetector);
    if (process.env.MR_DEMO_SETTINGS) openSettings();
  } else {
    startDetector();
    if (settings.openOnStart || process.argv.includes("--settings")) openSettings();
  }
}

// une seule instance : relancer l'application ouvre simplement les réglages de celle qui tourne.
// Vérifié avant tout le reste, pour qu'un second lancement ne démarre ni moteur ni overlay.
const GOT_LOCK = DEMO || app.requestSingleInstanceLock();
if (!GOT_LOCK) app.exit(0);
app.on("second-instance", () => openSettings());

// les fenêtres n'affichent que les pages de l'application : ni navigation ni nouvelle fenêtre
app.on("web-contents-created", (_e, wc) => {
  wc.setWindowOpenHandler(() => ({ action: "deny" }));
  wc.on("will-navigate", e => e.preventDefault());
});

app.whenReady().then(() => {
  if (!GOT_LOCK) return;
  if (MAC) app.dock?.hide();                     // application de barre des menus
  loadSettings();
  applyLang();
  applyAutoStart();
  if (DEMO && (!DEMO_IMAGE || !fs.existsSync(DEMO_IMAGE))) { console.error("Usage : npm run demo -- <capture.png>"); app.quit(); return; }
  if (!cacheReady()) {
    const t = I18N.make(currentLang()).t;
    const msg = (app.isPackaged ? t("err.dataPackaged") : t("err.dataDev")).replace("{dir}", CACHE);
    console.error(msg);
    dialog.showErrorBox("Minimap Ressource", msg);
    app.quit();
    return;
  }
  startApp();
});

app.on("before-quit", () => { app.isQuitting = true; stopDetector(); });
app.on("will-quit", () => globalShortcut.unregisterAll());
app.on("window-all-closed", e => e.preventDefault());   // reste dans la zone de notification
