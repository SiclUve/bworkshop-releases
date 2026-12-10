"use strict";

// Projection par monde (table WorldMapsDataRoot du jeu, cache/worldmaps/index.json),
// en pixels de l'image du monde : coin haut-gauche de la map (x, y) =
// (P.originX + x * P.mapW, P.originY + y * P.mapH)
let P = { originX: 0, originY: 0, mapW: 1, mapH: 1 };
let ORIGIN_X = 0, ORIGIN_Y = 0, MAP_W = 1, MAP_H = 1;
const MIN_SCALE = 0.1, MAX_SCALE = 2;

const JOB_COLORS = {
  "Bûcheron": "#7fbf5a", "Mineur": "#c9a26b", "Paysan": "#e6d35a",
  "Alchimiste": "#6fc7c0", "Pêcheur": "#5a9fe6", "Base": "#c48ad6", "Autre": "#bbbbbb",
};
const JOB_ORDER = ["Bûcheron", "Mineur", "Paysan", "Alchimiste", "Pêcheur", "Base", "Autre"];
const JOB_LABEL = { "Base": "Divers" };

const canvas = document.getElementById("map");
const ctx = canvas.getContext("2d");
const tip = document.getElementById("tip");
const coordsEl = document.getElementById("coords");

const store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem("mr." + k)) ?? d; } catch { return d; } },
  set(k, v) { localStorage.setItem("mr." + k, JSON.stringify(v)); },
};

let meta, resources = {}, worlds = {}, worldNames = {};
let world = String(store.get("world", 1));
const cellsByWorld = new Map();                       // monde -> ("x,y" -> { x, y, res: {id: qty} })
let cells = new Map();
let enabled = new Set(store.get("enabled", []));
let harvested = store.get("harvested", {});           // "monde:x,y" -> timestamp
let views = store.get("views", {});                   // monde -> { s, ox, oy }
let view = { s: 0.35, ox: 0, oy: 0 };
let dirty = true, hoverKey = null;
const tiles = new Map(), icons = new Map();

// ---------- chargement ----------

async function load() {
  worlds = await (await fetch("/cache/worldmaps/index.json")).json();
  const data = await (await fetch("/cache/resources.json")).json();
  worldNames = data.worlds || {};
  for (const r of data.resources) resources[r.id] = r;
  for (const m of data.maps) {
    const w = String(m.world ?? 1);
    if (!cellsByWorld.has(w)) cellsByWorld.set(w, new Map());
    const wc = cellsByWorld.get(w), k = m.x + "," + m.y;
    const c = wc.get(k) || { x: m.x, y: m.y, res: {} };
    for (const [id, q] of Object.entries(m.res)) c.res[id] = (c.res[id] || 0) + q;
    wc.set(k, c);
  }
  if (!store.get("enabled", null)) enabled = new Set(Object.keys(resources));

  const sel = document.getElementById("world");
  const ids = Object.keys(worlds).filter(w => cellsByWorld.has(w))
    .sort((a, b) => (a === "1" ? -1 : b === "1" ? 1 : (worldNames[a] || "").localeCompare(worldNames[b] || "")));
  sel.innerHTML = ids.map(w => `<option value="${w}">${worldNames[w] || "Monde " + w} (${cellsByWorld.get(w).size})</option>`).join("");
  if (!ids.includes(world)) world = ids[0];
  sel.value = world;
  sel.addEventListener("change", () => switchWorld(sel.value));

  buildPanel();
  resize();
  await switchWorld(world);
}

async function switchWorld(w) {
  world = String(w);
  store.set("world", world);
  meta = await (await fetch(`/cache/tiles/${world}/meta.json`)).json();
  P = worlds[world];
  ORIGIN_X = P.originX; ORIGIN_Y = P.originY; MAP_W = P.mapW; MAP_H = P.mapH;
  cells = cellsByWorld.get(world) || new Map();
  clearHover();
  updateCounts();
  if (views[world]) view = { ...views[world] };
  else fitWorld();
  dirty = true;
}

// vue initiale : le centre des maps qui ont des ressources
function fitWorld() {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const c of cells.values()) { x0 = Math.min(x0, c.x); y0 = Math.min(y0, c.y); x1 = Math.max(x1, c.x); y1 = Math.max(y1, c.y); }
  if (!isFinite(x0)) { x0 = x1 = y0 = y1 = 0; }
  // en pixels de l'image, bornés à l'image (une map isolée hors carte ne doit pas décentrer)
  let px0 = Math.max(0, ORIGIN_X + (x0 - 1) * MAP_W), py0 = Math.max(0, ORIGIN_Y + (y0 - 1) * MAP_H);
  let px1 = Math.min(meta.width, ORIGIN_X + (x1 + 2) * MAP_W), py1 = Math.min(meta.height, ORIGIN_Y + (y1 + 2) * MAP_H);
  if (px1 <= px0 || py1 <= py0) { px0 = 0; py0 = 0; px1 = meta.width; py1 = meta.height; }
  const free = innerWidth - panelWidth();
  const s = Math.max(MIN_SCALE, Math.min(1, Math.min(free / (px1 - px0), innerHeight / (py1 - py0)) * 0.9));
  view.s = s;
  view.ox = (innerWidth + panelWidth()) / 2 - (px0 + px1) / 2 * s;
  view.oy = innerHeight / 2 - (py0 + py1) / 2 * s;
  saveView();
  dirty = true;
}

// largeur cachée par le panneau (déplié), pour centrer dans la partie visible
function panelWidth() {
  const p = document.getElementById("panel");
  return p.classList.contains("collapsed") ? 0 : p.getBoundingClientRect().right;
}

function icon(iconId) {
  let im = icons.get(iconId);
  if (!im) {
    im = new Image();
    im.onload = () => { dirty = true; };
    im.src = `/cache/icons/${iconId}.png`;
    icons.set(iconId, im);
  }
  return im.complete && im.naturalWidth ? im : null;
}

function tile(lvl, c, r) {
  const k = `${world}/${lvl}/${c}_${r}`;
  let im = tiles.get(k);
  if (!im) {
    im = new Image();
    im.onload = () => { dirty = true; };
    im.src = `/cache/tiles/${k}.webp`;
    tiles.set(k, im);
  }
  return im.complete && im.naturalWidth ? im : null;
}

// ---------- vue ----------

function resize() {
  const dpr = window.devicePixelRatio || 1;
  canvas.width = innerWidth * dpr;
  canvas.height = innerHeight * dpr;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  dirty = true;
}

function centerOn(x, y, s) {
  view.s = s;
  const wx = ORIGIN_X + (x + 0.5) * MAP_W, wy = ORIGIN_Y + (y + 0.5) * MAP_H;
  view.ox = (innerWidth + panelWidth()) / 2 - wx * s;
  view.oy = innerHeight / 2 - wy * s;
  saveView();
  dirty = true;
}

const toWorld = (sx, sy) => [(sx - view.ox) / view.s, (sy - view.oy) / view.s];
const toMap = (wx, wy) => [Math.floor((wx - ORIGIN_X) / MAP_W), Math.floor((wy - ORIGIN_Y) / MAP_H)];
let saveTimer;
function saveView() {
  views[world] = { ...view };
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => store.set("views", views), 300);
}
const harvestKey = k => world + ":" + k;

// ---------- filtres ----------

const lvlMax = document.getElementById("lvlMax");
const search = document.getElementById("search");
const hideHarvested = document.getElementById("hideHarvested");
const respawn = document.getElementById("respawn");
lvlMax.value = store.get("lvlMax", 200);
hideHarvested.checked = store.get("hideHarvested", true);
respawn.value = store.get("respawn", 20);

function isVisible(id) {
  const r = resources[id];
  return r && enabled.has(String(id)) && (r.level ?? 0) <= +lvlMax.value;
}

function isHarvested(k) {
  const t = harvested[harvestKey(k)];
  return t && Date.now() - t < +respawn.value * 60000;
}

function visibleRes(c) {
  return Object.entries(c.res)
    .filter(([id]) => isVisible(id))
    .sort((a, b) => b[1] - a[1]);
}

// ---------- rendu ----------

function draw() {
  dirty = false;
  const W = innerWidth, H = innerHeight, s = view.s;
  ctx.fillStyle = "#12161a";
  ctx.fillRect(0, 0, W, H);

  // tuiles : niveau dont la résolution couvre l'échelle courante
  const lvl = Math.max(0, Math.min(meta.levels - 1, Math.floor(Math.log2(1 / s))));
  const span = meta.tile * 2 ** lvl;                    // taille d'une tuile en px monde
  const [x0, y0] = toWorld(0, 0), [x1, y1] = toWorld(W, H);
  const c0 = Math.max(0, Math.floor(x0 / span)), c1 = Math.min(Math.ceil(meta.width / span) - 1, Math.floor(x1 / span));
  const r0 = Math.max(0, Math.floor(y0 / span)), r1 = Math.min(Math.ceil(meta.height / span) - 1, Math.floor(y1 / span));
  ctx.imageSmoothingQuality = "high";
  for (let c = c0; c <= c1; c++) for (let r = r0; r <= r1; r++) {
    const im = tile(lvl, c, r);
    if (im) ctx.drawImage(im, c * span * s + view.ox, r * span * s + view.oy, im.naturalWidth * 2 ** lvl * s, im.naturalHeight * 2 ** lvl * s);
  }

  // ressources
  const cw = MAP_W * s, ch = MAP_H * s;
  const [mx0, my0] = toMap(x0, y0), [mx1, my1] = toMap(x1, y1);
  for (const c of cells.values()) {
    if (c.x < mx0 - 1 || c.x > mx1 + 1 || c.y < my0 - 1 || c.y > my1 + 1) continue;
    const list = visibleRes(c);
    if (!list.length) continue;
    const k = c.x + "," + c.y;
    const done = isHarvested(k);
    if (done && hideHarvested.checked) continue;
    const sx = (ORIGIN_X + c.x * MAP_W) * s + view.ox, sy = (ORIGIN_Y + c.y * MAP_H) * s + view.oy;
    ctx.globalAlpha = done ? 0.35 : 1;

    if (k === hoverKey) {
      ctx.strokeStyle = "rgba(255,230,160,.9)"; ctx.lineWidth = 1.5;
      ctx.strokeRect(sx + .5, sy + .5, cw - 1, ch - 1);
    }

    // le style dépend de la taille d'une map à l'écran (les mondes n'ont pas la même échelle)
    if (cw >= 38) drawIcons(list, sx, sy, cw, ch);
    else if (cw >= 17) drawOne(list[0], sx + cw / 2, sy + ch / 2, Math.min(22, ch * 0.9));
    else drawDot(list[0], sx + cw / 2, sy + ch / 2);
    ctx.globalAlpha = 1;
  }
}

function drawIcons(list, sx, sy, cw, ch) {
  const n = Math.min(list.length, 4);
  const cols = n > 1 ? 2 : 1, rows = n > 2 ? 2 : 1;
  const size = Math.min(cw / cols, ch / rows, 48) * 0.92;
  const gx = sx + (cw - cols * size) / 2, gy = sy + (ch - rows * size) / 2;
  for (let i = 0; i < n; i++) {
    const [id, q] = list[i];
    const x = gx + (i % cols) * size, y = gy + Math.floor(i / cols) * size;
    const im = icon(resources[id].iconId);
    if (im) ctx.drawImage(im, x, y, size, size);
    if (size >= 18) badge(String(q), x + size, y + size, Math.max(9, size * 0.32));
  }
  if (list.length > 4 && size >= 18) badge("+" + (list.length - 4), sx + cw, sy + 10, 10);
}

function drawOne([id, q], cx, cy, size) {
  const r = resources[id];
  ctx.fillStyle = "rgba(0,0,0,.45)";
  ctx.beginPath(); ctx.arc(cx, cy, size / 2 + 1, 0, Math.PI * 2); ctx.fill();
  const im = icon(r.iconId);
  if (im) ctx.drawImage(im, cx - size / 2, cy - size / 2, size, size);
  else drawDot([id, q], cx, cy);
}

function drawDot([id], cx, cy) {
  ctx.fillStyle = JOB_COLORS[resources[id].job] || JOB_COLORS.Autre;
  ctx.beginPath(); ctx.arc(cx, cy, 3, 0, Math.PI * 2); ctx.fill();
  ctx.strokeStyle = "rgba(0,0,0,.6)"; ctx.lineWidth = 1; ctx.stroke();
}

function badge(text, rx, by, fs) {
  ctx.font = `600 ${fs}px Segoe UI, sans-serif`;
  const w = ctx.measureText(text).width + 6;
  ctx.fillStyle = "rgba(0,0,0,.7)";
  ctx.fillRect(rx - w, by - fs - 2, w, fs + 3);
  ctx.fillStyle = "#fff";
  ctx.fillText(text, rx - w + 3, by - 2);
}

function loop() { if (dirty) draw(); requestAnimationFrame(loop); }

// ---------- interactions ----------

let drag = null;
canvas.addEventListener("pointerdown", e => {
  drag = { x: e.clientX, y: e.clientY, ox: view.ox, oy: view.oy, moved: false };
  canvas.setPointerCapture(e.pointerId);
});
canvas.addEventListener("pointermove", e => {
  if (drag) {
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (Math.abs(dx) + Math.abs(dy) > 4) { drag.moved = true; canvas.classList.add("dragging"); }
    if (drag.moved) { view.ox = drag.ox + dx; view.oy = drag.oy + dy; saveView(); dirty = true; }
  }
  hover(e.clientX, e.clientY);
});
canvas.addEventListener("pointerup", e => {
  if (drag && !drag.moved) toggleHarvest(e.clientX, e.clientY);
  drag = null;
  canvas.classList.remove("dragging");
});
function clearHover() { tip.hidden = true; hoverKey = null; dirty = true; }
canvas.addEventListener("pointerleave", clearHover);
document.getElementById("panel").addEventListener("pointerenter", clearHover);
canvas.addEventListener("wheel", e => {
  e.preventDefault();
  const f = Math.exp(-e.deltaY * 0.0015);
  const s = Math.min(MAX_SCALE, Math.max(MIN_SCALE, view.s * f));
  const [wx, wy] = toWorld(e.clientX, e.clientY);
  view.s = s;
  view.ox = e.clientX - wx * s;
  view.oy = e.clientY - wy * s;
  saveView();
  dirty = true;
  hover(e.clientX, e.clientY);
}, { passive: false });
addEventListener("resize", resize);

function hover(sx, sy) {
  const [mx, my] = toMap(...toWorld(sx, sy));
  coordsEl.textContent = `[${mx}, ${my}]`;
  const k = mx + "," + my;
  const c = cells.get(k);
  const list = c ? visibleRes(c) : [];
  if (k !== hoverKey) { hoverKey = list.length ? k : null; dirty = true; }
  if (!list.length) { tip.hidden = true; return; }
  const done = isHarvested(k);
  tip.innerHTML = `<h2>[${mx}, ${my}]</h2>` + list.map(([id, q]) => {
    const r = resources[id];
    return `<div class="item"><img src="/cache/icons/${r.iconId}.png" alt=""> ${r.name} <b>×${q}</b></div>`;
  }).join("") + `<div class="hint ${done ? "done" : ""}">${done ? "Récoltée — clic pour annuler" : "Clic : marquer comme récoltée"}</div>`;
  tip.hidden = false;
  const tw = tip.offsetWidth, th = tip.offsetHeight;
  tip.style.left = Math.min(innerWidth - tw - 8, sx + 16) + "px";
  tip.style.top = Math.min(innerHeight - th - 8, sy + 16) + "px";
}

function toggleHarvest(sx, sy) {
  const [mx, my] = toMap(...toWorld(sx, sy));
  const k = mx + "," + my;
  const c = cells.get(k);
  if (!c || !visibleRes(c).length) return;
  if (isHarvested(k)) delete harvested[harvestKey(k)]; else harvested[harvestKey(k)] = Date.now();
  store.set("harvested", harvested);
  dirty = true;
  hover(sx, sy);
}

// les récoltes réapparaissent d'elles-mêmes : on redessine chaque minute
setInterval(() => { dirty = true; }, 60000);

// ---------- panneau ----------

function buildPanel() {
  const box = document.getElementById("jobs");
  const byJob = {};
  for (const r of Object.values(resources)) (byJob[r.job] ||= []).push(r);
  for (const job of JOB_ORDER.filter(j => byJob[j])) {
    const list = byJob[job].sort((a, b) => (a.level ?? 0) - (b.level ?? 0) || a.name.localeCompare(b.name));
    const sec = document.createElement("section");
    sec.className = "job";
    sec.innerHTML = `<label><input type="checkbox" class="jobToggle"><span class="dot" style="background:${JOB_COLORS[job]}"></span>${JOB_LABEL[job] || job}<span class="count">${list.length}</span></label>`;
    for (const r of list) {
      const row = document.createElement("label");
      row.className = "res";
      row.dataset.name = r.name.toLowerCase();
      row.dataset.id = r.id;
      row.innerHTML = `<input type="checkbox" value="${r.id}" ${enabled.has(String(r.id)) ? "checked" : ""}>
        <img src="/cache/icons/${r.iconId}.png" alt="" loading="lazy">
        <span>${r.name}</span><span class="lvl">niv. ${r.level ?? "?"} · <span class="n">0</span> maps</span>`;
      sec.appendChild(row);
    }
    box.appendChild(sec);
  }
  syncJobToggles();

  box.addEventListener("change", e => {
    const t = e.target;
    if (t.classList.contains("jobToggle")) {
      t.closest(".job").querySelectorAll(".res input").forEach(i => { i.checked = t.checked; setEnabled(i.value, t.checked); });
    } else if (t.value) setEnabled(t.value, t.checked);
    syncJobToggles();
    saveEnabled();
  });
}

// nombre de maps par ressource dans le monde affiché ; les ressources absentes sont estompées
function updateCounts() {
  const counts = {};
  for (const c of cells.values()) for (const id in c.res) counts[id] = (counts[id] || 0) + 1;
  document.querySelectorAll(".res").forEach(row => {
    const n = counts[row.dataset.id] || 0;
    row.querySelector(".n").textContent = n;
    row.classList.toggle("absent", n === 0);
  });
}

function setEnabled(id, on) { if (on) enabled.add(String(id)); else enabled.delete(String(id)); }
function saveEnabled() { store.set("enabled", [...enabled]); clearHover(); }
function syncJobToggles() {
  document.querySelectorAll(".job").forEach(sec => {
    const boxes = [...sec.querySelectorAll(".res input")];
    const on = boxes.filter(b => b.checked).length;
    const t = sec.querySelector(".jobToggle");
    t.checked = on === boxes.length;
    t.indeterminate = on > 0 && on < boxes.length;
  });
}

search.addEventListener("input", () => {
  const q = search.value.trim().toLowerCase();
  document.querySelectorAll(".res").forEach(r => r.classList.toggle("hidden", !!q && !r.dataset.name.includes(q)));
});
lvlMax.addEventListener("input", () => {
  document.getElementById("lvlMaxOut").textContent = lvlMax.value;
  store.set("lvlMax", +lvlMax.value);
  dirty = true;
});
document.getElementById("lvlMaxOut").textContent = lvlMax.value;
hideHarvested.addEventListener("change", () => { store.set("hideHarvested", hideHarvested.checked); dirty = true; });
respawn.addEventListener("change", () => { store.set("respawn", +respawn.value); dirty = true; });
document.getElementById("all").onclick = () => setAll(true);
document.getElementById("none").onclick = () => setAll(false);
document.getElementById("resetHarvest").onclick = () => {
  for (const k of Object.keys(harvested)) if (k.startsWith(world + ":")) delete harvested[k];
  store.set("harvested", harvested);
  dirty = true;
};
document.getElementById("collapse").onclick = () => document.getElementById("panel").classList.toggle("collapsed");

function setAll(on) {
  document.querySelectorAll(".res input").forEach(i => {
    if (i.closest(".res").classList.contains("hidden")) return;   // respecte la recherche
    i.checked = on; setEnabled(i.value, on);
  });
  syncJobToggles();
  saveEnabled();
}

load().then(loop).catch(err => {
  document.body.insertAdjacentHTML("beforeend",
    `<p style="position:fixed;inset:auto 12px 12px auto;color:#f88">Données introuvables : lancez les scripts de tools/ (${err.message})</p>`);
});
