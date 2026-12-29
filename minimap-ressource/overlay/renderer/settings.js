"use strict";
const JOB_COLORS = {
  "Bûcheron": "#7fbf5a", "Mineur": "#c9a26b", "Paysan": "#e6d35a",
  "Alchimiste": "#6fc7c0", "Pêcheur": "#5a9fe6", "Base": "#c48ad6", "Autre": "#bbbbbb",
};
const JOB_ORDER = ["Bûcheron", "Mineur", "Paysan", "Alchimiste", "Pêcheur", "Base", "Autre"];
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

let data, settings, L, t;
const jobName = j => t("job." + j);
const resName = r => (r.names && r.names[L.lang]) || r.name;
const worldName = w => (data.worldNames?.[L.lang]?.[w]) || data.worlds[w] || t("state.world", { n: w });

function showState(st) {
  const el = $("status");
  if (st.ok) {
    el.className = "status ok";
    el.textContent = t("state.ok", { world: worldName(st.world) });
    el.title = t("state.okTitle", { n: st.inliers, ms: st.ms });      // détail technique au survol
  } else {
    el.className = "status warn";
    el.textContent = t("state." + st.reason) !== "state." + st.reason ? t("state." + st.reason) : (st.reason || "…");
    el.title = "";
  }
}

const enabledSet = () => new Set(settings.enabled ?? data.resources.map(r => String(r.id)));
function saveEnabled(set) { settings.enabled = [...set]; window.mr.setSettings({ enabled: settings.enabled }); }

function buildList() {
  const box = $("jobs");
  const byJob = {};
  for (const r of data.resources) (byJob[r.job] ||= []).push(r);
  const counts = {};
  for (const m of data.maps) for (const id in m.res) counts[id] = (counts[id] || 0) + 1;
  const on = enabledSet();
  const iconURL = id => "file:///" + (data.iconsDir + "/" + id + ".png").replace(/\\/g, "/");

  for (const job of JOB_ORDER.filter(j => byJob[j])) {
    const list = byJob[job].sort((a, b) => (a.level ?? 0) - (b.level ?? 0) || resName(a).localeCompare(resName(b)));
    const sec = document.createElement("section");
    sec.className = "job";
    sec.innerHTML = `<label><input type="checkbox" class="jobToggle"><span class="dot" style="background:${JOB_COLORS[job]}"></span>${esc(jobName(job))}<span class="count">${list.length}</span></label><button class="only" title="${esc(t("res.onlyTitle"))}">${esc(t("res.only"))}</button>`;
    for (const r of list) {
      const row = document.createElement("label");
      row.className = "res";
      row.dataset.name = (resName(r) + " " + r.name).toLowerCase();
      row.innerHTML = `<input type="checkbox" value="${r.id}" ${on.has(String(r.id)) ? "checked" : ""}>
        <img src="${iconURL(r.iconId)}" alt="" loading="lazy"><span>${esc(resName(r))}</span>
        <span class="lvl">${esc(t("res.lvl", { n: r.level ?? "?" }))} · ${esc(t(counts[r.id] === 1 ? "res.mapsOne" : "res.maps", { n: counts[r.id] || 0 }))}</span>`;
      sec.appendChild(row);
    }
    box.appendChild(sec);
  }
  syncJobs();
  box.addEventListener("click", e => {
    if (!e.target.classList.contains("only")) return;
    e.preventDefault();
    const mine = e.target.closest(".job");
    const set = new Set();
    document.querySelectorAll(".job").forEach(sec => sec.querySelectorAll(".res input").forEach(i => {
      i.checked = sec === mine;
      if (i.checked) set.add(i.value);
    }));
    syncJobs();
    saveEnabled(set);
  });
  box.addEventListener("change", e => {
    const el = e.target, set = enabledSet();
    if (el.classList.contains("jobToggle")) {
      el.closest(".job").querySelectorAll(".res input").forEach(i => { i.checked = el.checked; el.checked ? set.add(i.value) : set.delete(i.value); });
    } else if (el.value) el.checked ? set.add(el.value) : set.delete(el.value);
    syncJobs();
    saveEnabled(set);
  });
}

function syncJobs() {
  document.querySelectorAll(".job").forEach(sec => {
    const boxes = [...sec.querySelectorAll(".res input")];
    const n = boxes.filter(b => b.checked).length;
    const tg = sec.querySelector(".jobToggle");
    tg.checked = n === boxes.length;
    tg.indeterminate = n > 0 && n < boxes.length;
  });
}

function setAll(on) {
  const set = enabledSet();
  document.querySelectorAll(".res").forEach(row => {
    if (row.classList.contains("hidden")) return;
    const i = row.querySelector("input");
    i.checked = on;
    on ? set.add(i.value) : set.delete(i.value);
  });
  syncJobs();
  saveEnabled(set);
}

// ------------------------------------------------------------------ onglets
function setupTabs() {
  const show = id => {
    document.querySelectorAll("nav button").forEach(b => b.classList.toggle("on", b.dataset.tab === id));
    document.querySelectorAll(".tab").forEach(s => { s.hidden = s.id !== "tab-" + id; });
    sessionStorage.setItem("tab", id);
  };
  document.querySelector("nav").addEventListener("click", e => { if (e.target.dataset.tab) show(e.target.dataset.tab); });
  show(sessionStorage.getItem("tab") || "res");
}

// ------------------------------------------------------------------ raccourcis
let keys = { actions: [], status: {} };

// touche du clavier -> nom attendu par Electron (null = touche refusée)
function keyName(e) {
  const c = e.code;
  if (/^Key[A-Z]$/.test(c)) return c.slice(3);
  if (/^Digit\d$/.test(c)) return c.slice(5);
  if (/^F([1-9]|1[0-9]|2[0-4])$/.test(c)) return c;
  if (/^Numpad\d$/.test(c)) return "num" + c.slice(6);
  const map = { Space: "Space", ArrowUp: "Up", ArrowDown: "Down", ArrowLeft: "Left", ArrowRight: "Right",
    Home: "Home", End: "End", PageUp: "PageUp", PageDown: "PageDown", Insert: "Insert", Tab: "Tab" };
  return map[c] || null;
}
const modsOf = e => [e.ctrlKey && "ctrl", e.altKey && "alt", e.shiftKey && "shift"].filter(Boolean);
const modLabel = m => t("mod." + m);

function renderKeys() {
  const box = $("keys");
  box.innerHTML = "";
  for (const a of keys.actions) {
    const st = keys.status[a.id];
    const row = document.createElement("div");
    row.className = "key";
    row.innerHTML = `<span class="name"></span>
      <span class="ctl"><button class="rec"></button><button class="x">✕</button></span>
      ${a.help ? `<span class="help"></span>` : ""}<span class="err" hidden></span>`;
    row.querySelector(".name").textContent = a.label;
    row.querySelector(".x").title = t("keys.off");
    if (a.help) row.querySelector(".help").textContent = a.help;
    const rec = row.querySelector(".rec"), err = row.querySelector(".err");
    const label = () => { rec.textContent = a.key ? a.pretty : t("keys.none"); rec.classList.toggle("empty", !a.key); };
    label();
    if (st === "taken") { err.textContent = t("keys.taken"); err.hidden = false; }
    const save = async acc => {
      const r = await window.mr.setKey(a.id, acc);
      if (r.error) { err.textContent = r.error; err.hidden = false; label(); }
    };
    rec.onclick = () => {
      if (rec.classList.contains("listening")) return;
      rec.classList.add("listening");
      rec.textContent = t("keys.press");
      err.hidden = true;
      window.mr.recordingKeys(true);
      const stop = () => {
        rec.classList.remove("listening");
        removeEventListener("keydown", onKey, true);
        rec.removeEventListener("blur", stop);
        window.mr.recordingKeys(false);
        label();
      };
      const onKey = e => {
        e.preventDefault(); e.stopPropagation();
        if (["Control", "Alt", "Shift", "Meta"].includes(e.key)) { rec.textContent = modsOf(e).map(modLabel).join(" + ") + " + …"; return; }
        if (e.key === "Escape") return stop();
        if (e.key === "Backspace" || e.key === "Delete") { stop(); return save(""); }
        const k = keyName(e), mods = modsOf(e);
        if (!k) { err.textContent = t("keys.bad"); err.hidden = false; return; }
        if (!mods.length && !/^F\d+$/.test(k)) { err.textContent = t("keys.needMod"); err.hidden = false; return; }
        const acc = [...mods.map(m => ({ ctrl: "CommandOrControl", alt: "Alt", shift: "Shift" }[m])), k].join("+");
        stop();
        rec.textContent = [...mods.map(modLabel), k].join(" + ");
        save(acc);
      };
      addEventListener("keydown", onKey, true);
      rec.addEventListener("blur", stop);
    };
    row.querySelector(".x").onclick = () => save("");
    box.appendChild(row);
  }
  // texte d'aide qui cite le raccourci « marquer »
  const mark = keys.actions.find(x => x.id === "mark");
  const k = mark?.key ? mark.pretty : t("keys.disabled");
  const [before, after] = t("harvest.step2").split("{key}");
  $("step2").innerHTML = `${esc(before)}<kbd>${esc(k)}</kbd>${esc(after ?? "")}`;
}

// ------------------------------------------------------------------ récap des récoltes
let harvested = {};
const mapsByKey = new Map();
function renderSummary() {
  const box = $("summary");
  const now = Date.now();
  const byId = new Map(data.resources.map(r => [String(r.id), r]));
  const delay = id => (settings.respawnJobs?.[byId.get(String(id))?.job] ?? settings.respawn) * 60000;
  const items = [];
  for (const [key, at] of Object.entries(harvested)) {
    const m = mapsByKey.get(key);
    if (!m) continue;
    const ends = Object.keys(m.res).map(id => at + delay(id));
    const last = Math.max(...ends), first = Math.min(...ends);
    if (last > now) items.push({ key, m, first, last });
  }
  items.sort((a, b) => a.first - b.first);
  const fmt = ms => ms < 60000 ? t("lessMin") : t("min", { n: Math.ceil(ms / 60000) });
  if (!items.length) {
    box.innerHTML = `<h2>${esc(t("harvest.pending"))}</h2><span class="muted">${esc(t("harvest.none"))}</span>`;
    return;
  }
  box.innerHTML = `<h2>${esc(t(items.length === 1 ? "harvest.pendingNOne" : "harvest.pendingN", { n: items.length }))}</h2>` + items.slice(0, 8).map(it =>
    `<div class="summary-row"><span>[${it.m.x}, ${it.m.y}] ${it.m.world !== 1 ? "· " + esc(worldName(it.m.world)) : ""}</span>` +
    `<span class="when">${esc(it.first > now ? t("harvest.in", { t: fmt(it.first - now) }) : t("harvest.partial"))}</span></div>`).join("") +
    (items.length > 8 ? `<div class="muted">${esc(t("harvest.more", { n: items.length - 8 }))}</div>` : "");
}

// délai de repousse par métier
function buildDelays() {
  const box = $("respawnJobs");
  const jobs = JOB_ORDER.filter(j => data.resources.some(r => r.job === j));
  box.innerHTML = jobs.map(j => `<label class="delay"><span class="dot" style="background:${JOB_COLORS[j]}"></span>` +
    `<span class="name">${esc(jobName(j))}</span><input type="number" min="1" max="600" data-job="${esc(j)}"> min</label>`).join("");
  box.querySelectorAll("input").forEach(i => {
    i.value = settings.respawnJobs?.[i.dataset.job] ?? settings.respawn;
    i.addEventListener("change", () => {
      const v = Math.max(1, Math.min(600, Number(i.value) || settings.respawn));
      i.value = v;
      settings.respawnJobs = { ...(settings.respawnJobs || {}), [i.dataset.job]: v };
      window.mr.setSettings({ respawnJobs: settings.respawnJobs });
      renderSummary();
    });
  });
}

function bind(id, key, parse = v => v, fmt) {
  const el = $(id), out = $(id + "Out");
  const show = () => { if (out) out.textContent = fmt ? fmt(el.value) : el.value; };
  if (el.type === "checkbox") el.checked = !!settings[key]; else el.value = settings[key];
  show();
  el.addEventListener(el.type === "checkbox" ? "change" : "input", () => {
    show();
    window.mr.setSettings({ [key]: el.type === "checkbox" ? el.checked : parse(el.value) });
  });
}

(async () => {
  L = I18N.make(await window.mr.getLang());
  t = L.t;
  L.apply(document);
  if (await window.mr.platform() === "darwin") document.body.classList.add("mac");
  const sw = document.querySelector(".switch span");
  sw.dataset.on = t("switch.on"); sw.dataset.off = t("switch.off");
  $("winMin").onclick = () => window.mr.win("min");
  $("winClose").onclick = () => window.mr.win("close");

  data = await window.mr.getData();
  settings = await window.mr.getSettings();
  settings.lvlMin ??= 1; settings.lvlMax ??= 200;
  setupTabs();
  for (const m of data.maps) mapsByKey.set(m.world + ":" + m.x + "," + m.y, m);
  harvested = await window.mr.getHarvested();
  renderSummary();
  setInterval(renderSummary, 15000);
  window.mr.on("harvested", h => { harvested = h; renderSummary(); });
  keys = await window.mr.getKeys();
  renderKeys();
  window.mr.on("keys", k => { keys = k; renderKeys(); });
  $("resetKeys").onclick = () => window.mr.resetKeys();
  bind("visible", "visible");
  bind("bigMap", "bigMap");
  bind("openOnStart", "openOnStart");
  bind("autoStart", "autoStart");
  bind("tooltip", "tooltip");
  bind("opacity", "opacity", Number, v => Math.round(v * 100) + " %");
  bind("markerScale", "markerScale", Number, v => "×" + Number(v).toFixed(1));
  bind("hideHarvested", "hideHarvested");
  bind("lang", "lang");
  buildDelays();
  // curseurs de niveau : les ressources n'existent qu'aux niveaux 1, 10, 20, …, 200 ;
  // le curseur porte un index dans cette liste (0-20), le réglage garde le niveau réel
  const LEVELS = [1, ...Array.from({ length: 20 }, (_, i) => (i + 1) * 10)];
  const lvlIndex = v => LEVELS.reduce((b, l, i) => (Math.abs(l - v) < Math.abs(LEVELS[b] - v) ? i : b), 0);
  for (const key of ["lvlMin", "lvlMax"]) {
    const el = $(key), out = $(key + "Out");
    el.value = lvlIndex(settings[key]);
    out.textContent = LEVELS[el.value];
    el.addEventListener("input", () => {
      out.textContent = LEVELS[el.value];
      window.mr.setSettings({ [key]: LEVELS[el.value] });
    });
  }
  // les deux curseurs ne se croisent pas : monter le min pousse le max, baisser le max tire le min
  $("lvlMin").addEventListener("input", () => {
    if (Number($("lvlMin").value) <= Number($("lvlMax").value)) return;
    $("lvlMax").value = $("lvlMin").value;
    $("lvlMaxOut").textContent = LEVELS[$("lvlMax").value];
    window.mr.setSettings({ lvlMax: LEVELS[$("lvlMax").value] });
  });
  $("lvlMax").addEventListener("input", () => {
    if (Number($("lvlMax").value) >= Number($("lvlMin").value)) return;
    $("lvlMin").value = $("lvlMax").value;
    $("lvlMinOut").textContent = LEVELS[$("lvlMin").value];
    window.mr.setSettings({ lvlMin: LEVELS[$("lvlMin").value] });
  });
  buildList();
  $("search").addEventListener("input", () => {
    const q = $("search").value.trim().toLowerCase();
    document.querySelectorAll(".res").forEach(r => r.classList.toggle("hidden", !!q && !r.dataset.name.includes(q)));
  });
  $("all").onclick = () => setAll(true);
  $("none").onclick = () => setAll(false);
  $("resetHarvest").onclick = () => window.mr.resetHarvest();
  showState(await window.mr.getState());
  window.mr.on("state", showState);
  window.mr.on("settings", s => {
    settings = s;
    $("visible").checked = s.visible;
    $("hideHarvested").checked = s.hideHarvested;
  });
})();
