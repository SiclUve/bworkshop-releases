"use strict";
/*
 * Rendu de l'overlay : uniquement les ressources, dans le rectangle de la minimap détecté.
 * Coordonnées reçues du détecteur en px physiques de la zone client de Dofus ;
 * le canvas travaille en px physiques (largeur = innerWidth * devicePixelRatio).
 * Projection : écran = scale * carte + (tx, ty), carte = origine + (x, y) * taille de map.
 */
const JOB_COLORS = {
  "Bûcheron": "#7fbf5a", "Mineur": "#c9a26b", "Paysan": "#e6d35a",
  "Alchimiste": "#6fc7c0", "Pêcheur": "#5a9fe6", "Base": "#c48ad6", "Autre": "#bbbbbb",
};

const canvas = document.getElementById("c");
const ctx = canvas.getContext("2d");
const harvestEl = document.getElementById("harvest");

let data, settings, state = { ok: false }, harvested = {}, harvestMode = false;
const resources = {}, cellsByWorld = new Map(), icons = new Map();
let dirty = true;
let tr = k => k, lang = "fr";       // traduction (i18n.js)
const resName = r => (r.names && r.names[lang]) || r.name;

function iconURL(iconId) {
  return "file:///" + (data.iconsDir + "/" + iconId + ".png").replace(/\\/g, "/");
}
function icon(iconId) {
  let im = icons.get(iconId);
  if (!im) {
    im = new Image();
    im.onload = () => { dirty = true; };
    im.src = iconURL(iconId);
    icons.set(iconId, im);
  }
  return im.complete && im.naturalWidth ? im : null;
}

function resize() {
  canvas.width = Math.round(innerWidth * devicePixelRatio);
  canvas.height = Math.round(innerHeight * devicePixelRatio);
  dirty = true;
}

const visible = id => {
  const r = resources[id];
  return r && (!settings.enabled || settings.enabled.includes(String(id))) && (r.level ?? 0) <= settings.lvlMax;
};
// délai de repousse d'une ressource (min) : celui de son métier, sinon le délai par défaut
const delayMin = id => settings.respawnJobs?.[resources[id]?.job] ?? settings.respawn;
// ms restantes avant repousse de la ressource id sur la map key (0 = disponible)
const remainingMs = (key, id) => {
  const t = harvested[key];
  return t ? Math.max(0, t + delayMin(id) * 60000 - Date.now()) : 0;
};
// map entièrement en repousse (toutes ses ressources affichées)
const harvestedNow = (key, list) => !!harvested[key] && list.every(([id]) => remainingMs(key, id) > 0);

function draw() {
  dirty = false;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  if (!data || !settings) return;
  const dpr = devicePixelRatio;

  if (!state.ok) return;                              // l'état s'affiche dans les réglages, pas sur le jeu

  const P = data.projection[String(state.world)];
  const cells = cellsByWorld.get(String(state.world));
  if (!P || !cells) return;
  const s = state.scale;
  // prédiction : pendant un glissement, on prolonge le mouvement mesuré pour rattraper le délai
  // capture -> affichage ; elle s'éteint dès que les mises à jour s'arrêtent (carte immobile)
  const age = performance.now() - motion.at;
  const lead = age < 70 ? Math.min(age + LEAD_MS, 60) : 0;
  const tx = state.tx + motion.vx * lead, ty = state.ty + motion.vy * lead;
  const [rx, ry, rw, rh] = state.rect;
  // grande carte du monde (cadre qui occupe presque toute la fenêtre) : selon le réglage
  if (!settings.bigMap && rw * rh > 0.5 * canvas.width * canvas.height) return;
  const cw = P.mapW * s, ch = P.mapH * s;            // taille d'une map à l'écran (px physiques)

  ctx.save();
  ctx.beginPath();
  ctx.rect(rx, ry, rw, rh);
  ctx.clip();
  ctx.globalAlpha = settings.opacity;

  // maps visibles dans le rectangle
  const x0 = Math.floor(((rx - tx) / s - P.originX) / P.mapW) - 1;
  const x1 = Math.ceil(((rx + rw - tx) / s - P.originX) / P.mapW) + 1;
  const y0 = Math.floor(((ry - ty) / s - P.originY) / P.mapH) - 1;
  const y1 = Math.ceil(((ry + rh - ty) / s - P.originY) / P.mapH) + 1;
  for (const c of cells.values()) {
    if (c.x < x0 || c.x > x1 || c.y < y0 || c.y > y1) continue;
    let list = Object.entries(c.res).filter(([id]) => visible(id)).sort((a, b) => b[1] - a[1]);
    if (!list.length) continue;
    const key = state.world + ":" + c.x + "," + c.y;
    const done = harvestedNow(key, list);
    if (done && settings.hideHarvested) continue;
    // repousse partielle (métiers aux délais différents) : seules les ressources revenues
    if (!done && harvested[key]) {
      const back = list.filter(([id]) => remainingMs(key, id) === 0);
      if (settings.hideHarvested) list = back;
      else list = back.concat(list.filter(([id]) => remainingMs(key, id) > 0));
    }
    const sx = (P.originX + c.x * P.mapW) * s + tx;
    const sy = (P.originY + c.y * P.mapH) * s + ty;
    ctx.globalAlpha = settings.opacity * (done ? 0.35 : 1);
    const k = settings.markerScale;
    if (cw >= 38 * dpr) drawIcons(list, sx, sy, cw, ch, k);
    else if (cw >= 14 * dpr) drawOne(list[0], sx + cw / 2, sy + ch / 2, Math.min(22 * dpr * k, ch * 0.95));
    else drawDot(list[0], sx + cw / 2, sy + ch / 2, 3 * dpr * k);
  }
  ctx.restore();
}

function drawIcons(list, sx, sy, cw, ch, k) {
  const n = Math.min(list.length, 4);
  const cols = n > 1 ? 2 : 1, rows = n > 2 ? 2 : 1;
  const size = Math.min(cw / cols, ch / rows, 40 * devicePixelRatio * k) * 0.92;
  const gx = sx + (cw - cols * size) / 2, gy = sy + (ch - rows * size) / 2;
  for (let i = 0; i < n; i++) {
    const [id, q] = list[i];
    const x = gx + (i % cols) * size, y = gy + Math.floor(i / cols) * size;
    const im = icon(resources[id].iconId);
    if (im) drawImageHalo(im, x, y, size);
    if (size >= 18 * devicePixelRatio) badge(String(q), x + size, y + size, Math.max(9 * devicePixelRatio, size * 0.3));
  }
}

// pas de fond ni de contour sombre : icône nue avec un léger halo clair pour la lisibilité
function drawImageHalo(im, x, y, size) {
  ctx.save();
  ctx.shadowColor = "rgba(255,255,255,.75)";
  ctx.shadowBlur = Math.max(2, size * 0.12);
  ctx.drawImage(im, x, y, size, size);
  ctx.restore();
}

function drawOne([id], cx, cy, size) {
  const im = icon(resources[id].iconId);
  if (im) drawImageHalo(im, cx - size / 2, cy - size / 2, size);
}

function drawDot([id], cx, cy, r) {
  ctx.save();
  ctx.fillStyle = JOB_COLORS[resources[id].job] || JOB_COLORS.Autre;
  ctx.shadowColor = "rgba(255,255,255,.8)";
  ctx.shadowBlur = r;
  ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.fill();
  ctx.restore();
}

function badge(text, rx, by, fs) {
  ctx.font = `700 ${fs}px Segoe UI, sans-serif`;
  const w = ctx.measureText(text).width + 6;
  ctx.fillStyle = "rgba(255,255,255,.85)";
  ctx.beginPath();
  ctx.roundRect(rx - w, by - fs - 1, w, fs + 2, (fs + 2) / 2);
  ctx.fill();
  ctx.fillStyle = "#3a2e1a";
  ctx.fillText(text, rx - w + 3, by - 2);
}

// mode récolte : un clic marque la map sous le curseur
canvas.addEventListener("click", e => {
  if (!harvestMode || !state.ok) return;
  const P = data.projection[String(state.world)];
  const px = e.clientX * devicePixelRatio, py = e.clientY * devicePixelRatio;
  const [rx, ry, rw, rh] = state.rect;
  if (px < rx || py < ry || px > rx + rw || py > ry + rh) return;
  const x = Math.floor(((px - state.tx) / state.scale - P.originX) / P.mapW);
  const y = Math.floor(((py - state.ty) / state.scale - P.originY) / P.mapH);
  const c = cellsByWorld.get(String(state.world))?.get(x + "," + y);
  if (c) toggleCell(state.world + ":" + x + "," + y, c);
});

// marque la map, ou la démarque si une de ses ressources est encore en repousse
function toggleCell(key, c) {
  const ids = Object.keys(c.res);
  const pending = !!harvested[key] && ids.some(id => remainingMs(key, id) > 0);
  window.mr.toggleHarvest(key, !pending);
}

// raccourcis configurés (pour les textes d'aide)
let keys = { actions: [] };
const keyLabel = id => keys.actions.find(a => a.id === id)?.pretty || "";

// raccourci « marquer » : la map sous le curseur
function onMarkAt(p) {
  const hit = cellAt(p.x * devicePixelRatio, p.y * devicePixelRatio);
  if (!hit) return;
  const pending = !!harvested[hit.key] && Object.keys(hit.c.res).some(id => remainingMs(hit.key, id) > 0);
  toggleCell(hit.key, hit.c);
  flash(p.x, p.y, !pending);
}

// petit retour visuel du marquage
const flashEl = document.getElementById("flash");
function flash(x, y, marked) {
  flashEl.textContent = tr(marked ? "flash.marked" : "flash.unmarked");
  flashEl.style.left = x + 14 + "px";
  flashEl.style.top = y - 26 + "px";
  flashEl.hidden = false;
  flashEl.classList.remove("go"); void flashEl.offsetWidth; flashEl.classList.add("go");
  clearTimeout(flash.t);
  flash.t = setTimeout(() => { flashEl.hidden = true; }, 900);
}

// infobulle : la map sous le curseur, affichée après un court arrêt (pas pendant un glissement)
const tipEl = document.getElementById("tip");
const tip = { key: null, since: 0, x: 0, y: 0 };

function cellAt(px, py) {
  if (!state.ok || !data) return null;
  const [rx, ry, rw, rh] = state.rect;
  if (px < rx || py < ry || px > rx + rw || py > ry + rh) return null;
  if (!settings.bigMap && rw * rh > 0.5 * canvas.width * canvas.height) return null;
  const P = data.projection[String(state.world)];
  if (!P) return null;
  const x = Math.floor(((px - state.tx) / state.scale - P.originX) / P.mapW);
  const y = Math.floor(((py - state.ty) / state.scale - P.originY) / P.mapH);
  const c = cellsByWorld.get(String(state.world))?.get(x + "," + y);
  if (!c) return null;
  const list = Object.entries(c.res).filter(([id]) => visible(id)).sort((a, b) => b[1] - a[1]);
  return list.length ? { c, list, key: state.world + ":" + x + "," + y } : null;
}

function onCursor(p) {
  tip.x = p.x; tip.y = p.y;
  const hit = settings.tooltip ? cellAt(p.x * devicePixelRatio, p.y * devicePixelRatio) : null;
  if (!hit) { tip.key = null; tipEl.hidden = true; return; }
  if (hit.key !== tip.key) { tip.key = hit.key; tip.since = performance.now(); tipEl.hidden = true; }
}

function updateTip() {
  if (!tip.key || performance.now() - tip.since < 250 || performance.now() - motion.at < 300 && (motion.vx || motion.vy)) {
    if (!tipEl.hidden && (!tip.key || (motion.vx || motion.vy))) tipEl.hidden = true;
    return;
  }
  // contenu rafraîchi au changement de map, de récolte, de position de note, ou toutes les 15 s
  const ver = tip.key + "|" + (harvested[tip.key] || 0) + "|" + (settings.tipPos || "minimap") + "|" + Math.floor(Date.now() / 15000);
  if (!tipEl.hidden && tipEl.dataset.key === ver) return;
  const hit = cellAt(tip.x * devicePixelRatio, tip.y * devicePixelRatio);
  if (!hit) { tipEl.hidden = true; return; }
  const esc = s => String(s).replace(/[&<>"]/g, ch => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[ch]));
  const left = ms => ms >= 60000 ? tr("min", { n: Math.ceil(ms / 60000) }) : tr("lessMin");
  const rows = hit.list.slice(0, 8).map(([id, q]) => {
    const r = resources[id], ms = remainingMs(hit.key, id);
    const right = ms > 0 ? `<span class="q wait">${esc(tr("tip.wait", { t: left(ms) }))}</span>` : `<span class="q">×${q}</span>`;
    return `<div class="row${ms > 0 ? " off" : ""}"><img src="${iconURL(r.iconId)}"><span>${esc(resName(r))}</span>` +
      `<span class="lvl">${esc(tr("tip.lvl", { n: r.level ?? "?" }))}</span>${right}</div>`;
  }).join("");
  const more = hit.list.length > 8 ? `<div class="lvl">${esc(tr("tip.more", { n: hit.list.length - 8 }))}</div>` : "";
  const markKey = keyLabel("mark");
  const hint = harvested[hit.key] || !markKey ? "" : `<div class="hint">${esc(tr("tip.markHint", { key: markKey }))}</div>`;
  tipEl.innerHTML = `<div class="pos">[${hit.c.x}, ${hit.c.y}]</div>${rows}${more}${hint}`;
  tipEl.dataset.key = ver;
  tipEl.hidden = false;
  // Position de la note selon le réglage « tipPos » :
  // - « minimap » (défaut) : sur la minimap, près du curseur ;
  // - « beside » : à côté du rectangle de la minimap, du côté le plus proche du curseur
  //   qui a la place (pour ne pas masquer les icônes) ; à défaut (grande carte qui occupe
  //   presque toute la fenêtre), repli près du curseur.
  const w = tipEl.offsetWidth, h = tipEl.offsetHeight;
  const dpr = devicePixelRatio;
  const [rx, ry, rw, rh] = (state.rect || [0, 0, 0, 0]).map(v => v / dpr);
  let x, y;
  if (settings.tipPos === "beside" && rw > 0 && rh > 0) {
    const cands = [
      [rx + rw / 2 - w / 2, ry - h - 10],        // au-dessus du rectangle
      [rx - w - 10, ry + rh / 2 - h / 2],        // à gauche
      [rx + rw / 2 - w / 2, ry + rh + 10],       // en dessous
      [rx + rw + 10, ry + rh / 2 - h / 2],       // à droite
    ].filter(([cx, cy]) => cx >= 4 && cy >= 4 && cx + w <= innerWidth - 4 && cy + h <= innerHeight - 4);
    if (cands.length) {
      const near = (a, b) => Math.hypot(a[0] + w / 2 - tip.x, a[1] + h / 2 - tip.y)
        <= Math.hypot(b[0] + w / 2 - tip.x, b[1] + h / 2 - tip.y) ? a : b;
      [x, y] = cands.reduce(near);
    }
  }
  if (x === undefined) {
    x = tip.x + 16; y = tip.y + 16;
    if (x + w > innerWidth - 4) x = tip.x - w - 12;
    if (y + h > innerHeight - 4) y = tip.y - h - 12;
  }
  tipEl.style.left = Math.max(4, x) + "px";
  tipEl.style.top = Math.max(4, y) + "px";
}

// délai estimé entre la capture d'une image et son affichage à l'écran (≈ une image d'écran)
const LEAD_MS = 16;
const motion = { vx: 0, vy: 0, at: 0 };

function onState(st) {
  const now = performance.now();
  const dt = now - motion.at;
  const same = state.ok && st.ok && st.world === state.world && Math.abs(st.scale / state.scale - 1) < 1e-4;
  if (same && st.tracking === "pan" && dt > 0 && dt < 120) {
    const vx = (st.tx - state.tx) / dt, vy = (st.ty - state.ty) / dt;
    motion.vx = 0.6 * vx + 0.4 * motion.vx;          // lissage léger
    motion.vy = 0.6 * vy + 0.4 * motion.vy;
  } else {
    motion.vx = motion.vy = 0;
  }
  motion.at = now;
  state = st;
  dirty = true;
}

function loop() {
  // tant qu'une prédiction est en cours, on redessine à chaque image d'écran
  if (dirty || ((motion.vx || motion.vy) && performance.now() - motion.at < 90)) draw();
  updateTip();
  requestAnimationFrame(loop);
}
setInterval(() => { dirty = true; }, 30000);   // repousse des récoltes
addEventListener("resize", resize);

(async () => {
  const L = I18N.make(await window.mr.getLang());
  tr = L.t; lang = L.lang;
  data = await window.mr.getData();
  settings = await window.mr.getSettings();
  harvested = await window.mr.getHarvested();
  state = await window.mr.getState();
  for (const r of data.resources) resources[r.id] = r;
  for (const m of data.maps) {
    const w = String(m.world);
    if (!cellsByWorld.has(w)) cellsByWorld.set(w, new Map());
    const wc = cellsByWorld.get(w), k = m.x + "," + m.y;
    const c = wc.get(k) || { x: m.x, y: m.y, res: {} };
    for (const [id, q] of Object.entries(m.res)) c.res[id] = (c.res[id] || 0) + q;
    wc.set(k, c);
  }
  window.mr.on("state", onState);
  window.mr.on("cursor", onCursor);
  window.mr.on("mark-at", onMarkAt);
  keys = await window.mr.getKeys();
  window.mr.on("keys", k => { keys = k; tipEl.dataset.key = ""; });
  window.mr.on("settings", s => { settings = s; dirty = true; });
  window.mr.on("harvested", h => { harvested = h; dirty = true; });
  window.mr.on("harvest-mode", on => {
    harvestMode = on;
    const k = keyLabel("harvestMode");
    harvestEl.textContent = tr("harvestBar") + (k ? tr("harvestBar.back", { key: k }) : "");
    harvestEl.hidden = !on;
    document.body.classList.toggle("harvest", on);
  });
  resize();
  loop();
})();
