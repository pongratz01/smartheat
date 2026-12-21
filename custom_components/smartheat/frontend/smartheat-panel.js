/* SmartHeat – Heizungs-Panel für Home Assistant. Vanilla Web Component, kein Build-Schritt. */
const DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
const DAY_LABEL = { mon: "Mo", tue: "Di", wed: "Mi", thu: "Do", fri: "Fr", sat: "Sa", sun: "So" };
const DAY_LONG = { mon: "Montag", tue: "Dienstag", wed: "Mittwoch", thu: "Donnerstag", fri: "Freitag", sat: "Samstag", sun: "Sonntag" };
const KIND_LABEL = { sonoff_trvzb: "Sonoff TRVZB", aqara_e1: "Aqara E1", tado: "Tado über die Cloud (V1, V2, V3, V3+)", tado_local: "Tado lokal (HomeKit V3/V3+, Matter tado X)", generic: "Anderes Thermostat" };
const DEFAULT_DAY = [{ start: "00:00", temp: 17 }, { start: "06:00", temp: 21 }, { start: "22:00", temp: 17 }];
const DEFAULT_SCHEDULE = () => Object.fromEntries(DAYS.map((d) => [d, DEFAULT_DAY.map((p) => ({ ...p }))]));
const ICON = {
  snow: '<path d="M12 2v20M4.9 6.5l14.2 11M4.9 17.5l14.2-11M9 4l3 2 3-2M9 20l3-2 3 2" stroke="currentColor" stroke-width="1.7" fill="none" stroke-linecap="round"/>',
  ac: '<path d="M3 6h18v7H3zM6 10h12M7 16c0 1.5-1 2-1 3M12 16c0 1.5-1 2-1 3M17 16c0 1.5-1 2-1 3" stroke="currentColor" stroke-width="1.6" fill="none" stroke-linecap="round"/>',
  rain: '<path d="M6 14a4 4 0 0 1 .6-7.95A5.5 5.5 0 0 1 17.4 7 3.5 3.5 0 0 1 17.5 14H6zm1 2.5-1 3m5-3-1 3m5-3-1 3" stroke="currentColor" stroke-width="1.6" fill="none" stroke-linecap="round"/>',
  search: '<path d="M10.5 4a6.5 6.5 0 0 1 5.2 10.4l4.4 4.4-1.4 1.4-4.4-4.4A6.5 6.5 0 1 1 10.5 4zm0 2a4.5 4.5 0 1 0 0 9 4.5 4.5 0 0 0 0-9z"/>',
  flame: '<path d="M12 2c1 3.5-1.5 5.5-1.5 8a2.5 2.5 0 0 0 5 0c0-1-.3-2-.8-2.8C17.6 9 19 11.6 19 14.5A7 7 0 0 1 5 14.5C5 9.5 10 7 12 2z"/>',
  move: '<path d="M12 2l3 3h-2v6h6V9l3 3-3 3v-2h-6v6h2l-3 3-3-3h2v-6H5v2l-3-3 3-3v2h6V5H9z"/>',
  drop: '<path d="M12 3s6 6.6 6 11a6 6 0 0 1-12 0c0-4.4 6-11 6-11z"/>',
  window: '<path d="M4 3h16v18H4zM12 3v18M4 12h16" fill="none" stroke="currentColor" stroke-width="1.8"/>',
  moon: '<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>',
  sun: '<circle cx="12" cy="12" r="4.5"/><path d="M12 1.5v3M12 19.5v3M1.5 12h3M19.5 12h3M4.6 4.6l2.1 2.1M17.3 17.3l2.1 2.1M4.6 19.4l2.1-2.1M17.3 6.7l2.1-2.1" stroke="currentColor" stroke-width="1.8"/>',
  hand: '<path d="M8 13V5.5a1.5 1.5 0 0 1 3 0V11m0-6.5a1.5 1.5 0 0 1 3 0V11m0-5a1.5 1.5 0 0 1 3 0v8.5A6.5 6.5 0 0 1 10.5 21 5.5 5.5 0 0 1 5 17l-1.6-3.3a1.4 1.4 0 0 1 2.4-1.4L8 15" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>',
  clock: '<circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M12 7v5l3 2" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
  power: '<path d="M12 3v8M7 6.5a7 7 0 1 0 10 0" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/>',
  pause: '<rect x="6.5" y="5" width="3.5" height="14" rx="1"/><rect x="14" y="5" width="3.5" height="14" rx="1"/>',
  rise: '<path d="M4 17l6-6 4 4 6-7" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/><path d="M15 8h5v5" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/>',
  minus: '<path d="M6 12h12" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/>',
  plus: '<path d="M6 12h12M12 6v12" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/>',
  back: '<path d="M15 5l-7 7 7 7" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/>',
  menu: '<path d="M4 7h16M4 12h16M4 17h16" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>',
  trash: '<path d="M5 7h14M10 7V5h4v2M7 7l1 13h8l1-13" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>',
  split: '<path d="M12 4v16" stroke="currentColor" stroke-width="2" stroke-dasharray="3 2.5"/><path d="M5 9l-3 3 3 3M19 9l3 3-3 3" fill="none" stroke="currentColor" stroke-width="1.8"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/>',
  alert: '<path d="M12 3l10 18H2z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="M12 10v5M12 17.5v.5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>',
  home: '<path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>',
  suitcase: '<rect x="3" y="7" width="18" height="13" rx="2" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2" fill="none" stroke="currentColor" stroke-width="1.8"/>',
  person: '<circle cx="12" cy="8" r="4" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M4 21a8 8 0 0 1 16 0" fill="none" stroke="currentColor" stroke-width="1.8"/>',
  car: '<path d="M4 16V12l2-5h12l2 5v4M4 16h16M4 16v2M20 16v2M3 12h18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><circle cx="7.5" cy="14" r="1"/><circle cx="16.5" cy="14" r="1"/>',
  bell: '<path d="M6 17V11a6 6 0 0 1 12 0v6l2 2H4zM10 21h4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>',
  leaf: '<path d="M5 19c0-8 5-13 15-14-1 10-6 15-14 15M5 19l7-7" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
};
const SETTINGS_TABS = [
  ["general", "Allgemein", "home"], ["rooms", "Räume", "split"], ["times", "Heizzeiten & Saison", "clock"],
  ["presence", "Anwesenheit & Urlaub", "person"], ["notify", "Benachrichtigungen", "bell"], ["sensors", "Sensor-Check", "alert"],
  ["cabinet", "Heizöl & Speicher", "drop"], ["pv", "Sonnenstrom", "sun"], ["ac", "Klimaanlagen", "ac"], ["more", "Sprache & Sicherung", "menu"],
];
const icon = (name, size = 18) => `<svg class="ic" viewBox="0 0 24 24" width="${size}" height="${size}" fill="currentColor" aria-hidden="true">${ICON[name] || ""}</svg>`;

const pm = (s) => { const [h, m] = s.split(":").map(Number); return h * 60 + m; };
const fm = (m) => `${String(Math.floor(m / 60) % 24).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
const clone = (o) => JSON.parse(JSON.stringify(o));
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const num = (t, d = 1) => (t == null || isNaN(t) ? "–" : Number(t).toFixed(d).replace(".", ","));
const euro = (v) => (v == null ? "–" : Number(v).toLocaleString("de-DE", { style: "currency", currency: "EUR" }));
const deg = (t) => (t == null ? "–" : `${num(t)} °C`);
const todayIdx = () => (new Date().getDay() + 6) % 7;
const hhmm = (iso) => (iso ? new Date(iso).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" }) : "");
const dayWord = (iso) => {
  if (!iso) return "";
  const d = new Date(iso); const t = new Date(); const tm = new Date(); tm.setDate(t.getDate() + 1);
  if (d.toDateString() === t.toDateString()) return "";
  if (d.toDateString() === tm.toDateString()) return "morgen ";
  return d.toLocaleDateString("de-DE", { weekday: "long" }) + " ";
};
const minutesText = (m) => (m == null ? "–" : m < 60 ? `${Math.round(m)} min` : `${Math.floor(m / 60)} h ${String(Math.round(m % 60)).padStart(2, "0")} min`);

/* Warme Temperaturfarben für den Heizplan (kalt = gedecktes Blau, warm = Terrakotta) */
const COLOR_STOPS = [[12, [66, 133, 214]], [16, [100, 165, 225]], [17, [150, 190, 220]], [18, [255, 193, 7]], [20, [255, 152, 0]], [22, [255, 112, 40]], [25, [221, 60, 40]]];
function tempColor(t) {
  const st = COLOR_STOPS;
  if (t <= st[0][0]) return `rgb(${st[0][1]})`;
  for (let i = 1; i < st.length; i++) {
    if (t <= st[i][0]) {
      const [t0, c0] = st[i - 1], [t1, c1] = st[i]; const f = (t - t0) / (t1 - t0);
      return `rgb(${c0.map((v, k) => Math.round(v + (c1[k] - v) * f)).join(",")})`;
    }
  }
  return `rgb(${st[st.length - 1][1]})`;
}

/* Wassertemperatur → Farbe (Leitungen, Speicher): kalt blau … 75 °C rot */
const WATER_STOPS = [[10, [96, 150, 214]], [25, [120, 180, 220]], [35, [240, 200, 60]], [50, [255, 150, 30]], [65, [235, 90, 40]], [80, [200, 30, 30]]];
function waterColor(t) {
  if (t == null || isNaN(t)) return "#b7bcc3";
  const st = WATER_STOPS;
  if (t <= st[0][0]) return `rgb(${st[0][1]})`;
  for (let i = 1; i < st.length; i++) {
    if (t <= st[i][0]) {
      const [t0, c0] = st[i - 1], [t1, c1] = st[i]; const f = (t - t0) / (t1 - t0);
      return `rgb(${c0.map((v, k) => Math.round(v + (c1[k] - v) * f)).join(",")})`;
    }
  }
  return `rgb(${st[st.length - 1][1]})`;
}

function nightActive(night, m) {
  if (!night || !night.enabled) return false;
  const s = pm(night.start), e = pm(night.end);
  if (s === e) return false;
  return s < e ? m >= s && m < e : m >= s || m < e;
}
function normDay(points) {
  const p = [...(points || [])].map((x) => ({ start: x.start, temp: Number(x.temp) })).sort((a, b) => pm(a.start) - pm(b.start));
  if (!p.length) return [{ start: "00:00", temp: 17 }];
  if (p[0].start !== "00:00") p.unshift({ start: "00:00", temp: p[0].temp });
  return p.filter((x, i) => i === 0 || x.start !== p[i - 1].start);
}
function daySegments(schedule, night, day) {
  const pts = normDay(schedule[day]); const vals = new Array(1440); const nights = new Array(1440).fill(false);
  pts.forEach((p, i) => { const end = i + 1 < pts.length ? pm(pts[i + 1].start) : 1440; for (let m = pm(p.start); m < end; m++) vals[m] = p.temp; });
  if (night && night.enabled) for (let m = 0; m < 1440; m++) if (nightActive(night, m) && night.temp < vals[m]) { vals[m] = Number(night.temp); nights[m] = true; }
  const segs = [];
  for (let m = 0; m < 1440; m++) {
    const last = segs[segs.length - 1];
    if (last && last.t === vals[m] && last.night === nights[m]) last.e = m + 1; else segs.push({ s: m, e: m + 1, t: vals[m], night: nights[m] });
  }
  return segs;
}

// readable text for websocket errors (they are objects like {code, message}, not Error)
const errText = (e) => (e && (e.message || (e.error && e.error.message))) || (e && e.code === 3 ? "Verbindung unterbrochen" : "") || (typeof e === "string" ? e : "Verbindung unterbrochen");

/* ----------------------------------------------------------------- styles */
/* Zeichnung Heizsystem – auch für die Dashboard-Karte (smartheat-system-card) */
const SYS_STYLE = `
.syswrap { margin-top:10px; overflow-x:auto; -webkit-overflow-scrolling:touch; }
.sysimg { width:100%; height:auto; display:block; max-height:72vh; }
@media (max-width:760px) { .sysimg { width:760px; max-width:none; max-height:none; } }
.sysimg .syslbl { font-size:15px; fill:var(--ink2); } .sysimg .sysval { font-size:21px; font-weight:600; fill:var(--ink); }
.sysimg .syssub { font-size:13px; fill:var(--ink2); } .sysimg .syssub-d { font-size:13px; fill:#4a5058; } .sysimg .sysval-d { font-size:19px; font-weight:600; fill:#2b2f33; }
.sysimg .systank { font-size:19px; font-weight:600; fill:#fff; paint-order:stroke; stroke:rgba(0,0,0,.35); stroke-width:3px; }
.sysimg .systank-s { font-size:12px; fill:#fff; paint-order:stroke; stroke:rgba(0,0,0,.35); stroke-width:3px; }
.sysimg .syslcd { font-size:26px; font-weight:600; fill:#7dfc9c; font-family:monospace; } .sysimg .syslcd-s { font-size:10px; fill:#7dfc9c; letter-spacing:2px; font-family:monospace; }
.sysimg .sysled-t { font-size:12px; fill:#3f454c; }
.sysflow { stroke-dasharray:6 14; animation:sysflow 1.1s linear infinite; }
@keyframes sysflow { to { stroke-dashoffset:-20; } }
.sysflame { animation:sysflame .9s ease-in-out infinite alternate; transform-box:fill-box; transform-origin:50% 100%; }
@keyframes sysflame { from { opacity:.85; } to { opacity:1; transform:scaleY(1.08); } }
.syspump { animation:syspump 1.2s linear infinite; transform-box:fill-box; transform-origin:center; }
@keyframes syspump { to { transform:rotate(360deg); } }
.sysled { animation:sysled 1.6s ease-in-out infinite alternate; } @keyframes sysled { from { opacity:.7; } to { opacity:1; } }
@media (prefers-reduced-motion: reduce) { .sysflow, .sysflame, .syspump, .sysled { animation:none; } }
`;
const STYLE = `
:host { display:block; min-height:100vh;
  --bg: #ffffff; --card: var(--card-background-color, #fff); --card2: var(--secondary-background-color, #f5f5f5);
  --ink: var(--primary-text-color, #212121); --ink2: var(--secondary-text-color, #727272); --line: var(--divider-color, rgba(0,0,0,.12));
  --accent: var(--primary-color, #03a9f4); --accent-ink: var(--text-primary-color, #fff);
  --heatc: var(--state-climate-heat-color, #ff8100); --coolc: var(--state-climate-cool-color, #2b9af9);
  --soft: rgba(127,127,127,.12); --sage: var(--success-color, #43a047); --sage-soft: rgba(67,160,71,.12);
  --blue: var(--info-color, #039be5); --blue-soft: rgba(3,155,229,.12);
  --warn: var(--warning-color, #ffa600); --warn-soft: rgba(255,166,0,.14); --bad: var(--error-color, #db4437); --bad-soft: rgba(219,68,55,.12);
  --shadow: var(--ha-card-box-shadow, none); --radius: var(--ha-card-border-radius, 12px);
  --s1:#257de0; --s2:#f47230; --ref:#8a8a8a; --grid: var(--divider-color, #e8e8e8);
  --font: var(--ha-font-family-body, var(--paper-font-body1_-_font-family, Roboto, Noto, sans-serif));
  --serif: var(--font); --sans: var(--font);
  background: var(--bg); color: var(--ink); font-family: var(--font); font-size:14px; -webkit-font-smoothing: antialiased; }
${SYS_STYLE}
.nav { overflow-x:auto; scrollbar-width:none; } .nav::-webkit-scrollbar { display:none; } .nav button { white-space:nowrap; }
.ovhero { display:flex; gap:18px; align-items:center; flex-wrap:wrap; color:#fff; border:none; background:linear-gradient(135deg,#2f6f9e,#4aa3d8); }
.ovhero.ovm-heat { background:linear-gradient(135deg,#d9622b,#f2a14b); } .ovhero.ovm-warn { background:linear-gradient(135deg,#b7791f,#e0b04a); }
.ovhero.ovm-bad { background:linear-gradient(135deg,#b3261e,#e35d4f); } .ovhero.ovm-ok { background:linear-gradient(135deg,#2e7d5b,#4cae7f); }
.ovh-l { flex:1; min-width:220px; } .ovh-greet { font-size:15px; opacity:.9; } .ovh-mood { font-size:26px; font-weight:600; margin:4px 0 6px; line-height:1.2; }
.ovh-meta { font-size:14px; opacity:.9; } .ovh-r { display:flex; gap:22px; } .ovh-k { font-size:12px; opacity:.85; text-transform:uppercase; letter-spacing:.5px; }
.ovh-v { font-size:30px; font-weight:600; display:flex; align-items:center; gap:4px; }
.ovgrid { display:grid; grid-template-columns:repeat(auto-fill,minmax(260px,1fr)); gap:14px; margin-top:14px; }
.ovtile { cursor:pointer; transition:transform .12s, box-shadow .12s; margin:0; } .ovtile:hover { transform:translateY(-2px); box-shadow:0 6px 18px rgba(0,0,0,.08); }
.ovtile.ovhot { box-shadow:inset 0 0 0 2px rgba(255,122,26,.45); }
.ovt-h { display:flex; align-items:center; gap:6px; font-weight:600; color:var(--ink2); font-size:14px; } .ovt-go { margin-left:auto; font-size:20px; opacity:.5; }
.ovbig { font-size:34px; font-weight:600; margin:6px 0 2px; }
.ovrooms { margin-top:10px; display:flex; flex-direction:column; gap:6px; }
.ovroom { display:grid; grid-template-columns:96px 1fr 70px; align-items:center; gap:8px; font-size:13px; }
.ovr-n { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; } .ovr-t { text-align:right; display:flex; justify-content:flex-end; align-items:center; gap:2px; }
.ovr-bar { position:relative; height:8px; border-radius:4px; background:var(--card2); } .ovr-bar i { position:absolute; left:0; top:0; bottom:0; border-radius:4px; }
.ovr-bar b { position:absolute; top:-3px; width:2px; height:14px; background:var(--ink); opacity:.6; }
.ovsys { display:flex; gap:14px; align-items:flex-end; margin-top:10px; } .ovtank { width:34px; height:86px; border-radius:17px; border:2px solid var(--line); position:relative; overflow:hidden; background:var(--card2); }
.ovtank i { position:absolute; left:0; right:0; bottom:0; }
.ovbar { height:10px; border-radius:5px; background:var(--card2); margin:8px 0 4px; overflow:hidden; } .ovbar i { display:block; height:100%; background:#c9a94e; }
.ovac { display:grid; grid-template-columns:1fr auto; gap:0 8px; padding:6px 0; border-bottom:1px solid var(--line); font-size:14px; } .ovac .sub { grid-column:1/3; }
.fpimg { width:100%; height:auto; display:block; } .fpsmall { max-height:46vh; }
@media (max-width:760px) { .fpimg { width:720px; max-width:none; } }
.fpimg .fpname { fill:var(--ink); font-weight:600; } .fpimg .fpunheated { fill:var(--ink2); font-weight:500; }
.fpimg .fptemp { fill:var(--ink); font-weight:700; } .fpimg .fpsub { fill:var(--ink2); }
.fpheat { animation:fpheat 1.8s ease-in-out infinite alternate; } @keyframes fpheat { from { opacity:.35; } to { opacity:1; } }
.fpwin { animation:fpwin 1s linear infinite; } @keyframes fpwin { to { stroke-dashoffset:-14; } }
.fpwave { animation:fpwave 1.4s ease-in-out infinite; } @keyframes fpwave { 0% { opacity:0; transform:translateY(3px); } 50% { opacity:1; } 100% { opacity:0; transform:translateY(-3px); } }
.fplegend { display:flex; flex-wrap:wrap; gap:12px; font-size:13px; color:var(--ink2); margin:0 0 10px; } .fplegend i { display:inline-block; width:14px; height:14px; border-radius:3px; margin-right:5px; vertical-align:-2px; }
.fplegend .fphatch { background:repeating-linear-gradient(45deg,var(--card2),var(--card2) 3px,var(--line) 3px,var(--line) 5px); }
.pill.on { background:var(--accent); color:var(--accent-ink); border-color:transparent; }
@media (prefers-reduced-motion: reduce) { .fpheat, .fpwin, .fpwave { animation:none; } }
.fpbar { position:sticky; top:0; z-index:3; box-shadow:0 4px 14px rgba(0,0,0,.08); }
:host(.dark) { --bg: var(--primary-background-color, #111111); --s1:#338ced; --s2:#e76624; --ref:#9c9c9c; }
* { box-sizing:border-box; }
.ic { vertical-align:-3px; flex:none; }
button { font:inherit; color:inherit; }
.top { display:flex; flex-wrap:wrap; align-items:center; gap:10px; padding:14px 20px 6px; max-width:1180px; margin:0 auto; }
.top h1 { font-weight:400; font-size:22px; margin:0; flex:1; }
.iconbtn { background:none; border:none; width:40px; height:40px; border-radius:50%; display:inline-flex; align-items:center; justify-content:center; cursor:pointer; color:var(--ink); }
.iconbtn:hover { background:var(--soft); }
.nav { display:flex; gap:4px; }
.nav button { border:none; background:none; padding:7px 14px; border-radius:999px; cursor:pointer; color:var(--ink2); }
.nav button.on { background:var(--accent); color:var(--accent-ink); }
.wrap { max-width:1180px; margin:0 auto; padding:8px 20px 90px; }
.greet { color:var(--ink2); margin:0 0 14px; }
.chips { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:18px; }
.chip { display:inline-flex; align-items:center; gap:6px; background:var(--card); border:1px solid var(--line); border-radius:999px; padding:6px 12px; font-size:14px; }
.chip b { font-weight:600; }
.notes { display:flex; flex-direction:column; gap:8px; margin-bottom:20px; }
.note { display:flex; gap:10px; align-items:flex-start; padding:12px 14px; border-radius:var(--radius); background:var(--card); border:1px solid var(--line); cursor:pointer; }
.note .ico { width:32px; height:32px; border-radius:50%; display:flex; align-items:center; justify-content:center; flex:none; }
.note.n-blue .ico { background:var(--blue-soft); color:var(--blue); } .note.n-warn .ico { background:var(--warn-soft); color:var(--warn); }
.note.n-bad .ico { background:var(--bad-soft); color:var(--bad); } .note.n-sage .ico { background:var(--sage-soft); color:var(--sage); }
.note .t { font-weight:600; } .note .d { color:var(--ink2); font-size:14px; }
.grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(330px, 1fr)); gap:16px; }
.card { background:var(--card); border-radius:var(--radius); box-shadow:var(--shadow); border:1px solid var(--line); padding:16px; }
.room { display:flex; flex-direction:column; gap:12px; cursor:pointer; transition:transform .15s, box-shadow .15s; }
.room:hover { transform:translateY(-2px); }
.room-top { display:flex; gap:14px; align-items:center; }
.room h2, .h2 { font-weight:500; font-size:17px; margin:0 0 2px; }
.say { font-size:15px; } .sub { color:var(--ink2); font-size:14px; }
.logday { margin:16px 0 6px; font-size:14px; font-weight:500; color:var(--ink2); }
.logday:first-child { margin-top:0; }
.logrow { display:flex; gap:12px; padding:10px 0; border-top:1px solid var(--line); }
.logrow.crit .logtime { color:var(--bad, #db4437); }
.logtime { width:46px; flex:none; font-variant-numeric:tabular-nums; color:var(--ink2); padding-top:1px; }
.logbody { flex:1; min-width:0; }
.logdata { display:flex; flex-wrap:wrap; gap:6px 14px; margin-top:6px; font-size:12.5px; }
.logdata i { font-style:normal; color:var(--ink2); margin-right:3px; }
.tbl { border-collapse:collapse; } .tbl th { font-weight:500; color:var(--ink2); font-size:12px; padding:4px 6px; border-bottom:1px solid var(--line); } .tbl td { padding:5px 6px; border-bottom:1px solid var(--line); font-variant-numeric:tabular-nums; }
.state-ico { display:inline-flex; align-items:center; gap:6px; }
.heat { color:var(--heatc); } .cool { color:var(--blue); } .ok { color:var(--sage); } .warnc { color:var(--warn); } .badc { color:var(--bad); }
.dial { flex:none; position:relative; }
.dial .center { position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center; }
.dial .cur { font-size:28px; font-weight:400; line-height:1; }
.dial .cur small { font-size:15px; }
.dial .tgt { font-size:12.5px; color:var(--ink2); margin-top:4px; }
.room-foot { display:flex; align-items:center; gap:8px; }
.round { width:38px; height:38px; border-radius:50%; border:1px solid var(--line); background:var(--card2); display:inline-flex; align-items:center; justify-content:center; cursor:pointer; }
.round:hover { background:var(--soft); border-color:var(--accent); }
.pill { border:1px solid var(--line); background:var(--card2); border-radius:999px; padding:6px 12px; cursor:pointer; font-size:14px; }
.pill:hover { border-color:var(--accent); }
.hum { display:inline-flex; align-items:center; gap:5px; font-size:14px; color:var(--ink2); }
.today { position:relative; height:10px; border-radius:6px; overflow:hidden; display:flex; background:var(--card2); }
.today div { height:100%; }
.night { background-image:repeating-linear-gradient(135deg, rgba(40,30,60,.28) 0 2px, transparent 2px 6px); }
.nowline { position:absolute; top:0; bottom:0; width:2px; background:var(--ink); }
.section { font-size:16px; font-weight:500; margin:26px 0 10px; }
.more { display:flex; flex-wrap:wrap; gap:10px; }
.more .card { padding:12px 16px; display:flex; align-items:center; gap:12px; border-radius:16px; }
.btn { background:var(--accent); color:var(--accent-ink); border:none; padding:9px 18px; border-radius:999px; cursor:pointer; font-weight:600; }
.btn:disabled { opacity:.45; cursor:default; }
.btn.ghost { background:none; color:var(--accent); border:1px solid var(--line); font-weight:500; }
.btn.ghost:hover { border-color:var(--accent); }
.btn.danger { background:var(--bad); color:#fff; }
.stabs { display:flex; flex-direction:column; gap:10px; position:sticky; top:0; z-index:2; background:var(--bg, var(--primary-background-color)); padding:6px 0 10px; }
.stabs .tabs button { display:inline-flex; align-items:center; gap:6px; }
@media (max-width: 700px) { .stabs .tabs { flex-wrap:nowrap; overflow-x:auto; scrollbar-width:none; padding-bottom:2px; } .stabs .tabs::-webkit-scrollbar { display:none; } .ssearch { max-width:none; } }
.ssearch { display:flex; align-items:center; gap:8px; border:1px solid var(--line); border-radius:999px; padding:6px 14px; background:var(--card); color:var(--ink2); max-width:360px; }
.ssearch input { border:0; outline:0; background:transparent; flex:1; font:inherit; color:var(--ink); padding:2px 0; }
.outlook { display:grid; grid-template-columns:repeat(auto-fill, minmax(96px, 1fr)); gap:8px; }
.outlook > div { background:var(--card2); border-radius:12px; padding:10px 12px; }
.outlook .k { font-size:12px; color:var(--ink2); } .outlook .v { font-size:20px; font-weight:500; margin:2px 0; } .outlook .sub { font-size:12px; }
.plog { display:grid; gap:2px; font-size:14px; }
.plog > div { display:grid; grid-template-columns:150px 1fr auto; gap:12px; padding:6px 0; border-bottom:1px solid var(--line); }
.plog .warnc { color:var(--warn, #f57c00); }
@media (max-width: 700px) { .plog > div { grid-template-columns:1fr; gap:0; } }
.news { border-left:4px solid var(--accent, var(--primary-color)); margin-bottom:14px; }
.news ul { margin:8px 0 0; padding-left:20px; line-height:1.55; }
.chip .x { border:0; background:transparent; cursor:pointer; color:inherit; padding:0 0 0 4px; font:inherit; }
button.chip { cursor:pointer; font:inherit; }
.tabs { display:flex; gap:6px; flex-wrap:wrap; margin:18px 0 16px; }
.tabs button { border:1px solid var(--line); background:var(--card); padding:8px 16px; border-radius:999px; cursor:pointer; color:var(--ink2); white-space:nowrap; }
.tabs button.on { background:var(--accent); color:var(--accent-ink); border-color:var(--accent); }
.hero { display:flex; gap:22px; align-items:center; flex-wrap:wrap; }
.hero .say { font-size:17px; }
.toggles { display:flex; gap:18px; margin-left:auto; flex-wrap:wrap; }
label.tg { display:inline-flex; align-items:center; gap:8px; cursor:pointer; }
.switch { position:relative; width:42px; height:24px; display:inline-block; flex:none; }
.switch input { opacity:0; width:0; height:0; }
.switch span { position:absolute; inset:0; background:var(--line); border-radius:24px; transition:.2s; cursor:pointer; }
.switch span::before { content:""; position:absolute; width:18px; height:18px; left:3px; top:3px; background:#fff; border-radius:50%; transition:.2s; box-shadow:0 1px 2px rgba(0,0,0,.2); }
.switch input:checked + span { background:var(--sage); }
.switch input:checked + span::before { transform:translateX(18px); }
.switch input:disabled + span { opacity:.5; }
.week { display:grid; grid-template-columns:30px 1fr; gap:7px 12px; align-items:center; }
.week .d { font-weight:600; cursor:pointer; color:var(--ink2); } .week .d.sel { color:var(--accent); }
.wbar { position:relative; height:28px; border-radius:9px; overflow:hidden; display:flex; cursor:pointer; background:var(--card2); }
.wbar.sel { outline:2px solid var(--accent); outline-offset:2px; }
.wbar div.s { height:100%; display:flex; align-items:center; justify-content:center; font-size:11.5px; color:#fff; text-shadow:0 0 2px rgba(0,0,0,.35); overflow:hidden; white-space:nowrap; }
.wbar div.s + div.s { box-shadow: inset 2px 0 0 var(--card); }
.ruler { position:relative; height:16px; font-size:11px; color:var(--ink2); }
.ruler span { position:absolute; transform:translateX(-50%); }
.legend { display:flex; flex-wrap:wrap; gap:14px; align-items:center; color:var(--ink2); font-size:13px; margin-top:10px; }
.grad { width:110px; height:9px; border-radius:5px; background:linear-gradient(90deg, ${[12, 16, 17, 18, 20, 22, 25].map(tempColor).join(",")}); display:inline-block; }
input[type=datetime-local] { width:200px; }
.sw { width:22px; height:9px; border-radius:4px; display:inline-block; }
.editor { margin-top:22px; padding-top:18px; border-top:1px dashed var(--line); }
.dbar { position:relative; height:66px; border-radius:12px; background:var(--card2); touch-action:none; user-select:none; }
.dbar .seg { position:absolute; top:0; bottom:0; display:flex; align-items:center; justify-content:center; color:#fff; font-size:15px; font-weight:500; text-shadow:0 0 2px rgba(0,0,0,.35); }
.dbar .seg.first { border-radius:12px 0 0 12px; } .dbar .seg.last { border-radius:0 12px 12px 0; }
.handle { position:absolute; top:-8px; bottom:-8px; width:18px; margin-left:-9px; cursor:ew-resize; z-index:2; display:flex; justify-content:center; }
.handle::after { content:""; width:5px; height:100%; border-radius:3px; background:var(--card); box-shadow:0 0 0 1.5px var(--ink); }
.handle:hover::after, .handle.drag::after { background:var(--accent); box-shadow:0 0 0 1.5px var(--accent); }
.handle .tip { position:absolute; top:-26px; font-size:12px; background:#323232; color:#fff; padding:2px 7px; border-radius:6px; white-space:nowrap; }
.pts { width:100%; border-collapse:collapse; margin-top:14px; }
.pts td { padding:7px 4px; border-bottom:1px solid var(--line); }
.dot { width:14px; height:14px; border-radius:50%; display:inline-block; }
input, select { font:inherit; color:var(--ink); background:var(--card); border:1px solid var(--line); border-radius:10px; padding:7px 10px; }
input:focus, select:focus { outline:2px solid var(--accent); outline-offset:0; border-color:transparent; }
input[type=number] { width:84px; } input[type=time] { width:112px; }
.stepper { display:inline-flex; align-items:center; gap:4px; }
.rows { display:grid; grid-template-columns:minmax(200px, 300px) 1fr; gap:14px 18px; align-items:center; }
.rows .lbl small { display:block; color:var(--ink2); font-size:13px; margin-top:2px; }
.hint { color:var(--ink2); font-size:13.5px; }
.warn { color:var(--warn); font-size:13.5px; }
.stack > * + * { margin-top:16px; }
.therm { border:1px solid var(--line); border-radius:var(--radius); padding:14px; }
.therm + .therm { margin-top:10px; }
.therm-head { display:flex; align-items:center; gap:10px; }
.therm-head .n { font-weight:600; flex:1; }
details { margin-top:10px; } summary { cursor:pointer; color:var(--ink2); font-size:14px; }
details[open] summary { margin-bottom:10px; }
.checks { display:flex; flex-wrap:wrap; gap:8px 18px; margin-top:8px; }
.badge { display:inline-flex; align-items:center; gap:5px; padding:3px 10px; border-radius:999px; font-size:13px; }
.badge.ok { background:var(--sage-soft); } .badge.warnb { background:var(--warn-soft); color:var(--warn); } .badge.badb { background:var(--bad-soft); color:var(--bad); }
.savebar { position:fixed; left:0; right:0; bottom:0; display:flex; justify-content:center; pointer-events:none; z-index:5; }
.savebar > div { pointer-events:auto; margin:0 16px 16px; background:#323232; color:#fff; border-radius:999px; padding:8px 8px 8px 18px; display:flex; gap:10px; align-items:center; box-shadow:0 6px 24px rgba(0,0,0,.25); }
.savebar .btn.ghost { color:#fff; border-color:rgba(255,255,255,.35); }
.toast { position:fixed; bottom:84px; left:50%; transform:translateX(-50%); background:#323232; color:#fff; padding:10px 18px; border-radius:12px; z-index:10; max-width:90vw; }
.big { font-size:38px; font-weight:400; line-height:1; }
.kv { display:grid; grid-template-columns:repeat(auto-fill, minmax(170px, 1fr)); gap:12px; }
.kv > div { background:var(--card2); border-radius:14px; padding:12px; }
.kv .k { color:var(--ink2); font-size:13px; } .kv .v { font-size:19px; margin-top:4px; }
.advice { display:flex; gap:12px; align-items:flex-start; border-radius:16px; padding:14px; }
.advice.blue { background:var(--blue-soft); } .advice.sage { background:var(--sage-soft); } .advice.warn { background:var(--warn-soft); } .advice.bad { background:var(--bad-soft); }
.meter { height:10px; border-radius:5px; background:linear-gradient(90deg, var(--warn) 0 25%, var(--sage) 25% 60%, var(--blue) 60% 70%, var(--bad) 70%); position:relative; margin:12px 0 4px; opacity:.85; }
.meter i { position:absolute; top:-4px; width:4px; height:18px; border-radius:2px; background:var(--ink); }
.dev { display:grid; grid-template-columns:1fr auto; gap:12px 16px; align-items:center; }
.dev .lbl small { display:block; color:var(--ink2); font-size:13px; }
.range { display:flex; gap:6px; margin-bottom:12px; }
.chart { position:relative; }
.chart svg { display:block; width:100%; overflow:visible; }
.chart .tip { position:absolute; pointer-events:none; background:var(--card); border:1px solid var(--line); box-shadow:var(--shadow); border-radius:10px; padding:8px 10px; font-size:13px; white-space:nowrap; display:none; z-index:3; }
.chart .tip b { font-weight:600; }
.clegend { display:flex; gap:16px; flex-wrap:wrap; font-size:13px; color:var(--ink2); margin:4px 0 8px; }
.clegend span { display:inline-flex; align-items:center; gap:6px; }
.empty { color:var(--ink2); font-size:14px; padding:20px 0; text-align:center; }
table.data { width:100%; border-collapse:collapse; font-size:14px; }
table.data td, table.data th { padding:6px 4px; border-bottom:1px solid var(--line); text-align:left; }
table.data td.r, table.data th.r { text-align:right; }
@media (max-width: 640px) {
  .wrap { padding:6px 12px 90px; } .top { padding:10px 12px 4px; } .top h1 { font-size:22px; }
  .nav { order:3; width:100%; } .nav button { flex:1; padding:7px 6px; }
  .rows { grid-template-columns:1fr; gap:6px 0; } .rows > .lbl { margin-top:10px; }
  .grid { grid-template-columns:1fr; } .toggles { margin-left:0; }
  .pts .until, .pts .unit { display:none; } input[type=number] { width:64px; padding:7px 6px; } input[type=time] { width:92px; padding:7px 6px; }
  .pts td { padding:6px 1px; } .pts .round, .pts .iconbtn { width:30px; height:30px; } .stepper { gap:2px; }
  .handle { width:28px; margin-left:-14px; } .wbar div.s { font-size:0; }
}`;

/* ----------------------------------------------------------------- charts */
function niceTicks(min, max, count = 4) {
  if (min === max) { min -= 1; max += 1; }
  const span = max - min; const step0 = span / count; const mag = Math.pow(10, Math.floor(Math.log10(step0)));
  const step = [1, 2, 2.5, 5, 10].map((f) => f * mag).find((s) => span / s <= count) || 10 * mag;
  const lo = Math.floor(min / step) * step; const hi = Math.ceil(max / step) * step; const ticks = [];
  for (let v = lo; v <= hi + 1e-9; v += step) ticks.push(+v.toFixed(6));
  return ticks;
}

/** series: [{name, color, dash, step, points:[[ms, value]]}] */
function lineChart(id, series, opts = {}) {
  const W = 720, H = opts.height || 220, L = 40, R = 12, T = 10, B = 26;
  const all = series.flatMap((s) => s.points);
  if (!all.length) return `<div class="empty">Noch keine Daten. Home Assistant sammelt sie ab jetzt, die ersten Werte erscheinen nach etwa einer Stunde.</div>`;
  const xs = all.map((p) => p[0]); const ys = all.map((p) => p[1]).concat(opts.refY != null ? [opts.refY] : []);
  const x0 = opts.x0 ?? Math.min(...xs), x1 = opts.x1 ?? Math.max(...xs);
  const ticks = niceTicks(Math.min(...ys), Math.max(...ys));
  const y0 = ticks[0], y1 = ticks[ticks.length - 1];
  const X = (t) => L + ((t - x0) / (x1 - x0 || 1)) * (W - L - R); const Y = (v) => T + (1 - (v - y0) / (y1 - y0 || 1)) * (H - T - B);
  const days = (x1 - x0) / 864e5;
  const xt = []; const d0 = new Date(x0);
  if (days <= 1.5) { d0.setMinutes(0, 0, 0); for (let t = d0.getTime(); t <= x1; t += 36e5) if (new Date(t).getHours() % 6 === 0 && t >= x0) xt.push([t, fm(new Date(t).getHours() * 60)]); }
  else { d0.setHours(0, 0, 0, 0); const stepD = days > 14 ? 7 : 1; for (let t = d0.getTime() + 864e5; t <= x1; t += 864e5 * stepD) xt.push([t, new Date(t).toLocaleDateString("de-DE", days > 14 ? { day: "numeric", month: "numeric" } : { weekday: "short" })]); }
  const path = (s) => {
    let d = ""; let prev = null;
    for (const [t, v] of s.points) {
      const gap = prev && t - prev[0] > (opts.gapMs || 3 * 36e5);
      if (!prev || gap) d += `M${X(t).toFixed(1)},${Y(v).toFixed(1)}`;
      else if (s.step) d += `H${X(t).toFixed(1)}V${Y(v).toFixed(1)}`;
      else d += `L${X(t).toFixed(1)},${Y(v).toFixed(1)}`;
      prev = [t, v];
    }
    return d;
  };
  return `<div class="clegend">${series.map((s) => `<span><svg width="22" height="8"><line x1="1" y1="4" x2="21" y2="4" stroke="${s.color}" stroke-width="2" ${s.dash ? 'stroke-dasharray="4 3"' : ""} stroke-linecap="round"/></svg>${esc(s.name)}</span>`).join("")}
      ${opts.refY != null ? `<span><svg width="22" height="8"><line x1="1" y1="4" x2="21" y2="4" stroke="var(--bad)" stroke-width="1.5" stroke-dasharray="2 3"/></svg>${esc(opts.refLabel || "")}</span>` : ""}</div>
    <div class="chart" data-chart="${id}">
    <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" style="height:${H}px">
      ${ticks.map((v) => `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--grid)" stroke-width="1" vector-effect="non-scaling-stroke"/>`).join("")}
      ${opts.refY != null ? `<line x1="${L}" x2="${W - R}" y1="${Y(opts.refY)}" y2="${Y(opts.refY)}" stroke="var(--bad)" stroke-width="1.5" stroke-dasharray="2 3" vector-effect="non-scaling-stroke"/>` : ""}
      ${series.map((s) => `<path d="${path(s)}" fill="none" stroke="${s.color}" stroke-width="2" ${s.dash ? 'stroke-dasharray="5 4"' : ""} stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/>`).join("")}
      <line class="xh" x1="0" x2="0" y1="${T}" y2="${H - B}" stroke="var(--ink2)" stroke-width="1" vector-effect="non-scaling-stroke" style="display:none"/>
    </svg>
    <div style="position:absolute;inset:0;pointer-events:none;font-size:11.5px;color:var(--ink2)">
      ${ticks.map((v) => `<span style="position:absolute;left:0;top:${(Y(v) / H) * 100}%;transform:translateY(-50%)">${num(v, Number.isInteger(v) ? 0 : 1)}${opts.unit || ""}</span>`).join("")}
      ${xt.map(([t, l]) => `<span style="position:absolute;left:${(X(t) / W) * 100}%;bottom:0;transform:translateX(-50%)">${l}</span>`).join("")}
    </div>
    <div class="tip"></div></div>`;
}

/** bars: [{label, value, tip}] */
function barChart(id, bars, opts = {}) {
  if (!bars.length || bars.every((b) => !b.value)) return `<div class="empty">${opts.emptyText || "Noch keine Daten für diesen Zeitraum."}</div>`;
  const W = 720, H = opts.height || 190, L = 40, R = 8, T = 10, B = 26;
  const ticks = niceTicks(0, Math.max(...bars.map((b) => b.value)));
  const y1 = ticks[ticks.length - 1]; const bw = (W - L - R) / bars.length; const gap = Math.min(10, bw * 0.3);
  const Y = (v) => T + (1 - v / y1) * (H - T - B);
  const every = Math.ceil(bars.length / 10);
  return `<div class="chart" data-chart="${id}">
    <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" style="height:${H}px">
      ${ticks.map((v) => `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--grid)" vector-effect="non-scaling-stroke"/>`).join("")}
      ${bars.map((b, i) => { const w = Math.min(bw - gap, 46); const x = L + i * bw + (bw - w) / 2; const h = Math.max(0, H - B - Y(b.value)); const r = Math.min(4, w / 2, h);
        return `<path data-i="${i}" d="M${x},${H - B}V${H - B - h + r}Q${x},${H - B - h} ${x + r},${H - B - h}H${x + w - r}Q${x + w},${H - B - h} ${x + w},${H - B - h + r}V${H - B}Z" fill="${opts.color || "var(--s2)"}"/>`; }).join("")}
    </svg>
    <div style="position:absolute;inset:0;pointer-events:none;font-size:11.5px;color:var(--ink2)">
      ${ticks.map((v) => `<span style="position:absolute;left:0;top:${(Y(v) / H) * 100}%;transform:translateY(-50%)">${num(v, 0)}${opts.unit || ""}</span>`).join("")}
      ${bars.map((b, i) => (i % every ? "" : `<span style="position:absolute;left:${((L + (i + 0.5) * bw) / W) * 100}%;bottom:0;transform:translateX(-50%)">${esc(b.label)}</span>`)).join("")}
    </div><div class="tip"></div></div>`;
}

/* ----------------------------------------------------------------- panel */
class SmartHeatPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    // while a finger is on the screen (or the page still glides) no live redraw – it would reset the scroll
    this._calmUntil = 0;
    const hold = (ms) => () => { this._calmUntil = Math.max(this._calmUntil, Date.now() + ms); };
    this.shadowRoot.addEventListener("touchstart", () => { this._calmUntil = Infinity; }, { passive: true });
    this.shadowRoot.addEventListener("touchend", () => { this._calmUntil = Date.now() + 1500; }, { passive: true });
    this.shadowRoot.addEventListener("touchcancel", () => { this._calmUntil = Date.now() + 1500; }, { passive: true });
    this.shadowRoot.addEventListener("scroll", hold(800), { passive: true, capture: true });
    this.st = { view: "overview", tab: "plan", day: DAYS[todayIdx()], planFor: "room", snap: 15, range: "7d" };
    try { this.st.stab = localStorage.getItem("smartheat-stab") || "general"; } catch (e) { this.st.stab = "general"; }
    this.config = null; this.status = { rooms: {}, house: {} }; this.candidates = []; this.draft = null; this.dirty = false;
    this.devEnts = {}; this.charts = {};
  }
  set hass(hass) {
    const first = !this._hass; this._hass = hass;
    this.classList.toggle("dark", !!(hass.themes && hass.themes.darkMode));
    if (first) this._init(); else if (this._failed) this._retry(); else this._live();
  }
  get hass() { return this._hass; }
  set narrow(v) { this._narrow = v; }

  async _init() {
    if (!this.config) this.shadowRoot.innerHTML = `<style>${STYLE}</style><div id="root"><div class="wrap"><p class="greet">SmartHeat wird geladen …</p></div></div>`;
    try {
      [this.config, this.candidates, this.status] = await Promise.all([this.ws("smartheat/config"), this.ws("smartheat/candidates"), this.ws("smartheat/status")]);
      if (!this._unsub) {
        this._unsub = await this.hass.connection.subscribeMessage((ev) => {
          if (ev.area_id) this.status.rooms[ev.area_id] = ev.status;
          if (ev.house) this.status.house = ev.house;
          clearTimeout(this._lt); this._lt = setTimeout(() => this._live(), 150);
        }, { type: "smartheat/subscribe" });
      }
      this._hookConnection();
    } catch (e) {
      // usually: the tab was in the background and the browser put the connection to sleep –
      // Home Assistant reconnects by itself, so just try again (no dead error page)
      this._failed = true;
      const root = this.shadowRoot.getElementById("root");
      if (root) root.innerHTML = `<div class="wrap"><div class="card">Verbindung zu Home Assistant wird wiederhergestellt …<p class="sub" style="margin-top:6px">${esc(errText(e))}</p></div></div>`;
      clearTimeout(this._retryT);
      this._retryDelay = Math.min(30000, (this._retryDelay || 1000) * 2);
      this._retryT = setTimeout(() => this._retry(), this._retryDelay);
      this._hookConnection();
      return;
    }
    this._failed = false; this._retryDelay = 0; clearTimeout(this._retryT);
    this.render();
    this._loadSuggestions().then(() => { if (this.st.view === "home") this._live(); });
  }
  _retry() { if (this._hass && !this._busyRetry) { this._busyRetry = true; this._init().finally(() => { this._busyRetry = false; }); } }
  // connection back (after sleep, network change or HA restart): reload, or just refresh the data
  _hookConnection() {
    const c = this._hass && this._hass.connection;
    if (!c || this._hookedConn === c) return;
    this._hookedConn = c;
    c.addEventListener("ready", () => {
      if (!this._hass) return;
      if (this._failed || !this.config) { this._retry(); return; }
      this.ws("smartheat/status").then((st) => { this.status = st; this._live(); }).catch(() => {});
    });
    if (!this._visHooked) {
      this._visHooked = true;
      document.addEventListener("visibilitychange", () => { if (!document.hidden && this._failed) this._retry(); });
    }
  }
  disconnectedCallback() { clearTimeout(this._retryT); if (this._unsub) { this._unsub(); this._unsub = null; } this._hass = null; }
  ws(type, extra = {}) { return this.hass.callWS({ type, ...extra }); }
  get isAdmin() { return !!(this.hass.user && this.hass.user.is_admin); }
  area(id) { return this.candidates.find((a) => a.area_id === id) || { name: id, climates: [], windows: [], temperature: [], humidity: [] }; }
  name(eid) { const s = this.hass.states[eid]; return (s && s.attributes.friendly_name) || eid; }
  rs(id) { return this.status.rooms[id] || null; }
  toast(msg) { const t = document.createElement("div"); t.className = "toast"; t.textContent = msg; this.shadowRoot.appendChild(t); setTimeout(() => t.remove(), 3200); }

  go(view, extra = {}) {
    if (this.dirty && !confirm("Deine Änderungen sind noch nicht gespeichert. Verwerfen?")) return;
    if (view === "room") this.st.back = this.st.view === "room" ? this.st.back : this.st.view;
    Object.assign(this.st, { view }, extra);
    if (view === "overview") this.st.ovFloor = null;          // always start with the ground floor
    if (view === "room") {
      const cfg = this.config.rooms[this.st.room];
      this.draft = cfg ? clone(cfg) : this._newRoom(this.st.room); this.dirty = !cfg; this.st.planFor = "room";
      if (!cfg) this.st.tab = "setup";
    } else { this.draft = null; this.dirty = false; }
    this.render(); window.scrollTo?.(0, 0);
    if (view === "room" && this.st.tab === "device") this._loadDevice();
    if ((view === "room" && this.st.tab === "setup") || view === "settings") this._loadHealth();
    if (view === "settings") this.ws("smartheat/notify/info").then((i) => { this.config.notify_info = i; if (this.st.view === "settings") this.render(); }).catch(() => {});
    if (view === "stats" || (view === "room" && this.st.tab === "stats")) this._loadStats();
    if (view === "messages") this._loadLog();
  }
  async _loadLog(onlyIfNew = false) {
    const before = JSON.stringify(this.notifyLog || null);
    try { const r = await this.ws("smartheat/notify/log"); this.notifyLog = r.items || []; } catch (e) { this.notifyLog = this.notifyLog || []; }
    if (this.st.view === "messages" && (!onlyIfNew || JSON.stringify(this.notifyLog) !== before)) this.render();
  }

  /* -------------------------------------------------------------- Meldungen (Protokoll) */
  _devName(d) { return String(d || "").replace(/^notify\./, "").replace(/^mobile_app_/, "").replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()); }
  _logExport(e) {
    return { smartheat: this.config.version, at: e.at, kind: e.kind, room: e.room, title: e.title, text: e.text,
      critical: e.critical, data: e.data, sent: e.sent, queued: e.queued, later: e.later, dropped: e.dropped };
  }
  _messages() {
    const all = this.notifyLog;
    if (!all) return `<div class="card">Meldungen werden geladen …</div>`;
    const f = this.st.logFilter || "all";
    const rooms = [...new Set(all.filter((e) => e.room).map((e) => e.room))].sort();
    const items = all.filter((e) => f === "all" || (f === "critical" ? e.critical : e.room === f));
    const t = (x) => new Date(x).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
    const day = (x) => { const d = new Date(x), n = new Date(); const diff = Math.round((new Date(n.toDateString()) - new Date(d.toDateString())) / 864e5);
      return diff === 0 ? "Heute" : diff === 1 ? "Gestern" : d.toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" }); };
    const labels = this.config.notify_events || {};
    let last = ""; const rows = items.map((e) => {
      const head = day(e.at) !== last ? `<h3 class="logday">${esc(last = day(e.at))}</h3>` : "";
      const who = [];
      if (e.sent?.length) who.push(`gesendet an ${e.sent.map((d) => esc(this._devName(d))).join(", ")}`);
      for (const l of e.later || []) who.push(`${esc(this._devName(l.dev))} bekam sie um ${t(l.at)} Uhr (bei Ankunft)`);
      const waiting = (e.queued || []).filter((d) => !(e.later || []).some((l) => l.dev === d) && !(e.dropped || []).some((x) => x.dev === d));
      if (waiting.length) who.push(`wartet auf Heimkehr: ${waiting.map((d) => esc(this._devName(d))).join(", ")}`);
      for (const x of e.dropped || []) who.push(`${esc(this._devName(x.dev))}: ${esc(x.why)}`);
      const data = Object.entries(e.data || {}).filter(([k, v]) => v !== null && v !== "" && typeof v !== "object");
      const open = this.st.logOpen === e.id;
      return `${head}<div class="logrow ${e.critical ? "crit" : ""}">
        <div class="logtime">${t(e.at)}</div>
        <div class="logbody">
          <div>${e.critical ? `<span class="badge badb">Kritisch</span> ` : ""}<b>${esc(e.title)}</b></div>
          <div class="sub" style="margin-top:2px">${esc(e.text)}</div>
          <div class="sub" style="margin-top:4px;font-size:12px">${esc(labels[e.kind] || e.kind)}${who.length ? ` · ${who.join(" · ")}` : ""}</div>
          ${open ? `<div class="logdata">${data.map(([k, v]) => `<span><i>${esc(k)}</i> ${esc(String(v))}</span>`).join("")}${!data.length ? `<span class="sub">keine weiteren Werte</span>` : ""}</div>` : ""}
          <div style="margin-top:6px;display:flex;gap:6px;flex-wrap:wrap">
            <button class="pill" data-act="logopen" data-id="${esc(e.id)}">${open ? "Details zu" : "Details"}</button>
            <button class="pill" data-act="logcopy" data-id="${esc(e.id)}">Für Analyse kopieren</button>
          </div>
        </div></div>`; }).join("");
    return `<div class="card">
      <p class="sub">Alle Meldungen, die SmartHeat verschickt hat (oder noch zurückhält) – auch wenn du sie am Handy gelöscht hast. Mit „Für Analyse kopieren“ kommen Text und Messwerte in die Zwischenablage. Gespeichert werden die letzten 30 Tage; zusätzlich stehen sie im Logbuch von Home Assistant.</p>
      <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:10px;align-items:center">
        <button class="pill ${f === "all" ? "on" : ""}" data-act="logfilter" data-f="all">Alle (${all.length})</button>
        <button class="pill ${f === "critical" ? "on" : ""}" data-act="logfilter" data-f="critical">Kritisch</button>
        ${rooms.map((r) => `<button class="pill ${f === r ? "on" : ""}" data-act="logfilter" data-f="${esc(r)}">${esc(r)}</button>`).join("")}
        <span style="flex:1"></span>
        ${items.length ? `<button class="pill" data-act="logcopyall">Diese ${items.length} kopieren</button>` : ""}
        ${this.isAdmin && all.length ? `<button class="pill" data-act="logclear">Protokoll leeren</button>` : ""}
      </div></div>
      <div class="card">${rows || `<p class="sub">Noch keine Meldungen${f !== "all" ? " für diese Auswahl" : ""}. Neue erscheinen hier, sobald SmartHeat etwas verschickt.</p>`}</div>`;
  }
  async _copyText(txt) {
    try { await navigator.clipboard.writeText(txt); this.toast("In die Zwischenablage kopiert – einfach im Chat einfügen."); }
    catch (e) {   // older browsers / no permission: show it to select by hand
      const ta = document.createElement("textarea"); ta.value = txt; ta.style.cssText = "position:fixed;inset:10% 5%;z-index:99;height:80%;width:90%";
      this.shadowRoot.appendChild(ta); ta.select(); ta.addEventListener("blur", () => ta.remove()); this.toast("Text markiert – jetzt kopieren.");
    }
  }
  _newRoom(areaId) {
    const a = this.area(areaId);
    return { area_id: areaId, enabled: true, mode: "auto",
      thermostats: a.climates.map((c) => ({ entity_id: c.entity_id, kind: c.kind, z2m_name: c.z2m_name, device_backup: this.config.backup_kinds.includes(c.kind), offset: 0, schedule: null })),
      window_sensors: null, temperature_sensors: null, humidity_sensors: null, window_open_delay: null, window_close_delay: null, window_action: "off",
      schedule: DEFAULT_SCHEDULE(), night_setback: { enabled: false, start: "22:00", end: "06:00", temp: 17 }, humidity_max: null };
  }
  change(fn) { fn(this.draft); this.dirty = true; this.render(); }

  /* -------------------------------------------------------------- texts */
  sentence(s) {
    const r = this._sentence(s); const b = (this.status.house || {}).boiler;
    const wants = s && b && b.found && b.online && s.hvac !== "off" && s.target != null && s.current_temperature != null
        && s.target - s.current_temperature >= 0.5 && ["schedule", "preheat", "override", "boost"].includes(s.reason);
    if (wants && (b.pump === false || b.program_off))
      r.sub = `Der Heizkreis am Kessel ist gerade aus${b.program_off ? ` (Bedienmodul: ${b.program})` : b.circuit ? ` (Heizbetrieb meist ${b.circuit.start}–${b.circuit.end} Uhr)` : ""} – bis dahin kommt keine Wärme in den Heizkörper.`;
    else if (wants && b.mode === "Absenkbetrieb")
      r.sub = `Der Heizkreis am Kessel ist im Absenkbetrieb${b.circuit ? ` (Heizbetrieb meist ${b.circuit.start}–${b.circuit.end} Uhr)` : ""} – der Heizkörper wird nur lauwarm, der Raum heizt langsam.`;
    return r;
  }
  _sentence(s) {
    if (!s) return { ico: "clock", cls: "", say: "Wird eingerichtet …", sub: "" };
    const until = s.until ? `${dayWord(s.until)}${hhmm(s.until)}` : "";
    const nextTxt = s.until && s.next_temp != null ? `Ab ${until} ${deg(s.next_temp)}` : "";
    const reached = s.current_temperature != null && s.target != null && s.current_temperature >= s.target - 0.3;
    switch (s.reason) {
      case "window": if (s.window_from && !s.window_open) return { ico: "window", cls: "cool", say: `Fenster oder Tür im Raum ${this.area(s.window_from).name} offen`, sub: "Die Räume sind offen verbunden – die Heizung macht hier auch Pause" };
        return s.window_by_drop && !s.window_open
        ? { ico: "window", cls: "cool", say: "Fenster offen? Die Temperatur fällt stark", sub: `Heizung pausiert bis ${hhmm(s.drop_until)} Uhr` }
        : { ico: "window", cls: "cool", say: "Fenster offen – die Heizung macht Pause", sub: s.window_open_since ? `Seit ${hhmm(s.window_open_since)} Uhr` : "" };
      case "room_off": return { ico: "power", cls: "", say: "Ausgeschaltet", sub: "Nur der Frostschutz ist aktiv" };
      case "disabled": return { ico: "pause", cls: "", say: "Wird nicht von SmartHeat geregelt", sub: "" };
      case "vacation": return { ico: "suitcase", cls: "cool", say: s.hvac === "off" ? "Urlaub – Heizung aus" : `Urlaub – ${deg(s.target)}`, sub: s.until ? `Bis ${until} Uhr – rechtzeitig warm zur Rückkehr` : "" };
      case "away": return { ico: "person", cls: "cool", say: `Niemand zu Hause – ${deg(s.target)}`, sub: "Heizt wieder, sobald jemand heimkommt" };
      case "ac":
      case "pv": { const u = s.ac_unit || {}; const cheap = s.reason === "ac" || u.reason === "cheaper";
        if (u.pause || u.running === false) return { ico: "pause", cls: "", say: `${u.name || "Klimaanlage"} macht Pause – Raum warm genug`, sub: `Heizkörper bleibt solange auf ${deg(s.target)}. Wird es kühler, startet die Klimaanlage wieder – reicht das nicht, heizt der Heizkörper.` };
        return { ico: cheap ? "flame" : "sun", cls: "heat", say: cheap ? `${u.name || "Klimaanlage"} heizt – günstiger als Öl` : `Sonnenstrom heizt mit der ${u.name || "Klimaanlage"}`, sub: `Heizkörper solange auf ${deg(s.target)}` }; }
      case "season_off": if (s.ac_unit && s.ac_unit.mode === "cool") return { ico: "snow", cls: "cool", say: `${s.ac_unit.name} kühlt auf ${deg(s.ac_unit.target)}`, sub: s.ac_unit.reason === "cool_pv" ? "Mit Sonnenstrom – auch wenn niemand da ist" : "Heizpause – außerhalb der Heizsaison" };
        return { ico: "pause", cls: "", say: "Heizpause – außerhalb der Heizsaison", sub: "Fenster werden ignoriert, Lüftungs- und Schimmelhinweise bleiben aktiv" };
      case "exercise": if (this.status?.house?.exercise_reason === "bleed") return { ico: "rise", cls: "heat", say: "Entlüften – Ventil ganz offen", sub: `Bis ${hhmm(this.status.house.exercise_until)} Uhr, danach wieder nach Heizplan` };
        return { ico: "rise", cls: "heat", say: "Ventilschutz läuft", sub: "Das Ventil öffnet kurz ganz und schließt dann wieder" };
      case "summer": if (s.ac_unit && s.ac_unit.mode === "cool") return { ico: "snow", cls: "cool", say: `${s.ac_unit.name} kühlt auf ${deg(s.ac_unit.target)}`, sub: "Sommerpause – die Heizung ist aus" };
        return { ico: "sun", cls: "warnc", say: "Sommerpause – draußen ist es warm genug", sub: "Heizt wieder, wenn es kühler wird" };
      case "override": if (s.override && s.override.boost) return { ico: "flame", cls: "heat", say: `Boost auf ${deg(s.target)}`, sub: `Bis ${until} Uhr, dann wieder nach Plan` };
        return { ico: "hand", cls: "heat", say: `Von Hand auf ${deg(s.target)} gestellt`, sub: s.until ? `Bis ${until} Uhr, dann wieder nach Plan` : "Bleibt so, bis du zum Plan zurückkehrst" };
      case "preheat": return { ico: "rise", cls: "heat", say: `Heizt schon vor auf ${deg(s.target)}`, sub: `Damit es ${dayWord(s.until)}um ${hhmm(s.until)} Uhr warm ist` };
      case "night": return { ico: "moon", cls: "cool", say: `Nachtruhe bei ${deg(s.target)}`, sub: nextTxt };
      default:
        if (s.overshoot && s.overshoot.braking && s.current_temperature != null && s.current_temperature < s.target) return { ico: "leaf", cls: "ok", say: `Fast warm – Ventil schon zu`, sub: `Der Heizkörper heizt noch nach und bringt den Raum auf ${deg(s.target)}` };
        if (s.ac_unit && s.ac_unit.reason === "support" && !reached) return { ico: "flame", cls: "heat", say: `Heizt auf ${deg(s.target)} – ${s.ac_unit.name} hilft mit`, sub: "Die Heizkörper allein schaffen es gerade nicht schnell genug" };
        if (s.heating && !reached) return { ico: "flame", cls: "heat", say: `Heizt auf ${deg(s.target)}`, sub: nextTxt };
        if (s.sensor_gap && !reached) return { ico: "alert", cls: "warn", say: `Thermostat heizt nicht – misst ${deg(s.sensor_gap.trv)} am Heizkörper`, sub: `Im Raum sind es ${deg(s.sensor_gap.room)}. ${s.sensor_gap.external_active ? "Die Raumtemperatur wird schon gesendet – das Thermostat übernimmt sie gerade nicht." : "Lösung: die Raumtemperatur an das Thermostat senden."}` };
        return { ico: "leaf", cls: "ok", say: reached ? `Angenehm – ${deg(s.target)} gewünscht` : `Ziel ${deg(s.target)}`, sub: nextTxt };
    }
  }
  greeting() { const h = new Date().getHours(); return h < 11 ? "Guten Morgen" : h < 18 ? "Guten Tag" : "Guten Abend"; }

  dial(s, size = 112) {
    const lo = 10, hi = 28, r = size / 2 - 9, c = size / 2, a0 = 135, sweep = 270;
    const ang = (t) => a0 + (Math.min(hi, Math.max(lo, t)) - lo) / (hi - lo) * sweep;
    const pt = (a) => [c + r * Math.cos((a * Math.PI) / 180), c + r * Math.sin((a * Math.PI) / 180)];
    const arc = (a1, a2) => { const [x1, y1] = pt(a1), [x2, y2] = pt(a2); return `M${x1},${y1}A${r},${r} 0 ${a2 - a1 > 180 ? 1 : 0} 1 ${x2},${y2}`; };
    const cur = s && s.current_temperature, tgt = s && s.hvac !== "off" ? s.target : null;
    const col = !s ? "var(--line)" : s.reason === "window" || s.reason === "night" ? "var(--blue)" : s.heating ? "var(--heatc)" : "var(--sage)";
    let tdot = "";
    if (tgt != null) { const [x, y] = pt(ang(tgt)); tdot = `<circle cx="${x}" cy="${y}" r="6" fill="var(--card)" stroke="var(--ink)" stroke-width="2"/>`; }
    return `<div class="dial" style="width:${size}px;height:${size}px"><svg width="${size}" height="${size}">
        <path d="${arc(a0, a0 + sweep)}" fill="none" stroke="var(--card2)" stroke-width="10" stroke-linecap="round"/>
        ${cur != null ? `<path d="${arc(a0, Math.max(a0 + 1, ang(cur)))}" fill="none" stroke="${col}" stroke-width="10" stroke-linecap="round"/>` : ""}
        ${tdot}</svg>
      <div class="center"><div class="cur">${cur != null ? num(cur) : "–"}<small>°</small></div>
      <div class="tgt">${s && s.hvac === "off" ? "aus" : tgt != null ? `Ziel ${num(tgt)}°` : ""}</div></div></div>`;
  }

  /* -------------------------------------------------------------- render */
  render() {
    if (!this.config) return;
    const root = this.shadowRoot.getElementById("root");
    const v = this.st.view; let title = "Heizung", body = "";
    if (v === "overview") { title = "SmartHeat"; body = this._overview(); }
    else if (v === "home") { title = "Räume"; body = this._home(); }
    else if (v === "plan") { title = "Grundriss"; body = this._planPage(); }
    else if (v === "stats") { title = "Statistik"; body = this._houseStats(); }
    else if (v === "energy") { title = "Energie"; body = this._energy(); }
    else if (v === "system") { title = "Heizsystem"; body = this._system(); }
    else if (v === "messages") { title = "Meldungen"; body = this._messages(); }
    else if (v === "settings") { title = "Einstellungen"; body = this._settings(); }
    else { title = this.area(this.st.room).name; body = this._room(); }
    root.innerHTML = `
      <div class="top">
        ${v === "room" ? `<button class="iconbtn" data-act="back" title="Zurück">${icon("back", 22)}</button>` : `<button class="iconbtn" data-act="menu" title="Menü">${icon("menu", 22)}</button>`}
        <h1>${esc(title)}</h1>
        ${v !== "room" ? `<div class="nav">
          <button class="${v === "overview" ? "on" : ""}" data-act="nav" data-view="overview">Übersicht</button>
          <button class="${v === "home" ? "on" : ""}" data-act="nav" data-view="home">Räume</button>
          <button class="${v === "plan" ? "on" : ""}" data-act="nav" data-view="plan">Grundriss</button>
          <button class="${v === "stats" ? "on" : ""}" data-act="nav" data-view="stats">Statistik</button>
          <button class="${v === "system" ? "on" : ""}" data-act="nav" data-view="system">Heizsystem</button>
          <button class="${v === "energy" ? "on" : ""}" data-act="nav" data-view="energy">Energie</button>
          <button class="${v === "messages" ? "on" : ""}" data-act="nav" data-view="messages">Meldungen</button>
          ${this.isAdmin ? `<button class="${v === "settings" ? "on" : ""}" data-act="nav" data-view="settings">Einstellungen</button>` : ""}</div>` : ""}
      </div>
      <div class="wrap">${body}</div>
      ${v === "room" && this.isAdmin && this.dirty ? `<div class="savebar"><div>
        <span>${this.config.rooms[this.st.room] ? "Änderungen noch nicht gespeichert" : "Raum ist noch nicht eingerichtet"}</span>
        ${this.config.rooms[this.st.room] ? `<button class="btn ghost" data-act="reset">Verwerfen</button>` : ""}
        <button class="btn" data-act="save">${this.config.rooms[this.st.room] ? "Speichern" : "Raum einrichten"}</button></div></div>` : ""}`;
    this._bind(root);
    this._bindCharts(root);
    if (v === "plan" && this.st.fpEdit) this._fpBindDrag(root);
  }

  /* Replace a live block, keeping the sideways scroll of wide drawings (phone) */
  _swap(g, html) {
    const pos = [...g.querySelectorAll(".syswrap, .stabs .tabs")].map((el) => el.scrollLeft);
    g.innerHTML = html;
    this._bind(g);
    g.querySelectorAll(".syswrap, .stabs .tabs").forEach((el, i) => { if (pos[i]) el.scrollLeft = pos[i]; });
  }

  _live() {
    if (!this.config) return;
    if (Date.now() < this._calmUntil) {             // finger on the screen: catch up shortly after
      clearTimeout(this._calmTimer);
      this._calmTimer = setTimeout(() => this._live(), Math.min(2000, Math.max(300, this._calmUntil - Date.now() + 50)));
      return;
    }
    const root = this.shadowRoot.getElementById("root");
    const act = this.shadowRoot.activeElement;
    if (this.st.view === "messages") { clearTimeout(this._logT); this._logT = setTimeout(() => this._loadLog(true), 1500); return; }
    if (this.st.view === "home") {
      const g = root.querySelector("#home-live");
      if (g && !(act && g.contains(act))) this._swap(g, this._homeLive());
    } else if (["overview", "plan", "system"].includes(this.st.view)) {
      const id = { overview: "#ov-live", plan: "#plan-live", system: "#sys-live" }[this.st.view];
      const g = root.querySelector(id);
      const fn = { overview: () => this._overviewLive(), plan: () => this._planLive(), system: () => this._systemLive() }[this.st.view];
      const typing = act && g && g.contains(act) && ["INPUT", "SELECT", "TEXTAREA"].includes(act.tagName);
      if (g && !typing && !(this.st.view === "plan" && this.st.fpEdit)) this._swap(g, fn());
    } else if (this.st.view === "room") {
      const h = root.querySelector("#room-live");
      if (h && !(act && h.contains(act))) { h.innerHTML = this._roomHero(); this._bind(h); }
      const c = root.querySelector("#climate-live");
      if (c) c.innerHTML = this._climateLive();
    }
  }

  _bind(root) {
    const stabs = root.querySelector(".stabs .tabs"); const onTab = stabs && stabs.querySelector("button.on");
    if (onTab && stabs.scrollWidth > stabs.clientWidth) stabs.scrollLeft = onTab.offsetLeft - stabs.offsetLeft - (stabs.clientWidth - onTab.clientWidth) / 2;
    root.querySelectorAll("[data-act]").forEach((el) => {
      const ev = el.dataset.act === "sq" ? "input" : el.tagName === "INPUT" || el.tagName === "SELECT" ? "change" : "click";
      el.addEventListener(ev, (e) => { e.stopPropagation(); this._action(el.dataset.act, el, e); });
    });
    root.querySelectorAll("[data-drag]").forEach((el) => el.addEventListener("pointerdown", (e) => this._dragStart(e, el)));
    const dbar = root.querySelector(".dbar");
    if (dbar) dbar.addEventListener("dblclick", (e) => this._addPointAt(e, dbar));
  }

  /* -------------------------------------------------------------- home */
  _home() {
    return `<div id="home-live">${this._homeLive()}</div>`;
  }

  _roomsSettings() {
    const configured = Object.keys(this.config.rooms);
    const unconf = this.candidates.filter((a) => a.area_id && !configured.includes(a.area_id));
    const withTherm = unconf.filter((a) => a.climates.length); const without = unconf.filter((a) => !a.climates.length);
    const row = (a, btn) => `<div class="therm" style="display:flex;align-items:center;gap:12px">${icon("home")}<div style="flex:1"><div>${esc(a.name)}</div>
        <div class="sub">${a.climates.length ? `${a.climates.length} Thermostat${a.climates.length > 1 ? "e" : ""}` : "kein Thermostat"}${a.windows.length ? ` · ${a.windows.length} Fenster/Tür` : ""}</div></div>${btn}</div>`;
    return `<div class="card"><span class="h2">Räume</span>
      <p class="hint">Räume aus Home Assistant, die SmartHeat regelt. Darunter Vorschläge für weitere Räume.</p>
      ${configured.map((id) => row(this.area(id), `<button class="btn ghost" data-act="open" data-room="${esc(id)}" data-tab="setup">Öffnen</button>`)).join("") || `<p class="sub">Noch kein Raum eingerichtet.</p>`}
      ${withTherm.length ? `<div class="section" style="margin-top:18px">Vorschläge – Räume mit Thermostat</div>${withTherm.map((a) => row(a, `<button class="btn" data-act="open" data-room="${esc(a.area_id)}">Einrichten</button>`)).join("")}` : ""}
      ${without.length ? `<details><summary>Räume ohne Thermostat (${without.length})</summary>${without.map((a) => row(a, `<button class="btn ghost" data-act="open" data-room="${esc(a.area_id)}">Trotzdem einrichten</button>`)).join("")}</details>` : ""}
    </div>`;
  }

  _acSettings() {
    const s = this.config.settings; const h = this.status.house || {}; const acs = h.ac || {};
    const units = s.ac_units || [];
    const rooms = Object.keys(this.config.rooms).sort((a, b) => this.area(a).name.localeCompare(this.area(b).name, "de"));
    const floors = (h.floors || []).filter((f) => f.floor_id);
    const climates = Object.keys(this.hass.states).filter((e) => e.startsWith("climate.") && ((this.hass.states[e].attributes.hvac_modes || []).includes("cool") || (this.hass.states[e].attributes.hvac_modes || []).includes("fan_only"))).sort();
    const n = (k, label, help, unit, attrs = "") => `<span class="lbl">${label}${help ? `<small>${help}</small>` : ""}</span><span><input type="number" data-act="gset" data-k="${k}" value="${s[k] ?? ""}" ${attrs}> ${unit}</span>`;
    const sw = (k, label, help) => `<span class="lbl">${label}<small>${help}</small></span><label class="switch"><input type="checkbox" data-act="gset" data-k="${k}" ${s[k] !== false ? "checked" : ""}><span></span></label>`;
    const status = (u) => { const x = (acs.units || []).find((y) => y.id === u.id); if (!x) return "";
      const what = { pv: "heizt mit Sonnenstrom", cheaper: "heizt – günstiger als Öl", support: "hilft den Heizkörpern", cool: "kühlt", cool_pv: "kühlt mit Sonnenstrom",
        manual: `wurde von Hand verstellt – SmartHeat hält sich bis ${x.hands_off ? new Date(x.hands_off).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" }) + " Uhr" : "später"} raus`,
        foreign: "läuft, aber nicht von SmartHeat gestartet – bleibt unangetastet" }[x.reason];
      const parts = [];
      if (x.avg != null) parts.push(`Räume im Schnitt ${deg(x.avg)}${x.avg_target != null ? `, Ziel ${deg(x.avg_target)}` : ""}`);
      parts.push(what ? `<b>${what}</b>` : x.wood ? "Holzofen heizt – die Klimaanlage bleibt aus (Holz ist günstiger)" : x.quiet ? `Nachtruhe – heizt frühestens ab ${x.heat_from || "morgen früh"} Uhr wieder` : x.waiting ? "kurze Pause nach dem letzten Lauf" : "aus – gerade nicht nötig");
      if (x.finishing) parts.push("läuft noch bis zur Mindestlaufzeit");
      if (x.setpoint != null && ["pv", "cheaper", "support", "cool", "cool_pv"].includes(x.reason)) parts.push(`an der Anlage ${deg(x.setpoint)} eingestellt${x.ac_current != null ? ` (ihr eigener Fühler misst ${deg(x.ac_current)})` : ""}`);
      if (x.window) parts.push("Fenster offen");
      if (x.power_now != null && x.power_now > 0) parts.push(`zieht gerade ${Math.round(x.power_now)} W`);
      if (x.today_measured && x.today_measured.total > 0) parts.push(`heute ${num(x.today_measured.total)} kWh Strom${x.today_measured.cost != null ? ` (${euro(x.today_measured.cost)})` : ""}`);
      if (x.error) parts.push(esc(x.error));
      return `<p class="sub" style="margin:8px 0 0">${parts.join(" · ")}</p>`; };
    const unitCard = (u, i) => `<div class="therm" style="padding:14px 0;border-bottom:1px solid var(--line)">
      <div class="rows">
        <span class="lbl">Gerät</span><select data-act="acu" data-i="${i}" data-k="entity">${climates.map((e) => `<option value="${esc(e)}" ${u.entity === e ? "selected" : ""}>${esc(this.name(e))}</option>`).join("")}${climates.includes(u.entity) ? "" : `<option selected value="${esc(u.entity)}">${esc(u.entity)}</option>`}</select>
        <span class="lbl">Name</span><input type="text" data-act="acu" data-i="${i}" data-k="name" value="${esc(u.name || "")}" placeholder="z. B. Klima Erdgeschoss">
        <span class="lbl">Räume<small>SmartHeat nimmt den Durchschnitt dieser Räume.${floors.length ? " Schnell wählen:" : ""} ${floors.map((f) => `<button class="pill" data-act="acufloor" data-i="${i}" data-floor="${esc(f.floor_id)}">${esc(f.name)}</button>`).join(" ")}</small></span>
        <span class="checks" style="margin:0">${rooms.map((r) => `<label class="tg"><input type="checkbox" data-act="acuroom" data-i="${i}" data-r="${esc(r)}" ${(u.rooms || []).includes(r) ? "checked" : ""}> ${esc(this.area(r).name)}</label>`).join("")}</span>
        <span class="lbl">Heizen<small>Wann die Klimaanlage in der Heizsaison mitheizt (Sonnenstrom extra unten).</small></span>
        <select data-act="acu" data-i="${i}" data-k="heat_mode">
          <option value="off" ${u.heat_mode === "off" ? "selected" : ""}>nur mit Sonnenstrom</option>
          <option value="support" ${u.heat_mode === "support" || !u.heat_mode ? "selected" : ""}>mithelfen, wenn die Heizkörper es nicht schaffen</option>
          <option value="cheaper" ${u.heat_mode === "cheaper" ? "selected" : ""}>heizen, wenn günstiger als Öl – sonst mithelfen</option></select>
        <span class="lbl">Kühlen<small>Außerhalb der Heizsaison, wenn es zu warm wird</small></span><label class="switch"><input type="checkbox" data-act="acu" data-i="${i}" data-k="cool" ${u.cool !== false ? "checked" : ""}><span></span></label>
        <span class="lbl">Sonnenstrom nutzen<small>Bei Überschuss heizen bzw. vorkühlen</small></span><label class="switch"><input type="checkbox" data-act="acu" data-i="${i}" data-k="pv" ${u.pv !== false ? "checked" : ""}><span></span></label>
        ${(() => { const x = (acs.units || []).find((y) => y.id === u.id) || {};
          const sens = (units) => Object.keys(this.hass.states).filter((e) => e.startsWith("sensor.") && units.includes(this.hass.states[e].attributes.unit_of_measurement)).sort();
          const sel = (k, units, found) => `<select data-act="acu" data-i="${i}" data-k="${k}"><option value="" ${!u[k] ? "selected" : ""}>automatisch${found && !u[k] ? ` (${esc(this.name(found))})` : ""}</option><option value="none" ${u[k] === "none" ? "selected" : ""}>keiner – nur Schätzwert</option>${sens(units).map((e) => `<option value="${esc(e)}" ${u[k] === e ? "selected" : ""}>${esc(this.name(e))}</option>`).join("")}</select>`;
          const learned = x.power_learned != null ? `Gemessen: Ø ${Math.round(x.power_learned)} W beim Heizen – wird statt des Werts hier verwendet`
            : x.power_entity_used ? `Wird gerade gemessen (${x.power_samples || 0} von 20 Minuten Heizbetrieb) – bis dahin gilt dieser Wert` : "Schätzwert – kein Leistungssensor am Gerät gefunden";
          return `<span class="lbl">Leistung beim Heizen<small>${learned}</small></span><span><input type="number" min="200" max="5000" step="50" data-act="acu" data-i="${i}" data-k="power" value="${u.power || 900}"> W</span>
            <span class="lbl">Leistungssensor<small>Aktuelle Leistung in W (Midea: „Echtzeit-Leistung“)</small></span>${sel("power_entity", ["W", "kW"], x.power_entity_used)}
            <span class="lbl">Stromzähler<small>Verbrauch in kWh (Midea: „Gesamtenergieverbrauch“)</small></span>${sel("energy_entity", ["kWh", "Wh"], x.energy_entity_used)}`; })()}
        <span class="lbl">Zuschlag zum Sollwert<small>Der Fühler der Klimaanlage hängt oben unter der Decke und misst mehr als im Raum. Leer = SmartHeat misst den Unterschied beim Einschalten selbst. Nur beim Heizen.</small></span><span><input type="number" min="0" max="6" step="1" data-act="acu" data-i="${i}" data-k="offset" value="${u.offset ?? ""}" placeholder="auto"> °C</span>
        <span class="lbl">Signalton nach dem Einschalten ausschalten<small>${(() => { const x = (acs.units || []).find((y) => y.id === u.id); return x && x.beep_entity ? `Schalter gefunden: ${esc(this.name(x.beep_entity))}` : "Kein Signalton-Schalter am Gerät gefunden"; })()}</small></span><label class="switch"><input type="checkbox" data-act="acu" data-i="${i}" data-k="beep" ${u.beep !== false ? "checked" : ""}><span></span></label>
      </div>${status(u)}
      <div style="text-align:right;margin-top:8px"><button class="btn ghost" data-act="acudel" data-i="${i}">Entfernen</button></div></div>`;
    const c = acs.costs || {};
    return `<div class="card"><span class="h2">Klimaanlagen</span>
      <p class="hint">Eine Klimaanlage für mehrere Räume (z. B. ein Stockwerk): SmartHeat nimmt den Durchschnitt dieser Räume. Im Winter heizt sie mit – bei Sonnenstrom, wenn sie günstiger als Öl ist, oder wenn die Heizkörper es nicht schaffen. Im Sommer (Heizsaison aus) kühlt sie. SmartHeat schaltet nur ein, wenn die Räume die Wärme wirklich brauchen, lässt die Anlage dann mindestens ${s.ac_min_run} Minuten laufen und schickt währenddessen fast keine Befehle (jeder Befehl piepst). Bedient jemand die Anlage selbst, hält sich SmartHeat 3 Stunden raus.</p>
      ${units.map(unitCard).join("") || `<p class="sub">Noch keine Klimaanlage eingetragen.</p>`}
      <button class="btn" style="margin-top:12px" data-act="acuadd" ${climates.length ? "" : "disabled"}>Klimaanlage hinzufügen</button>${climates.length ? "" : `<span class="sub" style="margin-left:8px">Kein Gerät mit Kühlbetrieb gefunden.</span>`}
    </div>
    ${units.length ? `<div class="card"><span class="h2">Heizen mit der Klimaanlage</span>
      ${c.oil != null && c.ac != null ? `<p class="sub">Gerade (${h.outdoor_temp != null ? deg(h.outdoor_temp) + " draußen" : "ohne Außentemperatur"}): Wärme aus Öl ≈ <b>${num(c.oil * 100)} ct/kWh</b>, aus der Klimaanlage ≈ <b>${num(c.ac * 100)} ct/kWh</b> → ${c.cheaper ? "<b>Klimaanlage günstiger</b>" : "Öl günstiger oder gleich"}.</p>` : ""}
      ${(() => { const ds = (acs.days || []).filter((d) => d.measured).slice(-7).reverse(); if (!ds.length) return "";
        const v = (x) => (x ? num(x) : "–");
        return `<p class="sub">Gemessener Stromverbrauch der Klimaanlagen (aus den Geräten):</p><table class="data"><tr><th>Tag</th><th class="r">Heizen</th><th class="r">mit Sonne</th><th class="r">Kühlen</th><th class="r">von Hand</th><th class="r">Bereitschaft</th><th class="r">Summe</th><th class="r">Kosten</th></tr>${ds.map((d) => { const m = d.measured;
          return `<tr><td>${new Date(d.date).toLocaleDateString("de-DE", { weekday: "short", day: "2-digit", month: "2-digit" })}</td><td class="r">${v(m.heat)}</td><td class="r">${v(m.heat_pv)}</td><td class="r">${v(m.cool)}</td><td class="r">${v(m.other)}</td><td class="r">${v(m.standby)}</td><td class="r"><b>${num(m.total)} kWh</b></td><td class="r">${m.cost != null ? euro(m.cost) : "–"}</td></tr>`; }).join("")}</table>
          <p class="hint">„von Hand“: Anlage lief, aber nicht von SmartHeat gestartet. Sonnenstrom-Anteil ist im Strompreis nicht abgezogen.</p>`; })()}
      <div class="rows">
        ${n("ac_support_gap", "Mithelfen, wenn die Räume so weit unter dem Ziel sind", "Im Schnitt", "°C", 'step="0.5" min="0.5" max="5"')}
        ${n("ac_support_minutes", "… und das so lange", "", "Minuten", 'min="0" max="180" step="5"')}
        ${n("ac_min_run", "Mindestlaufzeit", "Einmal eingeschaltet, läuft die Anlage so lange (außer bei offenem Fenster)", "Minuten", 'min="10" max="120" step="5"')}
        ${n("ac_min_pause", "Mindestpause", "Danach frühestens wieder einschalten", "Minuten", 'min="5" max="120" step="5"')}
        <span class="lbl">Heizzeiten der Klimaanlage<small>Außerhalb dieser Zeiten (Schlafen) heizt die Klimaanlage nicht – am Ende schaltet SmartHeat sie aus, dann übernehmen die Heizkörper. Ferien- und Feiertage nutzen die Zeiten ihres Profiltags. Kühlen im Sommer ist davon nicht betroffen.</small></span>
        <span class="checks" style="margin:0;display:grid;grid-template-columns:auto auto;gap:6px 12px;align-items:center">${["mon", "tue", "wed", "thu", "fri", "sat", "sun"].map((d, i) => { const w = (s.ac_heat_times || {})[d] || { from: "07:30", until: "21:00" };
          return `<span>${["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"][i]}</span><span><input type="time" data-act="acht" data-day="${d}" data-k="from" value="${w.from}"> – <input type="time" data-act="acht" data-day="${d}" data-k="until" value="${w.until}"></span>`; }).join("")}
          <span></span><span><button class="pill" data-act="achtcopy">Montag für Mo–Fr übernehmen</button></span></span>
        ${sw("ac_wood_block", "Aus, solange der Holzofen heizt", "Die Wärme vom Holzofen kostet nichts – die Klimaanlagen heizen dann nicht dazu (auch nicht mit Sonnenstrom). Kühlen bleibt erlaubt.")}
        ${n("ac_min_outdoor", "Nicht heizen unter", "Darunter arbeitet die Klimaanlage kaum noch wirtschaftlich", "°C draußen", 'step="1" min="-25" max="10"')}
        ${n("power_price", "Strompreis", "", "€/kWh", 'step="0.01" min="0" max="2"')}
        <span class="lbl">Strompreis aus Sensor<small>Optional, z. B. bei dynamischem Tarif</small></span><select data-act="gset" data-k="power_price_entity"><option value="">keiner</option>${Object.keys(this.hass.states).filter((e) => e.startsWith("sensor.")).sort().map((e) => `<option value="${esc(e)}" ${s.power_price_entity === e ? "selected" : ""}>${esc(this.name(e))}</option>`).join("")}</select>
        ${n("ac_cop7", "Effizienz der Klimaanlage bei +7 °C (COP)", "Steht im Datenblatt (SCOP/COP), sonst 3,2 lassen. Bei Kälte rechnet SmartHeat weniger.", "", 'step="0.1" min="1.5" max="6"')}
        ${n("boiler_efficiency", "Wirkungsgrad des Ölkessels", "0,85 für einen älteren Kessel", "", 'step="0.01" min="0.5" max="1.05"')}
      </div></div>
    <div class="card"><span class="h2">Kühlen</span>
      <p class="hint">Nur wenn die Heizsaison aus ist (Schalter oder Sommerpause).</p>
      <div class="rows">
        ${sw("ac_cool_enabled", "Mit den Klimaanlagen kühlen", "")}
        ${n("ac_cool_start", "Kühlen ab", "Durchschnitt der Räume", "°C", 'step="0.5" min="20" max="32"')}
        ${n("ac_cool_target", "Kühlen auf", "", "°C", 'step="0.5" min="18" max="30"')}
        ${sw("ac_cool_pv", "Mit Sonnenstrom vorkühlen", "Auch wenn niemand zu Hause ist")}
        ${sw("ac_cool_night", "Nachts kühlen (22–6 Uhr)", "Ausschalten, wenn die Anlage im Schlafzimmer stört")}
      </div></div>` : ""}`;
  }

  async _saveUnits(units) {
    this.config.settings = await this.ws("smartheat/settings/save", { settings: { ac_units: units } });
    this.render();
  }

  _linksSettings() {
    const links = this.config.settings.room_links || [];
    const rooms = Object.keys(this.config.rooms).sort((a, b) => this.area(a).name.localeCompare(this.area(b).name, "de"));
    if (rooms.length < 2) return "";
    const opt = (sel) => rooms.map((id) => `<option value="${esc(id)}" ${sel === id ? "selected" : ""}>${esc(this.area(id).name)}</option>`).join("");
    const kindSel = (k, i) => `<select data-act="linkset" data-i="${i}" data-k="kind"><option value="open" ${k === "open" ? "selected" : ""}>offen, ohne Tür</option><option value="stairs" ${k === "stairs" ? "selected" : ""}>über eine offene Stiege</option></select>`;
    const nl = this.st.newLink || {};
    return `<div class="card"><span class="h2">Verbundene Räume</span>
      <p class="hint">Räume ohne Tür dazwischen teilen sich die Luft. Ist dort ein Fenster oder die Haustür offen, macht SmartHeat auch in den verbundenen Räumen Pause – und warnt, wenn ihre Temperaturen weit auseinanderliegen, weil die Thermostate sonst gegeneinander arbeiten. Bei einer offenen Stiege steigt die Wärme nach oben – das obere Thermostat schließt dann von selbst; offene Fenster werden dort standardmäßig nicht geteilt.</p>
      ${links.length ? `<table class="data"><tr><th>Raum</th><th>Raum</th><th>Verbindung</th><th>Fenster/Türen teilen</th><th></th></tr>
        ${links.map((l, i) => `<tr><td>${esc(this.area(l.a).name)}</td><td>${esc(this.area(l.b).name)}</td><td>${kindSel(l.kind, i)}</td>
          <td><label class="switch"><input type="checkbox" data-act="linkset" data-i="${i}" data-k="share_windows" ${l.share_windows ? "checked" : ""}><span></span></label></td>
          <td class="r"><button class="btn ghost" data-act="linkdel" data-i="${i}">Entfernen</button></td></tr>`).join("")}</table>` : `<p class="sub">Noch keine Verbindungen.</p>`}
      <div class="row-add" style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:12px">
        <select data-act="linknew" data-k="a"><option value="">Raum wählen …</option>${opt(nl.a)}</select>
        <span class="sub">ist verbunden mit</span>
        <select data-act="linknew" data-k="b"><option value="">Raum wählen …</option>${opt(nl.b)}</select>
        <select data-act="linknew" data-k="kind"><option value="open" ${nl.kind !== "stairs" ? "selected" : ""}>offen, ohne Tür</option><option value="stairs" ${nl.kind === "stairs" ? "selected" : ""}>über eine offene Stiege</option></select>
        <button class="btn" data-act="linkadd" ${nl.a && nl.b && nl.a !== nl.b ? "" : "disabled"}>Hinzufügen</button>
      </div></div>`;
  }

  async _saveLinks(links) {
    this.config.settings = await this.ws("smartheat/settings/save", { settings: { room_links: links } });
    this.render();
  }

  _homeLive() {
    const h = this.status.house || {}; const ids = Object.keys(this.config.rooms);
    const chips = [];
    if (h.outdoor_temp != null) chips.push(`<span class="chip">${icon(h.outdoor_temp > 15 ? "sun" : "leaf")} Draußen <b>${deg(h.outdoor_temp)}</b>${h.outdoor_humidity != null ? ` · ${Math.round(h.outdoor_humidity)} %` : ""}</span>`);
    if (h.avg_temperature != null) chips.push(`<span class="chip">${icon("home")} Drinnen im Schnitt <b>${deg(h.avg_temperature)}</b></span>`);
    chips.push(`<span class="chip">${icon("flame")} ${h.rooms_heating ? `<b>${h.rooms_heating}</b> ${h.rooms_heating === 1 ? "Raum heizt" : "Räume heizen"}` : "Gerade heizt kein Raum"}</span>`);
    if (h.presence === "away") chips.push(`<span class="chip">${icon("person")} Niemand zu Hause – abgesenkt</span>`);
    else if (h.presence === "returning" && h.returning) chips.push(`<span class="chip heat">${icon("car")} ${esc(h.returning.name)} kommt heim${h.returning.eta ? ` (ca. ${h.returning.eta} min)` : ""}</span>`);
    else if (h.presence === "home" && h.persons) { const home = h.persons.filter((p) => p.home).map((p) => p.name); if (home.length) chips.push(`<span class="chip">${icon("person")} Zu Hause: ${esc(home.join(", "))}</span>`); }
    for (const u of ((h.ac || {}).units || [])) {
      if (!["pv", "cheaper", "support", "cool", "cool_pv"].includes(u.reason)) continue;
      const w = { pv: "heizt mit Sonnenstrom", cheaper: "heizt (günstiger als Öl)", support: "hilft beim Heizen", cool: "kühlt", cool_pv: "kühlt mit Sonnenstrom" }[u.reason];
      chips.push(`<span class="chip ${u.mode === "cool" ? "cool" : "heat"}">${icon(u.mode === "cool" ? "snow" : "ac")} ${esc(u.name)} ${w}${u.target != null ? ` · ${deg(u.target)}` : ""}</span>`);
    }
    if (this.config.settings.presence_enabled) {
      if (h.guest_until) chips.push(`<span class="chip heat">${icon("person")} Gäste da${h.guest_until !== "helper" ? ` bis ${new Date(h.guest_until).toLocaleString("de-DE", { weekday: "short", hour: "2-digit", minute: "2-digit" })}` : ""}${h.guest_until !== "helper" ? ` <button class="x" data-act="guest" data-h="0" title="Gäste-Modus beenden">✕</button>` : ""}</span>`);
      else chips.push(`<button class="chip" data-act="guest" data-h="-1" title="Nicht absenken, auch wenn von euch niemand da ist – bis morgen 8 Uhr">${icon("person")} Gäste da?</button>`);
    }
    if (h.season_active === false) chips.push(`<span class="chip">${icon("pause")} Heizpause</span>`);
    if (h.free_today) chips.push(`<span class="chip">${icon("leaf")} Heute frei: ${esc(h.free_today)} – Heizzeiten wie ${({ mon: "Montag", tue: "Dienstag", wed: "Mittwoch", thu: "Donnerstag", fri: "Freitag", sat: "Samstag", sun: "Sonntag" })[this.config.settings.free_day_profile] || "Sonntag"}</span>`);
    if ((h.profiles || []).length > 1) chips.push(`<span class="chip">${icon("clock")} Profil:
      ${this.isAdmin && !this.config.settings.profile_entity ? `<select data-act="setprofile" style="border:none;padding:0 4px;background:none;font-weight:600">${h.profiles.map((p) => `<option ${p === h.profile ? "selected" : ""}>${esc(p)}</option>`).join("")}</select>` : `<b>${esc(h.profile)}</b>`}</span>`);
    if (h.pv && h.pv.running && h.pv.running.length) chips.push(`<span class="chip heat">${icon("sun")} Sonnenstrom heizt: ${h.pv.running.map((c) => (c === "rod" ? "Heizstab" : `Klima ${esc(this.area(c.slice(3)).name)}`)).join(", ")}</span>`);
    if (h.energy && h.energy.level != null) chips.push(`<span class="chip" data-act="nav" data-view="energy" style="cursor:pointer">${icon("drop")} Heizöl ${Math.round(h.energy.level).toLocaleString("de-DE")} l${h.energy.reach_days ? ` · reicht ~${h.energy.reach_days} Tage` : ""}</span>`);
    if (h.heating_minutes_today) chips.push(`<span class="chip" title="So lange hat heute mindestens ein Raum geheizt">${icon("clock")} Heute ${minutesText(h.heating_minutes_today)} geheizt</span>`);
    return `<p class="greet">${this.greeting()}! ${ids.length ? "So sieht es bei dir zu Hause aus." : ""}</p>
      <div class="chips">${chips.join("")}</div>
      ${this._whatsNew()}
      ${this._notes()}
      ${ids.length ? this._floorsHtml(ids)
        : `<div class="card"><div class="h2">Willkommen bei SmartHeat</div><p class="sub">Unter <b>Einstellungen → Räume</b> findest du die Räume aus Home Assistant und richtest sie mit einem Klick ein. Thermostate und Fenstersensoren werden automatisch erkannt.</p>${this.isAdmin ? `<button class="btn" data-act="nav" data-view="settings">Räume einrichten</button>` : ""}</div>`}`;
  }

  _floorsHtml(ids) {
    const floors = (this.status.house.floors || []).filter((f) => f.rooms.some((r) => ids.includes(r)));
    if (floors.length <= 1) return `<div class="grid">${ids.map((id) => this._roomCard(id)).join("")}</div>`;
    return floors.map((f) => `<div style="display:flex;align-items:center;gap:8px;margin:18px 0 10px"><span class="section" style="margin:0;flex:1">${esc(f.name)}</span>
      ${f.floor_id && this.isAdmin ? `<button class="pill" data-act="floorboost" data-floor="${esc(f.floor_id)}">${icon("flame", 14)} Etage Boost</button>
      <button class="pill" data-act="floorreset" data-floor="${esc(f.floor_id)}">Etage zum Plan</button>` : ""}</div>
      <div class="grid">${f.rooms.filter((r) => ids.includes(r)).map((id) => this._roomCard(id)).join("")}</div>`).join("");
  }

  _whatsNew() {
    const w = this.config.whats_new;
    if (!w || !w.items || !w.items.length) return "";
    let seen = null;
    try { seen = localStorage.getItem("smartheat-seen-version"); } catch (e) { return ""; }
    if (seen === w.version) return "";
    const md = (t) => esc(t).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
    return `<div class="card news"><div style="display:flex;align-items:center;gap:10px"><span class="h2" style="flex:1">Neu in Version ${esc(w.version)}</span>
      <button class="btn ghost" data-act="seennews" data-v="${esc(w.version)}">Gelesen</button></div>
      <ul>${w.items.map((i) => `<li>${md(i)}</li>`).join("")}</ul></div>`;
  }

  _notes() {
    const notes = []; const h = this.status.house || {};
    for (const [id, s] of Object.entries(this.status.rooms)) {
      const n = this.area(id).name;
      if (s.mould && s.mould.level === "high") notes.push(["bad", "alert", `Schimmelgefahr im Raum ${n}`, `An kalten Wandstellen liegt die Feuchte bei etwa ${s.mould.surface_rh} %. ${s.ventilation && s.ventilation.recommended ? `Bitte ${s.ventilation.minutes} Minuten stoßlüften.` : "Etwas wärmer heizen hilft."}`, id]);
      else if (s.ventilation && s.ventilation.recommended && !s.window_raw_open && !s.ventilation.rest_until) notes.push([s.ventilation.level === "urgent" ? "warn" : "blue", "window", `${n}: Lüften empfohlen`, s.ventilation.reason, id]);
      if (s.window_raw_open && s.window_raw_open_since) {
        const mins = (Date.now() - new Date(s.window_raw_open_since)) / 6e4; const need = s.ventilation && s.ventilation.minutes ? s.ventilation.minutes : 10;
        if (mins >= need) notes.push(["sage", "check", `${n}: Genug gelüftet`, `Das Fenster ist seit ${minutesText(mins)} offen – du kannst es wieder schließen.`, id]);
      }
      for (const i of s.health || []) {
        if (i.role === "thermostat" && i.kind !== "stale") continue;
        const ent = this.name(i.entity_id);
        const role = { window: "Fenstersensor", temperature: "Temperatursensor", humidity: "Feuchtesensor", thermostat: "Thermostat" }[i.role] || "Sensor";
        const ignored = ["unavailable", "stale", "implausible"].includes(i.kind) && (i.role === "temperature" || i.role === "humidity");
        notes.push([i.kind === "battery" ? "warn" : "warn", "alert", `${n}: ${role} prüfen`, `${ent} ${i.text}.${ignored ? " Er wird bei der Regelung vorerst nicht verwendet." : ""}`, id]);
      }
      for (const t of s.valve_problems || []) notes.push(["warn", "alert", `${n}: Thermostat meldet ein Ventilproblem`, `${t.name} meldet seit ${t.since ? new Date(t.since).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" }) : "kurzem"} Uhr eine Störung der Temperaturregelung (Ventilerkennung).${t.calibrated_at ? ` SmartHeat hat um ${new Date(t.calibrated_at).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" })} Uhr neu kalibriert.` : " Bitte „Calibrate“ drücken."} Bleibt es: Sitz am Ventil und Ventilstift prüfen.`, id]);
      for (const t of s.silent_thermostats || []) notes.push(["warn", "alert", `${n}: Thermostat antwortet nicht`, t.unavailable ? `${t.name} ist in Home Assistant nicht erreichbar.` : `${t.name} hat sich seit ${t.last_seen ? new Date(t.last_seen).toLocaleString("de-DE", { weekday: "short", hour: "2-digit", minute: "2-digit" }) : "langem"} nicht gemeldet – SmartHeat fragt alle 30 Minuten nach (${t.tries}×). Batterie prüfen oder das Thermostat kurz aufwecken.`, id]);
      if (s.no_heat) notes.push(["bad", "flame", `${n}: Heizkörper wird nicht warm`, `Das Thermostat heizt seit ${s.no_heat.minutes} Minuten, der Raum bleibt bei ${deg(s.no_heat.temp)}. Läuft die Heizung? Ventil fest oder Luft im Heizkörper?`, id]);
      for (const t of s.thermostats || []) {
        if (t.device_push && t.device_push.status === "failed") notes.push(["warn", "alert", `${n}: Zeitplan nicht auf ${t.name} übertragen`, t.device_push.message, id]);
        if (!t.available) notes.push(["warn", "alert", `${n}: ${t.name} ist nicht erreichbar`, "Batterie und Funkverbindung prüfen.", id]);
        else if (t.mismatch) notes.push(["warn", "alert", `${n}: ${t.name} übernimmt die Temperatur nicht`, t.mismatch, id]);
        if (t.battery != null && t.battery <= (this.config.settings.battery_low ?? 15)) notes.push(["warn", "alert", `${n}: Batterie von ${t.name} fast leer`, `Noch ${Math.round(t.battery)} %.`, id]);
      }
    }
    if (h.vacation) {
      const end = h.vacation.end ? `Bis ${new Date(h.vacation.end).toLocaleString("de-DE", { weekday: "long", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" })} Uhr – zur Rückkehr ist es wieder warm.` : "Bis der Urlaubsmodus ausgeschaltet wird.";
      notes.push(["blue", "suitcase", "Urlaubsmodus aktiv", h.vacation.source === "entity" ? `Eingeschaltet über „${this.name(this.config.settings.vacation_entity)}“. ${end}` : end, null, h.vacation.source === "entity" ? "vachelper" : "vacend"]);
    }
    for (const sr of h.slow_rooms || []) notes.push(["blue", "rise", `${this.area(sr.area_id).name} wird deutlich langsamer warm`, `Nur ${num(sr.rate)} °C pro Stunde (andere Räume ~${num(sr.median)}). Heizkörper entlüften oder hydraulischen Abgleich prüfen lassen.`, sr.area_id]);
    if (this.suggestions && this.suggestions.length) notes.push(["blue", "clock", `${this.suggestions.length} Vorschlag${this.suggestions.length > 1 ? "e" : ""} für eure Heizzeiten`, "Aus euren Heimkehrzeiten gelernt – unter Einstellungen → Heizplan-Vorschläge.", null, "suggest"]);
    if (h.energy && h.energy.level != null && h.energy.reach_days != null && h.energy.reach_days <= this.config.settings.oil_warn_days) notes.push(["warn", "drop", "Heizöl wird knapp", `Noch etwa ${Math.round(h.energy.level)} l – reicht bei diesem Wetter ~${h.energy.reach_days} Tage.`, null]);
    const bo = h.boiler || {};
    if (bo.found && bo.mixer_alarm) notes.push(["warn", "flame", "Heizkreis-Mischer reagiert nicht", `Vorlauf ${deg(bo.vorlauf_ist)} statt ${deg(bo.vorlauf_soll)} – Mischermotor prüfen.`, null]);
    if (bo.found && bo.error) notes.push(["warn", "flame", "Kessel meldet einen Fehler", bo.error, null]);
    if (bo.found && !bo.online) notes.push(["warn", "flame", "Keine Daten vom Kessel", "Der CAN-Bus-Dienst auf dem Raspberry Pi sendet nichts. Die Heizung selbst läuft weiter.", null]);
    if (bo.found && bo.online && bo.program_off && h.season_active !== false) notes.push(["warn", "flame", `Bedienmodul steht auf „${bo.program}“`, "Der Heizkreis heizt so nicht – die Räume bleiben kalt. Am Bedienmodul im Wohnzimmer auf Automatik stellen.", null]);
    else if (bo.found && bo.online && bo.program && bo.program_auto === false) notes.push(["blue", "clock", `Bedienmodul: dauerhaft „${bo.program}“`, "Das Zeitprogramm des Heizkreises ist aus. Für Heizzeiten nach Plan am Bedienmodul auf Automatik stellen.", null]);
    if (bo.found && bo.advice) notes.push(["blue", "clock", "Heizkreis startet zu spät", `Räume wollen ab ${bo.advice.want} Uhr Wärme, der Heizkreis läuft erst ab ${bo.advice.start} Uhr. Heizzeit am Bedienmodul auf ${bo.advice.suggest} Uhr vorstellen.`, null]);
    if (h.storage && h.storage.configured && h.storage.hot_water_low) notes.push(["warn", "drop", "Warmwasser wird knapp", `Oben im Speicher nur noch ${deg(h.storage.top)}.`, null]);
    if (h.storage && h.storage.configured && h.storage.legionella_due && this.config.settings.legionella_enabled && this.config.settings.storage_type === "dhw" && h.storage.last_hot) notes.push(["blue", "sun", "Legionellenschutz steht an", "Der Speicher soll diese Woche einmal auf 60 °C – SmartHeat nutzt dafür den nächsten Sonnenstrom.", null]);
    for (const id of h.rain_rooms || []) notes.push(["warn", "rain", `${this.area(id).name}: Fenster offen – es regnet`, "Bitte das Fenster schließen.", id]);
    for (const [id, rs] of Object.entries(this.status.rooms || {})) {
      const g = rs && rs.sensor_gap; if (!g) continue;
      const how = g.can_external && !g.external ? "external" : g.can_calibrate && !g.external ? "calibrate" : null;
      notes.push(["warn", "alert", `${this.area(id).name}: Thermostat heizt nicht`, `Es misst ${deg(g.trv)} direkt am Heizkörper, im Raum sind es aber nur ${deg(g.room)}. Deshalb glaubt es, es sei warm genug.${how === "external" ? " SmartHeat kann ihm die Raumtemperatur schicken." : how === "calibrate" ? " SmartHeat kann die Temperatur-Korrektur anpassen." : g.external_active ? " Die Raumtemperatur wird gesendet – kommt sie an? (Zigbee2MQTT prüfen)" : ""}`, id, how ? `usesensor:${how}:${g.entity_id}` : null]);
    }
    for (const c of h.link_conflicts || []) notes.push(["warn", "split", `${this.area(c.a).name} und ${this.area(c.b).name} arbeiten gegeneinander`, `Die Räume sind offen verbunden, sollen aber ${deg(c.ta)} und ${deg(c.tb)} haben. Ein Thermostat heizt dann, das andere schließt – am besten ähnliche Temperaturen einstellen.`]);
    if (h.tado && h.tado.limited && !h.tado.auto_assist) notes.push(["warn", "alert", "Tado: Tageslimit fast erreicht", `SmartHeat hat heute ${h.tado.writes_today} von ${h.tado.budget} Befehlen an Tado geschickt und spart jetzt kleine Korrekturen ein.`]);
    if (h.season_advice === "start") notes.push(["warn", "flame", "Heizsaison einschalten?", "Die nächsten Tage werden kalt, die Heizsaison ist aber noch aus.", null, "seasonon"]);
    if (h.season_advice === "stop") notes.push(["sage", "sun", "Heizsaison beenden?", "Die nächsten Tage werden warm – die Heizung wird wohl nicht mehr gebraucht.", null, "seasonoff"]);
    if (h.boiler && h.boiler.wood_refill) notes.push(["warn", "flame", "Holz nachlegen", "Der Holzofen brennt aus. Ohne neues Holz übernimmt in etwa 2 Stunden der Ölbrenner.", null]);
    if (h.exercise_active && h.exercise_reason === "bleed") notes.push(["blue", "rise", `Entlüften läuft – alle Ventile ganz offen bis ${hhmm(h.exercise_until)} Uhr`, "Jetzt kannst du die Heizkörper entlüften. Danach heizen alle Räume wieder nach Plan.", null, "bleedstop"]);
    else if (h.exercise_active) notes.push(["blue", "rise", "Ventilschutz läuft", "Alle Thermostate öffnen gerade für ein paar Minuten ganz, damit die Ventile nicht festsitzen.", null]);
    if (h.summer_active) notes.push(["sage", "sun", "Sommerpause aktiv", `Draußen im Schnitt ${deg(h.outdoor_avg)} – die Heizung bleibt aus.`, null]);
    if (!notes.length) return "";
    return `<div class="notes">${notes.map(([cls, ic, t, d, id, btn]) => `<div class="note n-${cls}" ${id ? `data-act="open" data-room="${esc(id)}" data-tab="${ic === "window" || t.includes("Schimmel") ? "climate" : t.includes("übernimmt") || t.includes("Batterie") || t.includes("erreichbar") || t.includes("übertragen") || t.includes("prüfen") ? "setup" : "plan"}"` : ""}>
      <span class="ico">${icon(ic)}</span><div style="flex:1"><div class="t">${esc(t)}</div><div class="d">${esc(d)}</div></div>
      ${btn === "suggest" ? `<button class="btn ghost" data-act="nav" data-view="settings" data-stab="times">Ansehen</button>` : ""}
      ${btn && btn.startsWith("usesensor:") && this.isAdmin ? `<button class="btn" data-act="usesensor" data-room="${esc(id)}" data-how="${btn.split(":")[1]}" data-e="${esc(btn.split(":").slice(2).join(":"))}">${btn.split(":")[1] === "external" ? "Raumtemperatur senden" : "Korrektur anpassen"}</button>` : ""}
      ${btn === "bleedstop" ? `<button class="btn ghost" data-act="bleed" data-stop="1">Beenden</button>` : ""}
      ${btn === "seasonon" && this.isAdmin ? `<button class="btn" data-act="seasonon">Einschalten</button>` : ""}
      ${btn === "seasonoff" && this.isAdmin ? `<button class="btn ghost" data-act="seasonoff">Ausschalten</button>` : ""}
      ${btn === "vacend" && this.isAdmin ? `<button class="btn ghost" data-act="vacend">Urlaub beenden</button>` : ""}
      ${btn === "vachelper" && this.isAdmin ? `<button class="btn ghost" data-act="vachelperoff">Urlaub beenden</button>` : ""}</div>`).join("")}</div>`;
  }

  _roomCard(id) {
    const cfg = this.config.rooms[id]; const s = this.rs(id); const a = this.area(id); const sen = this.sentence(s);
    const now = new Date(); const nowM = now.getHours() * 60 + now.getMinutes();
    const segs = daySegments(cfg.schedule, cfg.night_setback, DAYS[todayIdx()]);
    const canAdjust = s && s.enabled && s.mode !== "off" && !["window", "exercise"].includes(s.reason);
    return `<div class="card room" data-act="open" data-room="${esc(id)}">
      <div class="room-top">${this.dial(s)}
        <div style="flex:1;min-width:0"><h2>${esc(a.name)}</h2>
          <div class="say state-ico ${sen.cls}">${icon(sen.ico)}<span>${esc(sen.say)}</span></div>
          <div class="sub">${esc(sen.sub)}</div>
          ${s && s.current_humidity != null ? `<div class="hum" style="margin-top:6px">${icon("drop", 15)} ${Math.round(s.current_humidity)} % · ${esc(s.humidity_word || "")}
            ${s.ventilation && s.ventilation.recommended ? ` · <span class="warnc">lüften</span>` : ""}</div>` : ""}
        </div></div>
      <div class="today" title="Heizplan heute">${segs.map((g) => `<div class="${g.night ? "night" : ""}" style="width:${((g.e - g.s) / 14.4).toFixed(3)}%;background-color:${tempColor(g.t)}"></div>`).join("")}<span class="nowline" style="left:${(nowM / 14.4).toFixed(2)}%"></span></div>
      <div class="room-foot">
        ${canAdjust ? `<button class="round" data-act="ov" data-room="${esc(id)}" data-d="-0.5" title="Kühler">${icon("minus")}</button>
        <button class="round" data-act="ov" data-room="${esc(id)}" data-d="0.5" title="Wärmer">${icon("plus")}</button>` : ""}
        <span style="flex:1"></span>
        ${s && s.window_by_drop && !s.window_open ? `<button class="pill" data-act="nodrop" data-room="${esc(id)}" title="Pause beenden – für 2 Stunden nicht mehr nachfragen">Kein Fenster offen</button>` : s && s.override ? `<button class="pill" data-act="ovclear" data-room="${esc(id)}">Zurück zum Plan</button>` : canAdjust ? `<button class="pill" data-act="boost" data-room="${esc(id)}" title="${num(this.config.settings.boost_temp)} °C für ${this.config.settings.boost_minutes} Minuten">${icon("flame", 15)} Boost</button>` : ""}
      </div></div>`;
  }

  /* -------------------------------------------------------------- room */
  _room() {
    const configured = !!this.config.rooms[this.st.room];
    const tabs = configured
      ? [["plan", "Heizzeiten"], ["climate", "Raumklima"], ["stats", "Statistik"], ["setup", "Einrichtung"], ["device", "Thermostat-Optionen"]]
      : [["setup", "Einrichtung"], ["plan", "Heizzeiten"]];
    let body = "";
    if (this.st.tab === "plan") body = this._plan();
    else if (this.st.tab === "climate") body = this._climate();
    else if (this.st.tab === "stats") body = this._roomStats();
    else if (this.st.tab === "device") body = this._device();
    else body = this._setup();
    return `<div class="card" id="room-live">${this._roomHero()}</div>
      <div class="tabs">${tabs.map(([k, l]) => `<button class="${this.st.tab === k ? "on" : ""}" data-act="tab" data-tab="${k}">${l}</button>`).join("")}</div>
      ${body}`;
  }

  _roomHero() {
    const s = this.rs(this.st.room); const sen = this.sentence(s);
    if (!s) return `<div class="say">Dieser Raum ist noch nicht eingerichtet.</div><div class="sub">Prüfe unten die Thermostate und Fenster. Mit „Raum einrichten“ übernimmt SmartHeat die Regelung.</div>`;
    return `<div class="hero">${this.dial(s, 128)}
      <div style="flex:1;min-width:220px">
        <div class="say state-ico ${sen.cls}">${icon(sen.ico, 20)}<span>${esc(sen.say)}</span></div>
        <div class="sub">${esc(sen.sub)}</div>
        ${s.current_humidity != null ? `<div class="hum" style="margin-top:6px">${icon("drop", 15)} ${Math.round(s.current_humidity)} % Luftfeuchtigkeit · ${esc(s.humidity_word || "")}</div>` : ""}
        ${s.window_by_drop && !s.window_open ? `<div class="room-foot" style="margin-top:10px"><button class="pill" data-act="nodrop" data-room="${esc(this.st.room)}">Kein Fenster offen – weiterheizen</button></div>` : ""}
        ${s.reason !== "window" && s.enabled && s.mode !== "off" ? `<div class="room-foot" style="margin-top:10px">
          <button class="round" data-act="ov" data-room="${esc(this.st.room)}" data-d="-0.5" title="Kühler">${icon("minus")}</button>
          <button class="round" data-act="ov" data-room="${esc(this.st.room)}" data-d="0.5" title="Wärmer">${icon("plus")}</button>
          ${s.override ? `<button class="pill" data-act="ovclear" data-room="${esc(this.st.room)}">Zurück zum Plan</button>` : `<button class="pill" data-act="boost" data-room="${esc(this.st.room)}">${icon("flame", 15)} Boost (${num(this.config.settings.boost_temp)} °C, ${this.config.settings.boost_minutes} min)</button>`}</div>` : ""}
      </div>
      ${this.isAdmin ? `<div class="toggles">
        <label class="tg"><span class="switch"><input type="checkbox" data-act="enabled" ${this.draft.enabled ? "checked" : ""}><span></span></span> SmartHeat regelt</label>
        <label class="tg"><span class="switch"><input type="checkbox" data-act="roomon" ${this.draft.mode !== "off" ? "checked" : ""}><span></span></span> Heizung an</label></div>` : ""}
    </div>${s.error ? `<div class="warn" style="margin-top:8px">${esc(s.error)}</div>` : ""}`;
  }

  /* ---- Heizzeiten */
  _sched() {
    if (this.st.planFor === "room" && this.st.profile && this.st.profile !== "Normal") return (this.draft.profiles || {})[this.st.profile];
    if (this.st.planFor === "room") return this.draft.schedule;
    const t = this.draft.thermostats.find((x) => x.entity_id === this.st.planFor); return t && t.schedule;
  }
  _plan() {
    const d = this.draft; const night = d.night_setback; const sched = this._sched();
    const profs = this.config.settings.profiles || ["Normal"];
    if (!this.st.profile || !profs.includes(this.st.profile)) this.st.profile = this.status.house.profile || "Normal";
    const profSel = profs.length > 1 && this.st.planFor === "room" ? `<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:12px"><span class="sub">Heizprofil</span>
      ${profs.map((p) => `<button class="pill" style="${this.st.profile === p ? "background:var(--accent);color:var(--accent-ink);border-color:var(--accent)" : ""}" data-act="profedit" data-p="${esc(p)}">${esc(p)}${p === this.status.house.profile ? " (aktiv)" : ""}</button>`).join("")}</div>` : "";
    if (profs.length > 1 && this.st.planFor === "room" && this.st.profile !== "Normal" && !(d.profiles || {})[this.st.profile]) {
      return `<div class="card">${profSel}<p>Für das Profil „${esc(this.st.profile)}“ hat dieser Raum noch keine eigenen Heizzeiten – es gelten die normalen.</p>
        <button class="btn" data-act="profcreate">Eigene Heizzeiten für „${esc(this.st.profile)}“ anlegen</button></div>`;
    }
    const sel = (d.thermostats.length > 1 || d.thermostats.some((t) => t.schedule) ? `<div style="margin-bottom:14px">
      <select data-act="planfor"><option value="room" ${this.st.planFor === "room" ? "selected" : ""}>Heizzeiten für den ganzen Raum</option>
      ${d.thermostats.map((t) => `<option value="${esc(t.entity_id)}" ${this.st.planFor === t.entity_id ? "selected" : ""}>Nur ${esc(this.name(t.entity_id))}${t.schedule ? " (eigene Zeiten)" : ""}</option>`).join("")}</select></div>` : "") + profSel;
    if (!sched) return `<div class="card">${sel}<p>Dieses Thermostat richtet sich nach den Heizzeiten des Raums.</p><button class="btn" data-act="ownplan">Eigene Heizzeiten festlegen</button></div>`;
    const now = new Date(); const nowM = now.getHours() * 60 + now.getMinutes();
    const ruler = `<div></div><div class="ruler">${[0, 3, 6, 9, 12, 15, 18, 21, 24].map((h) => `<span style="left:${(h / 24) * 100}%">${h}</span>`).join("")}</div>`;
    const rows = DAYS.map((day, i) => {
      const segs = daySegments(sched, night, day);
      return `<div class="d ${this.st.day === day ? "sel" : ""}" data-act="day" data-day="${day}">${DAY_LABEL[day]}</div>
        <div class="wbar ${this.st.day === day ? "sel" : ""}" data-act="day" data-day="${day}">
        ${segs.map((g) => `<div class="s ${g.night ? "night" : ""}" style="width:${((g.e - g.s) / 14.4).toFixed(3)}%;background-color:${tempColor(g.t)}" title="${fm(g.s)}–${g.e >= 1440 ? "24:00" : fm(g.e)} Uhr: ${num(g.t)} °C${g.night ? " (Nachtruhe)" : ""}">${g.e - g.s >= 100 ? num(g.t) + "°" : ""}</div>`).join("")}
        ${i === todayIdx() ? `<span class="nowline" style="left:${(nowM / 14.4).toFixed(2)}%"></span>` : ""}</div>`;
    }).join("");
    return `<div class="card">${sel}
      ${this.st.planFor !== "room" ? `<p class="hint">Eigene Heizzeiten für dieses Thermostat. Fenster, Nachtruhe und Handänderungen gelten weiter für den ganzen Raum. <button class="btn ghost" data-act="dropplan">Wieder Raum-Zeiten verwenden</button></p>` : ""}
      <div class="week">${ruler}${rows}</div>
      <div class="legend"><span>kühl</span><span class="grad"></span><span>warm</span><span class="sw night" style="background-color:${tempColor(16)}"></span><span>Nachtruhe</span><span>Zum Bearbeiten einen Tag antippen.</span>
        ${this.st.planFor === "room" && this.isAdmin && Object.keys(this.config.rooms).filter((r) => r !== this.st.room).length ? `<span style="flex:1"></span><select data-act="copyroom"><option value="">Heizzeiten von anderem Raum übernehmen …</option>${Object.keys(this.config.rooms).filter((r) => r !== this.st.room).map((r) => `<option value="${esc(r)}">${esc(this.area(r).name)}</option>`).join("")}</select>` : ""}</div>
      ${this._dayEditor(sched)}</div>
    ${this.st.planFor === "room" ? this._nightCard() : ""}`;
  }

  _dayEditor(sched) {
    const day = this.st.day; const pts = normDay(sched[day]);
    const segHtml = pts.map((p, i) => { const s = pm(p.start), e = i + 1 < pts.length ? pm(pts[i + 1].start) : 1440;
      return `<div class="seg ${i === 0 ? "first" : ""} ${i === pts.length - 1 ? "last" : ""}" data-seg="${i}" style="left:${s / 14.4}%;width:${(e - s) / 14.4}%;background-color:${tempColor(p.temp)}">${e - s >= 70 ? num(p.temp) + "°" : ""}</div>`; }).join("");
    const handles = pts.slice(1).map((p, i) => `<div class="handle" data-drag="${i + 1}" style="left:${pm(p.start) / 14.4}%"><span class="tip">${p.start}</span></div>`).join("");
    const rows = pts.map((p, i) => { const end = i + 1 < pts.length ? pts[i + 1].start : "24:00";
      return `<tr><td><span class="dot" style="background:${tempColor(p.temp)}"></span></td>
        <td>${i === 0 ? `<span class="sub">ab 00:00</span>` : `<input type="time" step="300" value="${p.start}" data-act="ptime" data-i="${i}">`}</td>
        <td class="until sub">bis ${end} Uhr</td>
        <td><span class="stepper"><button class="round" data-act="pstep" data-i="${i}" data-d="-0.5" title="Kühler">${icon("minus", 16)}</button>
          <input type="number" min="5" max="30" step="0.5" value="${p.temp}" data-act="ptemp" data-i="${i}" aria-label="Temperatur">
          <button class="round" data-act="pstep" data-i="${i}" data-d="0.5" title="Wärmer">${icon("plus", 16)}</button><span class="unit"> °C</span></span></td>
        <td style="white-space:nowrap"><button class="iconbtn" data-act="psplit" data-i="${i}" title="Zeitraum teilen">${icon("split")}</button>
          ${i === 0 ? "" : `<button class="iconbtn" data-act="pdel" data-i="${i}" title="Entfernen">${icon("trash")}</button>`}</td></tr>`; }).join("");
    return `<div class="editor">
      <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap"><span class="h2">${DAY_LONG[day]}</span><span style="flex:1"></span>
        <span class="sub">Zeiten einrasten auf</span><select data-act="snap">${[[1, "1 Minute"], [5, "5 Minuten"], [15, "Viertelstunde"], [30, "halbe Stunde"], [60, "volle Stunde"]].map(([v, l]) => `<option value="${v}" ${this.st.snap === v ? "selected" : ""}>${l}</option>`).join("")}</select></div>
      <div style="padding-top:30px"><div class="dbar">${segHtml}${handles}</div></div>
      <div class="ruler" style="margin-top:6px">${[0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24].map((h) => `<span style="left:${(h / 24) * 100}%">${h}</span>`).join("")}</div>
      <p class="hint">Ziehe die Griffe, um Uhrzeiten zu verschieben. Ein Doppelklick in den Balken fügt eine neue Zeit hinzu.</p>
      <table class="pts">${rows}</table>
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:14px">
        <button class="btn ghost" data-act="padd">${icon("plus", 15)} Weitere Zeit</button><span style="flex:1"></span>
        <span class="sub">${DAY_LONG[day]} übernehmen für:</span>
        <button class="pill" data-act="copy" data-to="weekdays">Mo–Fr</button><button class="pill" data-act="copy" data-to="weekend">Sa+So</button><button class="pill" data-act="copy" data-to="all">alle Tage</button>
        <select data-act="copy1"><option value="">einzelnen Tag …</option>${DAYS.filter((x) => x !== day).map((x) => `<option value="${x}">${DAY_LONG[x]}</option>`).join("")}</select>
      </div></div>`;
  }

  _nightCard() {
    const n = this.draft.night_setback;
    return `<div class="card" style="margin-top:16px">
      <div style="display:flex;align-items:center;gap:10px">${icon("moon", 20)}<span class="h2" style="flex:1">Nachtruhe</span>
        <label class="switch"><input type="checkbox" data-act="night" data-k="enabled" ${n.enabled ? "checked" : ""}><span></span></label></div>
      <p class="hint">In dieser Zeit wird höchstens die eingestellte Temperatur geheizt, egal was in den Heizzeiten steht. Sie wird auch auf die Thermostate übertragen.</p>
      ${n.enabled ? `<div class="rows"><span class="lbl">Von – bis</span><span><input type="time" step="300" value="${n.start}" data-act="night" data-k="start"> bis <input type="time" step="300" value="${n.end}" data-act="night" data-k="end"> Uhr</span>
      <span class="lbl">Temperatur nachts</span><span><input type="number" step="0.5" min="5" max="25" value="${n.temp}" data-act="night" data-k="temp"> °C</span></div>` : ""}
    </div>`;
  }

  /* ---- Raumklima */
  _climate() {
    return `<div id="climate-live">${this._climateLive()}</div>
      ${this.isAdmin ? `<div class="card" style="margin-top:16px"><span class="h2">Wann soll gelüftet werden?</span>
        <div class="rows" style="margin-top:12px"><span class="lbl">Lüften empfehlen ab<small>Typisch: 60 % – im Bad gern 65 %</small></span>
        <span><input type="number" min="40" max="85" step="1" value="${this.draft.humidity_max ?? ""}" placeholder="${this.config.settings.humidity_max}" data-act="rset" data-k="humidity_max"> % Luftfeuchtigkeit
        <span class="hint">leer = wie überall (${this.config.settings.humidity_max} %)</span></span></div></div>` : ""}`;
  }
  _climateLive() {
    const s = this.rs(this.st.room); const h = this.status.house || {};
    if (!s) return `<div class="card">Nach dem Einrichten erscheinen hier Luftfeuchtigkeit und Lüftungsempfehlungen.</div>`;
    if (s.current_humidity == null) return `<div class="card"><span class="h2">Raumklima</span><p class="sub">In diesem Raum gibt es keinen Feuchtigkeitssensor. Unter „Einrichtung“ kannst du einen auswählen – viele Thermostate und Temperatursensoren messen die Luftfeuchtigkeit mit.</p></div>`;
    const v = s.ventilation || {}; const m = s.mould || {};
    const hhmmL = (iso) => new Date(iso).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
    const adv = v.airing ? (v.airing.done ? ["sage", "check", "Genug gelüftet – Fenster schließen", v.airing.rh_after != null ? `Nach dem Aufwärmen etwa ${Math.round(v.airing.rh_after)} % Feuchte.` : ""]
        : ["blue", "window", "Es wird gelüftet …", `SmartHeat prüft die Werte und sagt Bescheid, wenn es reicht (geplant etwa ${v.airing.planned} Minuten).${v.airing.rh_after != null ? ` Nach dem Aufwärmen gerade etwa ${Math.round(v.airing.rh_after)} %.` : ""}`])
      : v.recommended && v.rest_until ? ["sage", "clock", "Gerade gelüftet – die Werte pendeln sich ein", `Wände und Möbel geben nach dem Lüften noch Feuchte ab. Die nächste Empfehlung kommt frühestens um ${hhmmL(v.rest_until)} Uhr.`]
      : v.recommended ? [v.level === "urgent" ? "warn" : "blue", "window", "Lüften empfohlen", v.reason]
      : v.level === "useless" ? ["sage", "drop", "Lieber nicht lüften", v.reason]
      : v.level === "harmful" ? ["warn", "drop", "Fenster besser zu lassen", v.reason]
      : v.level === "little" ? ["sage", "drop", "Lüften bringt gerade wenig", v.reason]
      : ["sage", "check", "Alles im grünen Bereich", v.outdoor_known === false ? "Die Luftfeuchtigkeit ist angenehm. (Ohne Außenfeuchte kann SmartHeat nicht prüfen, ob Lüften trocknen würde – Wetterdienst oder Außensensor unter Einstellungen → Allgemein.)" : "Die Luftfeuchtigkeit ist angenehm."];
    const mouldTxt = { low: ["sage", "Gering", "Die Wände sind warm genug, Schimmel hat kaum eine Chance."], elevated: ["warn", "Erhöht", "An kalten Ecken und hinter Möbeln kann es auf Dauer feucht werden. Regelmäßig lüften."], high: ["bad", "Hoch", "An kalten Wandstellen wird es so feucht, dass Schimmel wachsen kann. Lüften und nicht zu kühl werden lassen."] }[m.level] || ["sage", "–", ""];
    const pos = Math.min(100, Math.max(0, s.current_humidity));
    const openMin = s.window_raw_open_since ? (Date.now() - new Date(s.window_raw_open_since)) / 6e4 : null;
    return `<div class="card stack">
      <div style="display:flex;gap:24px;flex-wrap:wrap;align-items:center">
        <div><div class="sub">Luftfeuchtigkeit</div><div class="big">${Math.round(s.current_humidity)}<small style="font-size:20px"> %</small></div><div class="sub">${esc(s.humidity_word || "")}</div></div>
        <div style="flex:1;min-width:220px"><div class="meter"><i style="left:calc(${pos}% - 2px)"></i></div>
          <div style="display:flex;justify-content:space-between" class="hint"><span>trocken</span><span>angenehm</span><span>feucht</span></div></div></div>
      <div class="advice ${adv[0]}">${icon(adv[1], 22)}<div><b>${esc(adv[2])}</b><div>${esc(adv[3])}</div>
        ${openMin != null ? `<div class="hint" style="margin-top:4px">Fenster offen seit ${minutesText(openMin)}${v.minutes && !v.airing ? ` – empfohlen sind etwa ${v.minutes} Minuten` : ""}.</div>` : ""}</div></div>
      <div class="advice ${mouldTxt[0]}">${icon(m.level === "low" ? "leaf" : "alert", 22)}<div><b>Schimmelrisiko: ${mouldTxt[1]}</b><div>${esc(mouldTxt[2])}</div></div></div>
      <div class="kv">
        ${s.co2 != null ? `<div><div class="k">Luftqualität (CO₂)</div><div class="v ${s.co2 >= this.config.settings.co2_max ? "warnc" : ""}">${Math.round(s.co2)} ppm</div></div>` : ""}
        <div><div class="k">Raumtemperatur</div><div class="v">${deg(s.current_temperature)}</div>${({held: "letzter Wert – Sensor gerade nicht erreichbar", linked: "aus offen verbundenen Räumen – Sensor fällt aus", thermostat: "vom Thermostat – kein Raumsensor verfügbar"})[s.temperature_source] ? `<div class="sub">${({held: "letzter Wert – Sensor gerade nicht erreichbar", linked: "aus offen verbundenen Räumen – Sensor fällt aus", thermostat: "vom Thermostat – kein Raumsensor verfügbar"})[s.temperature_source]}</div>` : ""}</div>
        <div><div class="k">Wasser in der Luft drinnen</div><div class="v">${num(s.absolute_humidity)} g/m³</div></div>
        ${h.outdoor_temp != null ? `<div><div class="k">Draußen</div><div class="v">${deg(h.outdoor_temp)}${h.outdoor_humidity != null ? ` · ${Math.round(h.outdoor_humidity)} %` : ""}</div></div>` : ""}
        <div><div class="k">Taupunkt</div><div class="v">${deg(m.dew_point)}</div></div>
        <div><div class="k">Kälteste Wandstelle (geschätzt)</div><div class="v">${deg(m.surface_temp)} · ${m.surface_rh ?? "–"} %</div></div>
      </div>
      ${h.outdoor_temp == null ? `<p class="hint">Tipp: Mit einer Außentemperatur (Wetter-Integration oder Außensensor in den Einstellungen) werden Lüftungsempfehlung und Schimmelrisiko genauer.</p>` : ""}
    </div>`;
  }

  /* ---- Einrichtung */
  _setup() {
    const d = this.draft; const s = this.config.settings; const live = this.rs(this.st.room);
    const assigned = new Set(d.thermostats.map((t) => t.entity_id));
    const allClimates = this.candidates.flatMap((x) => x.climates.map((c) => ({ ...c, area: x.name, here: x.area_id === this.st.room })));
    const options = allClimates.filter((c) => !assigned.has(c.entity_id)).sort((x, y) => y.here - x.here);
    const pushBadge = (p) => {
      if (!p) return `<span class="badge warnb">noch nicht übertragen</span>`;
      const m = { confirmed: ["ok", "check", "Auf dem Thermostat gespeichert"], pending: ["warnb", "clock", "Wird übertragen …"], unconfirmed: ["warnb", "clock", "Noch keine Bestätigung"], failed: ["badb", "alert", "Übertragung fehlgeschlagen"], sent: ["ok", "check", "Gesendet"] }[p.status] || ["warnb", "clock", "Gesendet"];
      return `<span class="badge ${m[0]}">${icon(m[1], 14)} ${m[2]}</span>`;
    };
    const therms = d.thermostats.map((t, i) => {
      const st = this.hass.states[t.entity_id]; const lt = live && live.thermostats.find((x) => x.entity_id === t.entity_id);
      const backup = this.config.backup_kinds.includes(t.kind); const p = lt && lt.device_push;
      return `<div class="therm">
        <div class="therm-head">${icon("flame", 18)}<span class="n">${esc(this.name(t.entity_id))}</span>
          <span class="sub">${st ? (st.state === "unavailable" ? "nicht erreichbar" : `misst ${deg(st.attributes.current_temperature)}`) : "nicht gefunden"}</span>
          <button class="iconbtn" data-act="tdel" data-i="${i}" title="Aus dem Raum entfernen">${icon("trash")}</button></div>
        ${backup ? `<div style="margin-top:10px;display:flex;gap:10px;align-items:center;flex-wrap:wrap">
          <label class="tg"><span class="switch"><input type="checkbox" data-act="tset" data-i="${i}" data-k="device_backup" ${t.device_backup ? "checked" : ""}><span></span></span> Heizzeiten auch auf dem Thermostat speichern</label>
          ${t.device_backup ? pushBadge(p) : ""}</div>
          ${t.device_backup ? `<p class="hint" style="margin:6px 0 0">Falls Home Assistant einmal ausfällt, heizt das Thermostat selbstständig nach Plan weiter.${t.kind === "aqara_e1" ? " Das Aqara-Thermostat kann nur einen vereinfachten Tagesplan für alle Tage speichern." : ""}</p>
          ${p && p.message && p.status !== "confirmed" ? `<p class="warn" style="margin:6px 0 0">${esc(p.message)}</p>` : ""}
          ${p && p.warnings && p.warnings.length ? `<p class="hint" style="margin:6px 0 0">${p.warnings.map(esc).join("<br>")}</p>` : ""}` : ""}` : ""}
        ${backup && (live && live.temperature_entities && live.temperature_entities.length) ? `<div style="margin-top:10px"><label class="tg"><span class="switch"><input type="checkbox" data-act="tset" data-i="${i}" data-k="external_sensor" ${t.external_sensor ? "checked" : ""}><span></span></span> Raumtemperatur an das Thermostat senden</label>
          <p class="hint" style="margin:4px 0 0">Das Thermostat regelt dann nach dem Raumsensor (${esc(live.temperature_entities.map((e) => this.name(e)).join(", "))}) statt nach der Temperatur direkt am Heizkörper.${lt && lt.external && lt.external.active ? ` Zuletzt gesendet: ${num(lt.external.value)} °C um ${hhmm(lt.external.at)} Uhr.` : ""}</p></div>` : ""}
        ${t.kind === "sonoff_trvzb" || t.kind === "generic" ? `<div style="margin-top:10px"><label class="tg"><span class="switch"><input type="checkbox" data-act="tset" data-i="${i}" data-k="auto_calibrate" ${t.auto_calibrate ? "checked" : ""} ${t.external_sensor ? "disabled" : ""}><span></span></span> Temperatur-Korrektur automatisch an den Raumsensor anpassen</label>
          <p class="hint" style="margin:4px 0 0">${t.external_sensor ? "Nicht nötig, solange die Raumtemperatur ans Thermostat gesendet wird." : "Alle 30 Minuten, wenn das Thermostat nicht heizt."}</p></div>` : ""}
        ${lt && lt.mismatch ? `<p class="warn" style="margin:8px 0 0">${icon("alert", 15)} ${esc(lt.mismatch)}</p>` : ""}
        ${lt && lt.early_close && !lt.mismatch ? `<p class="sub" style="margin:8px 0 0">${icon("leaf", 15)} Fast warm: SmartHeat hat dem Thermostat ${deg(lt.target)} geschickt, damit das Ventil schon zu ist – der Heizkörper heizt noch nach. Ziel bleibt ${deg(this.rs(this.st.room).target)}.</p>` : ""}
        ${lt && lt.heating_inferred ? `<p class="hint" style="margin:6px 0 0">Dieses Thermostat meldet nicht, ob es heizt. SmartHeat schätzt es aus Soll- und Ist-Temperatur des Thermostats${lt.heating ? " – gerade heizt es vermutlich." : "."}</p>` : ""}
        ${t.kind === "tado" ? `<p class="hint" style="margin:8px 0 0">Tado über die Cloud: Tado erlaubt ohne Auto-Assist nur wenige Abfragen pro Tag. SmartHeat schickt deshalb nur echte Änderungen und spart kleine Korrekturen ein (Einstellungen → Allgemein → Tado). Das Ersatzprogramm stellst du in der Tado-App ein – am besten wie in SmartHeat.</p>` : ""}
        ${t.kind === "tado_local" ? `<p class="hint" style="margin:8px 0 0">Tado lokal über HomeKit oder Matter: kein Tageslimit, SmartHeat regelt wie bei jedem anderen Thermostat.</p>` : ""}
        <details><summary>Erweitert</summary><div class="rows">
          <span class="lbl">Gerätetyp</span><select data-act="tset" data-i="${i}" data-k="kind">${this.config.kinds.map((k) => `<option value="${k}" ${t.kind === k ? "selected" : ""}>${KIND_LABEL[k]}</option>`).join("")}</select>
          <span class="lbl">Temperatur-Ausgleich<small>Wird auf die Wunschtemperatur dieses Thermostats aufgeschlagen</small></span><span><input type="number" step="0.5" min="-5" max="5" value="${t.offset || 0}" data-act="tset" data-i="${i}" data-k="offset"> °C</span>
          ${backup || t.z2m_name ? `<span class="lbl">Name in Zigbee2MQTT<small>Nur nötig, wenn er automatisch nicht erkannt wurde</small></span><input type="text" value="${esc(t.z2m_name || "")}" data-act="tset" data-i="${i}" data-k="z2m_name">` : ""}
          ${backup && t.device_backup && this.config.rooms[this.st.room] ? `<span class="lbl">Thermostat-Zeitplan</span><span><button class="btn ghost" data-act="push" data-eid="${esc(t.entity_id)}" ${this.dirty ? "disabled" : ""}>Jetzt erneut übertragen</button> <button class="btn ghost" data-act="preview" data-eid="${esc(t.entity_id)}">Gesendete Daten zeigen</button></span>
          <span></span><div data-preview="${esc(t.entity_id)}"></div>` : ""}
        </div></details></div>`;
    }).join("");
    const pick = (key, bucket, title, hint) => {
      const auto = d[key] == null;
      const sk = { window_sensors: "window_entities", temperature_sensors: "temperature_entities", humidity_sensors: "humidity_entities", co2_sensors: "co2_entities" }[key];
      const eff = auto ? (live ? live[sk] : (this.area(this.st.room)[bucket] || []).map((e) => e.entity_id)) : (d[key] || []);
      const all = this.candidates.flatMap((x) => (x[bucket] || []).map((e) => ({ ...e, here: x.area_id === this.st.room, area: x.name })))
        .filter((e) => e.here || (d[key] || []).includes(e.entity_id));
      for (const eid of d[key] || []) if (!all.some((e) => e.entity_id === eid)) all.push({ entity_id: eid, name: `${eid} – existiert nicht mehr`, here: true });
      return `<div class="card"><span class="h2">${title}</span><p class="hint">${hint}</p>
        <div style="display:flex;gap:18px;flex-wrap:wrap"><label class="tg"><input type="radio" name="${key}" data-act="sauto" data-k="${key}" value="auto" ${auto ? "checked" : ""}> Automatisch aus dem Raum</label>
        <label class="tg"><input type="radio" name="${key}" data-act="sauto" data-k="${key}" value="manual" ${auto ? "" : "checked"}> Selbst auswählen</label></div>
        ${auto ? `<p class="sub">${eff && eff.length ? eff.map((e) => esc(this.name(e))).join(", ") : "In diesem Raum wurde nichts Passendes gefunden."}</p>`
          : `<div class="checks">${all.sort((x, y) => y.here - x.here).map((e) => `<label class="tg"><input type="checkbox" data-act="spick" data-k="${key}" value="${esc(e.entity_id)}" ${d[key].includes(e.entity_id) ? "checked" : ""}> ${esc(e.name)}${e.here ? "" : ` <span class="sub">(${esc(e.area)})</span>`}</label>`).join("") || `<span class="sub">In diesem Raum gibt es keine passenden Sensoren. Ordne sie in Home Assistant dem Raum „${esc(this.area(this.st.room).name)}“ zu.</span>`}</div>`}</div>`;
    };
    return `<div class="stack">
      ${this.config.rooms[this.st.room] ? this._sensorCheck(this.st.room) : ""}
      <div class="card"><span class="h2">Thermostate</span>
        ${therms || `<p class="sub">Noch kein Thermostat in diesem Raum.</p>`}
        ${this.isAdmin ? `<div style="display:flex;gap:8px;margin-top:12px;flex-wrap:wrap"><select id="addtherm"><option value="">Thermostat hinzufügen …</option>
          ${options.map((c) => `<option value="${esc(c.entity_id)}">${esc(c.name)} (${esc(c.area)})</option>`).join("")}</select><button class="btn ghost" data-act="tadd">Hinzufügen</button></div>` : ""}</div>
      ${pick("window_sensors", "windows", "Fenster & Türen", "Ist eines davon offen, macht die Heizung in diesem Raum Pause.")}
      <div class="card"><span class="h2">Wenn ein Fenster offen ist</span>
        <div class="rows" style="margin-top:12px">
          <span class="lbl">Heizung pausieren nach<small>Kurzes Öffnen stört so nicht</small></span><span><input type="number" min="0" max="60" step="0.5" value="${d.window_open_delay ?? ""}" placeholder="${s.window_open_delay}" data-act="rset" data-k="window_open_delay"> Minuten</span>
          <span class="lbl">Wieder heizen nach dem Schließen</span><span><input type="number" min="0" max="60" step="0.5" value="${d.window_close_delay ?? ""}" placeholder="${s.window_close_delay}" data-act="rset" data-k="window_close_delay"> Minuten</span>
          <span class="lbl">Offenes Fenster am Temperatursturz erkennen<small>Für Fenster ohne Sensor: Fällt die Raumtemperatur in ${s.drop_detect_minutes} Minuten um ${num(s.drop_detect_delta)} °C, macht die Heizung ${s.drop_pause_minutes} Minuten Pause.</small></span>
          <label class="switch"><input type="checkbox" data-act="rbool" data-k="window_drop_detect" ${d.window_drop_detect ? "checked" : ""}><span></span></label>
          <span class="lbl">Währenddessen</span><select data-act="rset" data-k="window_action"><option value="off" ${d.window_action === "off" ? "selected" : ""}>Thermostat ausschalten</option><option value="frost" ${d.window_action === "frost" ? "selected" : ""}>Nur Frostschutz (${num(s.frost_temp)} °C)</option></select>
        </div></div>
      ${this.config.settings.presence_enabled ? `<div class="card"><label class="tg" style="justify-content:space-between;width:100%"><span><span class="h2">Absenken, wenn niemand zu Hause ist</span><br><span class="hint">Abwesenheitstemperatur: ${deg(this.config.settings.away_temp)} (in den Einstellungen)</span></span>
        <span class="switch"><input type="checkbox" data-act="rbool" data-k="use_presence" ${d.use_presence !== false ? "checked" : ""}><span></span></span></label></div>` : ""}
      ${pick("temperature_sensors", "temperature", "Raumtemperatur messen mit", "Ein Sensor im Raum misst meist genauer als das Thermostat direkt am Heizkörper.")}
      ${pick("humidity_sensors", "humidity", "Luftfeuchtigkeit messen mit", "Für Lüftungsempfehlung und Schimmelwarnung.")}
      ${pick("co2_sensors", "co2", "Luftqualität (CO₂) messen mit", `Ab ${this.config.settings.co2_max} ppm empfiehlt SmartHeat zu lüften.`)}
      ${this._acCard()}
      <div class="card"><span class="h2">Nicht zu warm werden</span>
        <div class="rows" style="margin-top:12px">
          <span class="lbl">Ventil früher schließen<small>SmartHeat lernt, wie stark der Heizkörper nach dem Schließen noch nachheizt, und schließt das Ventil entsprechend früher. So bleibt es beim eingestellten Wert statt darüber.${this.config.settings.overshoot_protect ? "" : " (In den Einstellungen für alle Räume ausgeschaltet.)"}</small></span>
          <label class="switch"><input type="checkbox" data-act="rbool" data-k="overshoot_protect" ${d.overshoot_protect !== false ? "checked" : ""}><span></span></label>
          <span class="lbl">Höchstens<small>Gilt auch für Boost, Drehen am Thermostat und Sonnenstrom – z. B. gegen Kinderhände am Thermostat. Leer = keine Grenze.</small></span>
          <span><input type="number" min="10" max="30" step="0.5" value="${d.max_temp ?? ""}" placeholder="–" data-act="rset" data-k="max_temp"> °C</span>
        </div></div>
      <div class="card"><label class="tg" style="justify-content:space-between;width:100%"><span><span class="h2">Fußbodenheizung oder andere Wärme, die immer läuft</span><br><span class="hint">Z. B. eine Fußbodenheizung im Bad, die an der Zentralheizung hängt und sich nicht regeln lässt. SmartHeat lernt dann, wie warm der Raum allein dadurch bleibt, und zeigt, welche Heizzeiten darunter liegen und deshalb nichts bewirken. Der Heizkörper ist nur für mehr Wärme da (z. B. morgens zum Duschen).</span></span>
        <span class="switch"><input type="checkbox" data-act="rbool" data-k="base_heat" ${d.base_heat ? "checked" : ""}><span></span></span></label>
        ${(() => { const b = this.rs(this.st.room) && this.rs(this.st.room).base_heat; if (!b) return ""; return b.learned ? `<p class="sub" style="margin-top:10px">Ohne Heizkörper hält sich der Raum bei etwa <b>${deg(b.temp)}</b>.${b.useless_temps.length ? ` Heizzeiten mit ${b.useless_temps.map(deg).join(", ")} liegen darunter – der Heizkörper bleibt dann ohnehin zu.` : ""}</p>` : `<p class="sub" style="margin-top:10px">SmartHeat lernt noch (${minutesText(b.minutes)} von 3 h gemessen, nur wenn der Heizkörper länger zu ist).</p>`; })()}
      </div>
      ${(() => { const ls = (this.config.settings.room_links || []).filter((l) => l.a === this.st.room || l.b === this.st.room); if (!ls.length) return ""; return `<div class="card"><span class="h2">Verbundene Räume</span><p class="sub">${ls.map((l) => `${esc(this.area(l.a === this.st.room ? l.b : l.a).name)} (${l.kind === "open" ? "offen" : "über die Stiege"}${l.share_windows ? ", Fenster/Türen geteilt" : ""})`).join(" · ")}</p><button class="btn ghost" data-act="nav" data-view="settings" data-stab="rooms">Ändern</button></div>`; })()}
      <div class="card"><label class="tg" style="justify-content:space-between;width:100%"><span><span class="h2">Sonnenseite</span><br><span class="hint">Liegt der Raum nach Süden? An sonnigen Tagen heizt er zwischen 10 und 16 Uhr ${num(this.config.settings.sun_reduce)} °C weniger – die Sonne hilft mit.${this.config.settings.sun_enabled ? "" : " (Unter Einstellungen → Außentemperatur einschalten.)"}</span></span>
        <span class="switch"><input type="checkbox" data-act="rbool" data-k="sunny" ${d.sunny ? "checked" : ""}><span></span></span></label></div>
      ${this.isAdmin && this.config.rooms[this.st.room] ? `<div class="card"><span class="h2">Raum entfernen</span><p class="hint">SmartHeat regelt diesen Raum dann nicht mehr. Die Thermostate bleiben wie sie sind.</p><button class="btn danger" data-act="delroom">Raum aus SmartHeat entfernen</button></div>` : ""}
    </div>`;
  }

  _acCard() {
    const d = this.draft; const used = new Set(d.thermostats.map((t) => t.entity_id));
    const acs = this.candidates.flatMap((x) => x.climates.map((c) => ({ ...c, here: x.area_id === this.st.room, area: x.name })))
      .filter((c) => !used.has(c.entity_id) && (c.here || c.entity_id === d.ac_entity));
    const s = this.config.settings;
    return `<div class="card"><span class="h2">Klimaanlage mit Sonnenstrom</span>
      <p class="hint">Versorgt eine Klimaanlage mehrere Räume (z. B. ein Stockwerk), richte sie besser unter Einstellungen → Klimaanlagen ein – dort kann sie auch ohne Sonnenstrom heizen und im Sommer kühlen. </p>
      <p class="hint">Bei PV-Überschuss heizt die Klimaanlage (Wärmepumpe) den Raum bis ${num(s.pv_ac_boost)} °C über die Heizzeit. Die Heizkörper-Thermostate gehen solange ${num(s.pv_trv_reduce)} °C runter – das spart Öl.${s.pv_enabled ? "" : " (Unter Einstellungen → Energie & PV einschalten.)"}</p>
      <div class="rows"><span class="lbl">Klimaanlage</span><select data-act="rset" data-k="ac_entity"><option value="">keine</option>${acs.map((c) => `<option value="${esc(c.entity_id)}" ${d.ac_entity === c.entity_id ? "selected" : ""}>${esc(c.name)}</option>`).join("")}</select>
      ${d.ac_entity ? `<span class="lbl">Mit Sonnenstrom heizen</span><label class="switch"><input type="checkbox" data-act="rbool" data-k="ac_pv" ${d.ac_pv !== false ? "checked" : ""}><span></span></label>
      <span class="lbl">Leistungsaufnahme beim Heizen<small>Ungefähr – für die Überschuss-Rechnung</small></span><span><input type="number" min="200" max="5000" step="50" value="${d.ac_power ?? ""}" placeholder="${s.ac_power_default}" data-act="rset" data-k="ac_power"> W</span>` : ""}</div></div>`;
  }

  /* ---- Sensor-Check */
  async _loadHealth() {
    try { this.healthData = await this.ws("smartheat/health"); } catch (e) { this.healthData = {}; }
    if ((this.st.view === "room" && this.st.tab === "setup") || this.st.view === "settings") this.render();
  }
  _sensorCheck(area, withTitle = true) {
    const list = this.healthData && this.healthData[area];
    if (!list) return withTitle ? `<div class="card"><span class="h2">Sensor-Check</span><p class="sub">Wird geprüft …</p></div>` : "";
    const ago = (iso) => { if (!iso) return "–"; const m = (Date.now() - new Date(iso)) / 6e4; return m < 2 ? "gerade eben" : m < 60 ? `vor ${Math.round(m)} min` : m < 2880 ? `vor ${Math.round(m / 60)} h` : `vor ${Math.round(m / 1440)} Tagen`; };
    const bad = list.filter((x) => x.issue).length;
    const rows = list.map((x) => `<tr>
      <td>${x.issue ? `<span class="warnc">${icon("alert", 16)}</span>` : `<span class="ok">${icon("check", 16)}</span>`}</td>
      <td>${esc(x.name)}<div class="sub">${esc(x.role_label)}${x.issue ? ` – ${esc(x.issue.text)}${x.excluded ? " · wird ignoriert" : ""}` : ""}</div>${withTitle && this.isAdmin && x.state == null && x.role !== "thermostat" ? `<button class="btn ghost" style="margin-top:6px" data-act="sdrop" data-eid="${esc(x.entity_id)}" data-role="${esc(x.role)}">Aus diesem Raum entfernen</button>` : ""}</td>
      <td class="r sub">${x.state != null && x.role !== "thermostat" ? esc(x.role === "window" ? (x.state === "on" ? "offen" : x.state === "off" ? "zu" : x.state) : `${x.state}${x.unit ? " " + x.unit : ""}`) : ""}</td>
      <td class="r sub" title="Letztes Lebenszeichen des Geräts">${ago(x.last_seen)}</td></tr>`).join("");
    return `<div class="card">${withTitle ? `<span class="h2">Sensor-Check</span> <span class="badge ${bad ? "warnb" : "ok"}">${bad ? `${bad} Problem${bad > 1 ? "e" : ""}` : "alles in Ordnung"}</span>
      <p class="hint">SmartHeat prüft laufend, ob alle Sensoren erreichbar sind, sich regelmäßig melden und plausible Werte liefern. Fällt ein Temperatursensor aus, nutzt SmartHeat bis zu 90 Minuten den letzten Wert, dann offen verbundene Räume und erst zuletzt das Thermostat. Gelöschte Sensoren kannst du hier direkt entfernen.</p>` : ""}
      ${list.length ? `<table class="data"><tr><th></th><th>Gerät</th><th class="r">Wert</th><th class="r">Lebenszeichen</th></tr>${rows}</table>` : `<p class="sub">Keine Sensoren.</p>`}</div>`;
  }

  /* ---- Thermostat-Optionen */
  async _loadDevice() {
    try { this.devEnts = await this.ws("smartheat/device_entities", { area_id: this.st.room }); } catch (e) { this.devEnts = {}; }
    if (this.st.view === "room" && this.st.tab === "device") this.render();
  }
  _device() {
    if (!this.draft.thermostats.length) return `<div class="card sub">Diesem Raum ist noch kein Thermostat zugeordnet.</div>`;
    return `<div class="stack">${this.draft.thermostats.map((t) => {
      const list = this.devEnts[t.entity_id];
      if (!list) return `<div class="card sub">Lade Optionen von ${esc(this.name(t.entity_id))} …</div>`;
      const set = list.filter((e) => e.group === "setting"); const val = list.filter((e) => e.group === "value"); const diag = list.filter((e) => e.group === "diag");
      const ro = (e) => `<span class="lbl">${esc(e.label)}</span><span>${esc(e.state_label)}${e.unit ? " " + esc(e.unit) : ""}</span>`;
      return `<div class="card"><span class="h2">${esc(this.name(t.entity_id))}</span> <span class="sub">${KIND_LABEL[t.kind] || ""}</span>
        ${set.length ? `<div class="dev" style="margin-top:14px">${set.map((e) => this._control(e)).join("")}</div>` : `<p class="sub">Dieses Thermostat bietet keine weiteren Einstellungen an.</p>`}
        ${val.length ? `<div class="dev" style="margin-top:16px;padding-top:12px;border-top:1px solid var(--line)">${val.map(ro).join("")}</div>` : ""}
        ${diag.length ? `<details><summary>Technische Details</summary><div class="dev">${diag.map(ro).join("")}</div></details>` : ""}
      </div>`;
    }).join("")}<p class="hint">Änderungen hier werden sofort an das Thermostat geschickt.</p></div>`;
  }
  _control(e) {
    const dis = e.state === "unavailable" || !this.isAdmin ? "disabled" : "";
    const lbl = `<span class="lbl">${esc(e.label)}${e.help ? `<small>${esc(e.help)}</small>` : ""}</span>`;
    const a = `data-act="ent" data-eid="${esc(e.entity_id)}" data-domain="${e.domain}"`;
    if (e.domain === "switch") return `${lbl}<label class="switch"><input type="checkbox" ${a} ${e.state === "on" ? "checked" : ""} ${dis}><span></span></label>`;
    if (e.domain === "select") return `${lbl}<select ${a} ${dis}>${e.options.map((o) => `<option value="${esc(o.value)}" ${o.value === e.state ? "selected" : ""}>${esc(o.label)}</option>`).join("")}</select>`;
    if (e.domain === "number") return `${lbl}<span><input type="number" ${a} value="${esc(e.state)}" min="${e.min ?? ""}" max="${e.max ?? ""}" step="${e.step ?? "any"}" ${dis}> ${esc(e.unit || "")}</span>`;
    if (e.domain === "text") return `${lbl}<input type="text" ${a} value="${esc(e.state)}" ${dis}>`;
    if (e.domain === "button") return `${lbl}<button class="btn ghost" ${a} ${dis}>Ausführen</button>`;
    return `${lbl}<span>${esc(e.state_label)}</span>`;
  }

  /* -------------------------------------------------------------- statistics */
  _rangeSel() {
    return `<div class="range">${[["24h", "24 Stunden"], ["7d", "7 Tage"], ["30d", "30 Tage"]].map(([k, l]) => `<button class="pill" style="${this.st.range === k ? "background:var(--accent);color:var(--accent-ink);border-color:var(--accent)" : ""}" data-act="range" data-r="${k}">${l}</button>`).join("")}</div>`;
  }
  async _loadStats() {
    const rooms = Object.keys(this.config.rooms);
    const ids = []; const one = this.st.view === "room" ? [this.st.room] : rooms;
    for (const a of one) ids.push(`sensor.smartheat_${a}_temperature`, `sensor.smartheat_${a}_target`, `sensor.smartheat_${a}_humidity`);
    ids.push("sensor.smartheat_house_outdoor_temperature");
    const daily = rooms.flatMap((a) => [`sensor.smartheat_${a}_heating_minutes`, `sensor.smartheat_${a}_window_minutes`]);
    const hours = { "24h": 24, "7d": 168, "30d": 720 }[this.st.range];
    const end = new Date(); const start = new Date(end - hours * 36e5);
    const dstart = new Date(); dstart.setHours(0, 0, 0, 0); dstart.setDate(dstart.getDate() - ({ "24h": 7, "7d": 7, "30d": 30 }[this.st.range] - 1));
    this.stats = { loading: true };
    try {
      this._costSplit = await this.ws("smartheat/cost_split", { days: { "24h": 7, "7d": 7, "30d": 30 }[this.st.range] }).catch(() => null);
      const [line, day] = await Promise.all([
        this.ws("recorder/statistics_during_period", { start_time: start.toISOString(), end_time: end.toISOString(), statistic_ids: ids, period: hours <= 24 ? "5minute" : "hour", types: ["mean"] }),
        this.ws("recorder/statistics_during_period", { start_time: dstart.toISOString(), end_time: end.toISOString(), statistic_ids: daily, period: "day", types: ["change"] }),
      ]);
      this.stats = { line, day, start: start.getTime(), end: end.getTime(), dstart: dstart.getTime() };
    } catch (e) { this.stats = { error: errText(e) }; }
    if (this.st.view === "stats" || (this.st.view === "room" && this.st.tab === "stats")) this.render();
  }
  _pts(stat, key = "mean") { return (stat || []).filter((p) => p[key] != null).map((p) => [typeof p.start === "number" ? p.start : Date.parse(p.start), p[key]]); }
  _dayBars(id, valueFn) {
    const out = []; const st = this.stats; const n = Math.ceil((st.end - st.dstart) / 864e5);
    for (let i = 0; i < n && i < 31; i++) {
      const t = new Date(st.dstart); t.setDate(t.getDate() + i);
      out.push({ t: t.getTime(), label: t.toLocaleDateString("de-DE", n > 10 ? { day: "numeric", month: "numeric" } : { weekday: "short" }) });
    }
    return out.map((b) => ({ ...b, value: valueFn(b.t) }));
  }
  _changeAt(statId, t) {
    const rows = (this.stats.day || {})[statId] || [];
    const r = rows.find((p) => { const s = typeof p.start === "number" ? p.start : Date.parse(p.start); return Math.abs(s - t) < 4 * 36e5; });
    return r && r.change ? Math.max(0, r.change) : 0;
  }
  _statsState() {
    if (!this.stats || this.stats.loading) return `<div class="empty">Statistik wird geladen …</div>`;
    if (this.stats.error) return `<div class="empty">Die Statistik konnte nicht geladen werden (${esc(this.stats.error)}).</div>`;
    return null;
  }
  _roomStats() {
    const wait = this._statsState(); const a = this.st.room;
    if (wait) return `<div class="card">${this._rangeSel()}${wait}</div>`;
    const L = this.stats.line; const opts = { x0: this.stats.start, x1: this.stats.end, unit: "°" };
    this.charts = {};
    const temp = [
      { name: "Draußen", color: "var(--s1)", points: this._pts(L["sensor.smartheat_house_outdoor_temperature"]) },
      { name: "Im Raum", color: "var(--s2)", points: this._pts(L[`sensor.smartheat_${a}_temperature`]) },
      { name: "Gewünscht", color: "var(--ref)", dash: true, step: true, points: this._pts(L[`sensor.smartheat_${a}_target`]) },
    ].filter((s) => s.points.length);
    this.charts.t = { series: temp, unit: " °C" };
    const hum = [{ name: "Luftfeuchtigkeit", color: "var(--s1)", points: this._pts(L[`sensor.smartheat_${a}_humidity`]) }].filter((s) => s.points.length);
    this.charts.h = { series: hum, unit: " %" };
    const heat = this._dayBars(a, (t) => this._changeAt(`sensor.smartheat_${a}_heating_minutes`, t) / 60);
    const win = this._dayBars(a, (t) => this._changeAt(`sensor.smartheat_${a}_window_minutes`, t));
    this.charts.b1 = { bars: heat, fmt: (v) => minutesText(v * 60) }; this.charts.b2 = { bars: win, fmt: (v) => minutesText(v) };
    const sumH = heat.reduce((x, b) => x + b.value, 0);
    return `<div class="stack">
      <div class="card">${this._rangeSel()}<span class="h2">Temperatur</span>${lineChart("t", temp, opts)}</div>
      ${hum.length ? `<div class="card"><span class="h2">Luftfeuchtigkeit</span>${lineChart("h", hum, { ...opts, unit: " %", refY: this.rs(a) ? this.rs(a).humidity_max : null, refLabel: "Lüften empfohlen ab" })}</div>` : ""}
      <div class="card"><span class="h2">Heizdauer pro Tag</span><p class="sub">Zusammen ${minutesText(sumH * 60)} in ${heat.length} Tagen</p>${barChart("b1", heat, { unit: " h", emptyText: "Noch keine Heizzeiten aufgezeichnet." })}</div>
      <div class="card"><span class="h2">Fenster offen pro Tag</span>${barChart("b2", win, { unit: " min", color: "var(--s1)", emptyText: "Kein Fenster war offen – oder es gibt noch keine Daten." })}</div>
      ${this._heatRateCard()}
      ${this._roomLogCard()}
    </div>`;
  }
  _roomLogCard() {
    const s = this.rs(this.st.room); const log = (s && s.log) || [];
    if (!log.length) return "";
    const what = { schedule: "Heizplan", night: "Nachtruhe", override: "Von Hand", boost: "Boost", window: "Fenster offen – Pause",
      away: "Niemand zu Hause", vacation: "Urlaub", preheat: "Vorheizen", summer: "Sommerpause", season_off: "Heizsaison aus",
      exercise: "Ventilschutz", pv: "Sonnenstrom – Klimaanlage heizt", ac: "Klimaanlage heizt (günstiger als Öl)", room_off: "Raum aus", disabled: "Nicht gesteuert", returning: "Heimweg – vorheizen" };
    return `<div class="card"><span class="h2">Verlauf</span><p class="sub">Was SmartHeat in diesem Raum zuletzt gemacht hat und warum</p>
      <div class="plog">${log.slice().reverse().map((e) => {
        const d = new Date(e.t);
        const when = d.toLocaleString("de-DE", { weekday: "short", hour: "2-digit", minute: "2-digit" });
        let txt = what[e.reason] || e.reason;
        if (e.reason === "window" && e.from) txt = `Fenster/Tür im Raum ${this.area(e.from).name} offen – Pause`;
        if (e.reason === "ac" && e.ac_pause) txt = "Klimaanlage macht Pause – Heizkörper bleibt unten";
        const detail = e.hvac === "off" ? "aus" : `${e.temp != null ? deg(e.temp) : ""}${e.brake ? " · Ventil früh zu" : ""}`;
        return `<div><span class="sub">${when}</span><span>${esc(txt)}</span><span class="sub">${detail}${e.cur != null ? ` · Raum ${deg(e.cur)}` : ""}</span></div>`;
      }).join("")}</div></div>`;
  }

  _heatRateCard() {
    const s = this.rs(this.st.room); if (!s) return "";
    return `<div class="card"><span class="h2">Wie schnell wird es warm?</span>
      <p>${s.heat_rate_learned ? `Dieser Raum wird etwa <b>${num(s.heat_rate)} °C pro Stunde</b> wärmer.` : `SmartHeat lernt noch, wie schnell dieser Raum warm wird. Bis dahin rechnet es mit ${num(s.heat_rate)} °C pro Stunde.`}</p>
      <p class="hint">Damit startet die Heizung vor jeder wärmeren Heizzeit so früh, dass die Temperatur pünktlich erreicht ist${this.config.settings.preheat_enabled ? "" : " (Vorheizen ist in den Einstellungen ausgeschaltet)"}.</p>
      ${s.overshoot ? `<div class="section">Nachheizen des Heizkörpers</div>
      <p>${!s.overshoot.enabled ? "Ausgeschaltet – das Thermostat regelt selbst bis zum Ziel." : s.overshoot.cycles ? `Nach dem Schließen wird der Raum noch etwa <b>${num(s.overshoot.lead)} °C</b> wärmer (gelernt aus ${s.overshoot.cycles} Heizvorgang${s.overshoot.cycles === 1 ? "" : "en"}${s.overshoot.last != null ? `, zuletzt ${num(s.overshoot.last)} °C` : ""}). SmartHeat schließt das Ventil deshalb ${num(s.overshoot.lead)} °C vor dem Ziel.` : `SmartHeat lernt noch, wie stark der Heizkörper nachheizt. Bis dahin schließt es das Ventil ${num(s.overshoot.lead)} °C vor dem Ziel.`}</p>
      <p class="hint">Mehr als 0,5 °C zu warm in den letzten 7 Tagen: ${minutesText(s.overshoot.over_minutes_7d)}.</p>` : ""}</div>`;
  }
  _houseStats() {
    const rooms = Object.keys(this.config.rooms);
    const wait = this._statsState();
    if (!rooms.length) return `<div class="card sub">Richte zuerst einen Raum ein.</div>`;
    if (wait) return `<div class="card">${this._rangeSel()}${wait}</div>`;
    this.charts = {};
    const per = rooms.map((a) => ({ a, name: this.area(a).name, mins: this._dayBars(a, (t) => this._changeAt(`sensor.smartheat_${a}_heating_minutes`, t)) }));
    const days = per[0].mins.map((b, i) => ({ label: b.label, value: per.reduce((x, r) => x + r.mins[i].value, 0) / 60 }));
    this.charts.hd = { bars: days, fmt: (v) => minutesText(v * 60) };
    // echte Heizdauer: mindestens ein Raum heizt / Ölbrenner lief (ab v0.24 je Tag mitgeschrieben)
    const ed = ((this.status.house.energy || {}).days || []);
    const from = new Date(this.stats.start).toISOString().slice(0, 10);
    const hh = ed.filter((d) => d.date >= from && (d.house_heat_min != null || d.burner_min != null));
    const wd = (d) => new Date(d.date).toLocaleDateString("de-DE", { weekday: "short", day: "2-digit", month: "2-digit" });
    const houseBars = hh.map((d) => ({ label: wd(d), value: (d.house_heat_min || 0) / 60 }));
    const burnerBars = hh.map((d) => ({ label: wd(d), value: (d.burner_min || 0) / 60 }));
    this.charts.hh = { bars: houseBars, fmt: (v) => minutesText(v * 60) };
    this.charts.hb = { bars: burnerBars, fmt: (v) => minutesText(v * 60) };
    const hasBurner = hh.some((d) => d.burner_min);
    const rank = per.map((r) => ({ label: r.name, value: r.mins.reduce((x, b) => x + b.value, 0) / 60 })).sort((x, y) => y.value - x.value);
    this.charts.hr = { bars: rank, fmt: (v) => minutesText(v * 60) };
    const L = this.stats.line;
    const out = [{ name: "Draußen", color: "var(--s1)", points: this._pts(L["sensor.smartheat_house_outdoor_temperature"]) }].filter((s) => s.points.length);
    this.charts.o = { series: out, unit: " °C" };
    const win = per.map((r) => ({ v: this._dayBars(r.a, (t) => this._changeAt(`sensor.smartheat_${r.a}_window_minutes`, t)).reduce((x, b) => x + b.value, 0) }));
    const avg = rooms.map((a) => { const p = this._pts(L[`sensor.smartheat_${a}_temperature`]); return { name: this.area(a).name, v: p.length ? p.reduce((x, q) => x + q[1], 0) / p.length : null }; });
    return `<div class="stack">
      <div class="card">${this._rangeSel()}<span class="h2">Heizdauer im ganzen Haus</span><p class="sub">Wie lange pro Tag mindestens ein Raum geheizt hat (höchstens 24 h)</p>${barChart("hh", houseBars, { unit: " h", emptyText: "Wird ab heute mitgeschrieben – morgen gibt es den ersten ganzen Tag." })}</div>
      ${hasBurner ? `<div class="card"><span class="h2">Ölbrenner lief</span><p class="sub">Brennerlaufzeit pro Tag – für Heizung und Warmwasser zusammen</p>${barChart("hb", burnerBars, { unit: " h", emptyText: "" })}</div>` : ""}
      <div class="card"><span class="h2">Heizzeit aller Räume zusammengezählt</span><p class="sub">Jeder Raum zählt einzeln: Heizen 6 Räume gleichzeitig eine Stunde, sind das 6 Stunden. Darum kann hier mehr als 24 h stehen – das zeigt, wie viel Heizarbeit die Räume insgesamt hatten.</p>${barChart("hd", days, { unit: " h", emptyText: "Noch keine Heizzeiten aufgezeichnet." })}</div>
      <div class="card"><span class="h2">Welcher Raum heizt am meisten?</span><p class="sub">Heizdauer im gewählten Zeitraum</p>${barChart("hr", rank, { unit: " h", emptyText: "Noch keine Heizzeiten aufgezeichnet." })}</div>
      ${out.length ? `<div class="card"><span class="h2">Außentemperatur</span>${lineChart("o", out, { x0: this.stats.start, x1: this.stats.end, unit: "°" })}</div>` : ""}
      <div class="card"><span class="h2">Alle Räume im Überblick</span>
        <table class="data"><tr><th>Raum</th><th class="r">Ø Temperatur</th><th class="r">Heizdauer</th><th class="r">Fenster offen</th></tr>
        ${rooms.map((a, i) => `<tr><td>${esc(this.area(a).name)}</td><td class="r">${deg(avg[i].v)}</td><td class="r">${minutesText(per[i].mins.reduce((x, b) => x + b.value, 0))}</td><td class="r">${minutesText(win[i].v)}</td></tr>`).join("")}</table></div>
      ${(() => { const c = this._costSplit; if (!c || !c.total_minutes) return ""; const max = Math.max(...c.rooms.map((r) => r.share), 0.01);
        return `<div class="card"><span class="h2">Wer braucht die Wärme?</span><p class="sub">Anteil an der Heizzeit, letzte ${c.days} Tage${c.litres ? ` – grob umgelegt auf ${num(c.litres)} l Heizöl (inkl. Warmwasser, Heizkörpergröße unbekannt)` : ""}</p>
        <table class="data"><tr><th>Raum</th><th></th><th class="r">Heizzeit</th><th class="r">Anteil</th>${c.litres ? `<th class="r">≈ Öl</th>` : ""}${c.rooms.some((r) => r.cost != null) ? `<th class="r">≈ Kosten</th>` : ""}</tr>
        ${c.rooms.map((r) => `<tr><td>${esc(this.area(r.area_id).name)}</td><td style="width:35%"><div style="height:8px;border-radius:4px;background:var(--accent, var(--primary-color));width:${Math.round(r.share / max * 100)}%"></div></td>
          <td class="r">${minutesText(r.minutes)}</td><td class="r">${Math.round(r.share * 100)} %</td>${c.litres ? `<td class="r">${r.litres != null ? num(r.litres) + " l" : "–"}</td>` : ""}${c.rooms.some((x) => x.cost != null) ? `<td class="r">${r.cost != null ? euro(r.cost) : "–"}</td>` : ""}</tr>`).join("")}</table></div>`; })()}
      <div class="card"><span class="h2">Nicht zu warm</span><p class="sub">Was jeder Raum über das Nachheizen seines Heizkörpers gelernt hat – letzte 7 Tage</p>
        <table class="data"><tr><th>Raum</th><th class="r">Nachheizen</th><th class="r">Ventil schließt</th><th class="r">&gt; 0,5 °C zu warm</th></tr>
        ${rooms.map((a) => { const o = (this.rs(a) || {}).overshoot; if (!o) return ""; return `<tr><td>${esc(this.area(a).name)}</td><td class="r">${o.cycles ? "+" + num(o.lead) + " °C" : "lernt noch"}</td><td class="r">${o.enabled ? num(o.lead) + " °C vor dem Ziel" : "aus"}</td><td class="r">${minutesText(o.over_minutes_7d)}</td></tr>`; }).join("")}</table></div>
    </div>`;
  }
  _bindCharts(root) {
    root.querySelectorAll("[data-chart]").forEach((el) => {
      const c = this.charts[el.dataset.chart]; if (!c) return;
      const tip = el.querySelector(".tip"); const svg = el.querySelector("svg");
      if (c.bars) {
        el.querySelectorAll("path[data-i]").forEach((p) => {
          p.addEventListener("mousemove", (ev) => { const b = c.bars[+p.dataset.i]; tip.innerHTML = `<b>${esc(b.label)}</b><br>${c.fmt(b.value)}`; this._tipAt(el, tip, ev); });
          p.addEventListener("mouseleave", () => { tip.style.display = "none"; });
        });
      } else if (c.series) {
        const xh = svg.querySelector(".xh");
        const all = c.series.flatMap((s) => s.points.map((p) => p[0])); if (!all.length) return;
        const x0 = c.x0 ?? this.stats.start, x1 = c.x1 ?? this.stats.end;
        el.addEventListener("mousemove", (ev) => {
          const r = svg.getBoundingClientRect(); const f = (ev.clientX - r.left) / r.width; const vbx = f * 720;
          if (vbx < 40) { tip.style.display = "none"; xh.style.display = "none"; return; }
          const t = x0 + ((vbx - 40) / (720 - 52)) * (x1 - x0);
          const rows = c.series.map((s) => { let best = null; for (const p of s.points) if (!best || Math.abs(p[0] - t) < Math.abs(best[0] - t)) best = p; return [s, best]; }).filter(([, b]) => b);
          if (!rows.length) return;
          const at = rows[0][1][0];
          xh.setAttribute("x1", vbx); xh.setAttribute("x2", vbx); xh.style.display = "";
          tip.innerHTML = `<b>${new Date(at).toLocaleString("de-DE", { weekday: "short", hour: "2-digit", minute: "2-digit" })}</b>` + rows.map(([s, b]) => `<br><span style="color:${s.color}">●</span> ${esc(s.name)}: ${num(b[1])}${c.unit}`).join("");
          this._tipAt(el, tip, ev);
        });
        el.addEventListener("mouseleave", () => { tip.style.display = "none"; xh.style.display = "none"; });
      }
    });
  }
  _tipAt(el, tip, ev) {
    const r = el.getBoundingClientRect(); tip.style.display = "block";
    let x = ev.clientX - r.left + 12; if (x + tip.offsetWidth > r.width) x = ev.clientX - r.left - tip.offsetWidth - 12;
    tip.style.left = `${Math.max(0, x)}px`; tip.style.top = `${Math.max(0, ev.clientY - r.top - tip.offsetHeight - 8)}px`;
  }

  /* -------------------------------------------------------------- settings */
  _settings() {
    const s = this.config.settings;
    const n = (k, label, help, unit, attrs = "") => `<span class="lbl">${label}${help ? `<small>${help}</small>` : ""}</span><span><input type="number" data-act="gset" data-k="${k}" value="${esc(s[k])}" ${attrs}> ${unit}</span>`;
    const sw = (k, label, help) => `<span class="lbl">${label}${help ? `<small>${help}</small>` : ""}</span><label class="switch"><input type="checkbox" data-act="gset" data-k="${k}" ${s[k] ? "checked" : ""}><span></span></label>`;
    const sensors = (dc) => Object.keys(this.hass.states).filter((e) => e.startsWith("sensor.") && this.hass.states[e].attributes.device_class === dc).sort();
    const h = this.status.house || {};
    const tabs = SETTINGS_TABS;
    const q = (this.st.sq || "").trim().toLowerCase();
    const cur = tabs.some((t) => t[0] === this.st.stab) ? this.st.stab : "general";
    const parts = {
      general: () => `<div class="card"><span class="h2">Allgemein</span><div class="rows" style="margin-top:12px">
        ${n("frost_temp", "Frostschutz", "Diese Temperatur wird nie unterschritten, auch wenn ein Raum aus ist", "°C", 'step="0.5" min="5" max="12"')}
        ${n("boost_temp", "Boost-Temperatur", "Für den Boost-Knopf: schnell warm, danach zurück zum Plan", "°C", 'step="0.5" min="18" max="30"')}
        ${n("boost_minutes", "Boost-Dauer", "", "Minuten", 'step="5" min="5" max="240"')}
        <span class="lbl">Wenn jemand am Thermostat dreht<small>oder die Temperatur in der Tado-App ändert</small></span>
        <select data-act="gset" data-k="manual_override">
          <option value="next_switch" ${s.manual_override === "next_switch" ? "selected" : ""}>gilt bis zur nächsten Heizzeit</option>
          <option value="duration" ${s.manual_override === "duration" ? "selected" : ""}>gilt für eine feste Dauer</option>
          <option value="ignore" ${s.manual_override === "ignore" ? "selected" : ""}>ignorieren – der Plan gilt immer</option></select>
        ${s.manual_override === "duration" ? n("manual_override_minutes", "Dauer", "", "Minuten", 'min="15" step="15"') : ""}
        ${n("window_open_delay", "Fenster offen: Pause nach", "Gilt für alle Räume, die nichts anderes eingestellt haben", "Minuten", 'step="0.5" min="0"')}
        ${n("window_close_delay", "Fenster zu: wieder heizen nach", "", "Minuten", 'step="0.5" min="0"')}
        ${sw("overshoot_protect", "Ventile früher schließen (lernend)", "Gegen Überheizen: Jeder Raum lernt, wie stark sein Heizkörper nachheizt. Pro Raum abschaltbar.")}
        ${sw("rain_warning", "Warnen, wenn es bei offenem Fenster regnet", "Mit dem Wetterdienst: Nachricht „Fenster offen – es regnet“ (auch außerhalb der Heizsaison). Unter Benachrichtigungen das Ereignis auswählen.")}
      </div></div>

      <div class="card"><span class="h2">Außentemperatur</span>
        <p class="sub">${h.outdoor_temp != null ? `Aktuell ${deg(h.outdoor_temp)} (Quelle: ${esc(this.name(h.outdoor_source))})` : "Noch keine Außentemperatur gefunden."}</p>
        <div class="rows">
          <span class="lbl">Wetterdienst</span><select data-act="gset" data-k="weather_entity"><option value="">automatisch</option>${(this.config.weather_entities || []).map((w) => `<option value="${esc(w)}" ${s.weather_entity === w ? "selected" : ""}>${esc(this.name(w))}</option>`).join("")}</select>
          <span class="lbl">Eigener Außenfühler<small>Wird statt des Wetterdienstes verwendet</small></span><select data-act="gset" data-k="outdoor_temp_entity"><option value="">keiner</option>${sensors("temperature").filter((e) => !e.startsWith("sensor.smartheat_")).map((e) => `<option value="${esc(e)}" ${s.outdoor_temp_entity === e ? "selected" : ""}>${esc(this.name(e))}</option>`).join("")}</select>
          <span class="lbl">Außen-Luftfeuchtigkeit</span><select data-act="gset" data-k="outdoor_humidity_entity"><option value="">vom Wetterdienst</option>${sensors("humidity").filter((e) => !e.startsWith("sensor.smartheat_")).map((e) => `<option value="${esc(e)}" ${s.outdoor_humidity_entity === e ? "selected" : ""}>${esc(this.name(e))}</option>`).join("")}</select>
          ${sw("preheat_enabled", "Rechtzeitig vorheizen", "SmartHeat lernt, wie schnell jeder Raum warm wird, und startet früher – damit es zur geplanten Zeit schon warm ist")}
          ${s.preheat_enabled ? n("preheat_max_minutes", "Höchstens so früh starten", "", "Minuten vorher", 'min="15" max="360" step="15"') : ""}
          ${sw("summer_enabled", "Sommerpause", "Heizung bleibt aus, solange es draußen im Schnitt warm genug ist")}
          ${s.summer_enabled ? n("summer_temp", "Sommerpause ab", "Durchschnitt der letzten Stunden", "°C draußen", 'step="0.5" min="10" max="25"') : ""}
          ${sw("sun_enabled", "Sonnenseiten berücksichtigen", "Mit der Wettervorhersage: an sonnigen Tagen heizen Räume mit „Sonnenseite“ tagsüber etwas weniger")}
          ${s.sun_enabled ? n("sun_reduce", "Dann weniger um", "", "°C", 'step="0.5" min="0.5" max="3"') : ""}
          ${sw("cold_boost_enabled", "Ausgleich bei Kälte", "Bei Frost wirken Wände kühler – dann etwas wärmer heizen")}
          ${s.cold_boost_enabled ? `${n("cold_boost_below", "Wenn es draußen kälter ist als", "", "°C", 'step="1" min="-25" max="10"')}${n("cold_boost_delta", "dann wärmer um", "", "°C", 'step="0.5" min="0.5" max="3"')}` : ""}
        </div></div>
${h.tado ? `<div class="card"><span class="h2">Tado</span>
        <p class="hint">Deine Tado-Thermostate laufen über die Tado-Cloud (Generation V1 bis V3+). Seit 2026 erlaubt Tado ohne Auto-Assist-Abo nur rund 100 Anfragen pro Tag – dazu zählen die Abfragen der Tado-Integration und die Befehle von SmartHeat.</p>
        <div class="rows">
          ${sw("tado_auto_assist", "Ich habe Auto-Assist", "Dann sind bis zu 20.000 Anfragen pro Tag erlaubt und SmartHeat regelt Tado wie jedes andere Thermostat – inkl. früher schließen.")}
          ${s.tado_auto_assist ? "" : n("tado_daily_writes", "Befehle pro Tag höchstens", "Kleine Korrekturen enden bei 70 %, Ein/Aus und Änderungen ab 1 °C dürfen das Limit voll nutzen.", "", 'min="5" max="200" step="5"')}
          ${n("tado_poll_minutes", "Tado selbst abfragen alle", "0 = die Tado-Integration fragt selbst (alle 5 Minuten – zu oft ohne Auto-Assist). Wenn du hier z. B. 30 einträgst, schalte in den Systemoptionen der Tado-Integration das automatische Abfragen (Polling) aus.", "Minuten", 'min="0" max="240" step="5"')}
        </div>
        <p class="sub" style="margin-top:10px">Heute: ${h.tado.writes_today} Befehle von SmartHeat${h.tado.skipped_today ? `, ${h.tado.skipped_today} kleine Korrekturen eingespart` : ""}${h.tado.polls_today ? `, ${h.tado.polls_today} Abfragen` : ""} · Grenze ${h.tado.budget}</p>
      </div>` : ""}
<div class="card"><span class="h2">Raumklima</span><div class="rows" style="margin-top:12px">
        ${n("humidity_max", "Lüften empfehlen ab", "Kann je Raum unter „Raumklima“ angepasst werden", "% Luftfeuchtigkeit", 'min="40" max="85"')}
        ${n("ventilation_rest_hours", "Nach dem Lüften Ruhe für", "Feuchte aus Wänden und Möbeln braucht Zeit – so lange keine neue Lüften-Empfehlung im Raum", "Stunden", 'min="0.5" max="8" step="0.5"')}
        ${n("ventilation_max_per_day", "Höchstens so oft pro Raum und Tag", "Lüften-Empfehlungen", "mal", 'min="1" max="12"')}
        <span class="lbl">Wie gut ist das Haus gedämmt?<small>Für die Schimmelwarnung: bei schlechter Dämmung werden Außenwände kälter</small></span>
        <select data-act="gset" data-k="insulation">
          <option value="old" ${s.insulation === "old" ? "selected" : ""}>wenig (Altbau, einfache Fenster)</option>
          <option value="standard" ${s.insulation === "standard" ? "selected" : ""}>normal</option>
          <option value="insulated" ${s.insulation === "insulated" ? "selected" : ""}>gut (Neubau, gedämmt)</option></select>
      </div></div>`,
      rooms: () => `${this._roomsSettings()}${this._linksSettings()}`,
      times: () => `${this._profileSettings()}${this._seasonSettings()}${this._suggestionSettings()}`,
      presence: () => `${this._presenceSettings()}${this._vacationSettings()}`,
      notify: () => this._notifySettings(),
      sensors: () => this._healthSettings(),
      cabinet: () => this._energySettings("cabinet"),
      pv: () => this._energySettings("pv"),
      ac: () => this._acSettings(),
      more: () => `${this._assistBackupSettings()}<div class="card"><details><summary>Für Fortgeschrittene</summary><div class="rows">
        <span class="lbl">Zigbee2MQTT Basis-Topic<small>Standard: zigbee2mqtt</small></span><input type="text" data-act="gset" data-k="z2m_base_topic" value="${esc(s.z2m_base_topic)}">
        ${n("cloud_min_interval", "Mindestabstand für Tado-Befehle", "Schont das tägliche Tado-Limit", "Sekunden", 'min="0" step="30"')}
        ${n("resync_minutes", "Erneut senden, falls nicht übernommen", "", "Minuten", 'min="5"')}
        ${n("drop_detect_delta", "Temperatursturz: mindestens", "Für die Fenstererkennung ohne Sensor", "°C", 'step="0.1" min="0.3" max="5"')}
        ${n("drop_detect_minutes", "… innerhalb von", "", "Minuten", 'min="1" max="30"')}
        ${n("drop_pause_minutes", "Pause danach", "", "Minuten", 'min="5" max="60" step="5"')}
      </div></details></div>`,
    };
    let body;
    if (q) {
      // search across all tabs: show every card that mentions the words
      const words = q.split(/\s+/);
      const hits = [];
      for (const [k, label] of tabs) {
        const tmp = document.createElement("div"); tmp.innerHTML = parts[k]();
        for (const card of tmp.querySelectorAll(":scope > .card")) {
          // only what is visible counts – not the entries of closed drop-down lists (checked on a copy)
          const probe = card.cloneNode(true);
          probe.querySelectorAll("select").forEach((sel) => {
            const chosen = sel.querySelector("option[selected]") || sel.querySelector("option");
            sel.querySelectorAll("option").forEach((o) => { if (o !== chosen) o.remove(); });
          });
          const txt = (el) => (el ? el.textContent.toLowerCase() : "");
          const match = (...els) => { const t = els.map(txt).join(" "); return words.every((w) => t.includes(w)); };
          const title = probe.querySelector(".h2, summary");
          if (title && match(title)) { hits.push([label, card.outerHTML]); continue; }
          // a row matches with its label, its value and the heading it stands under (card title, section)
          const sectionOf = (rows) => { let e = rows.previousElementSibling; while (e && !e.classList.contains("section")) e = e.previousElementSibling; return e; };
          const pLabels = [...probe.querySelectorAll(".rows > .lbl")];
          const keepIdx = new Set(pLabels.map((l, i) => (match(title, sectionOf(l.parentElement), l, l.nextElementSibling) ? i : -1)).filter((i) => i >= 0));
          const labels = [...card.querySelectorAll(".rows > .lbl")];
          const keep = labels.filter((_, i) => keepIdx.has(i));
          if (!keep.length) { if (!labels.length && match(probe)) hits.push([label, card.outerHTML]); continue; }
          for (const l of labels) if (!keep.includes(l)) { l.nextElementSibling?.remove(); l.remove(); }
          card.querySelectorAll(":scope > .hint, :scope > p, .section, .outlook, :scope > button, :scope > .btn").forEach((e) => e.remove());
          card.querySelectorAll(".rows").forEach((r) => { if (!r.children.length) r.remove(); });
          hits.push([label, card.outerHTML]);
        }
      }
      body = hits.length ? hits.map(([l, h]) => `<div class="hint" style="margin:4px 0 -6px">${esc(l)}</div>${h}`).join("") : `<div class="card"><p class="sub">Nichts gefunden für „${esc(this.st.sq)}“.</p></div>`;
    } else body = parts[cur]();
    return `<div class="stack">
      <div class="stabs">
        <div class="tabs" style="margin:0">${tabs.map(([k, l, ic]) => `<button class="${!q && cur === k ? "on" : ""}" data-act="stab" data-stab="${k}">${icon(ic, 16)} ${l}</button>`).join("")}</div>
        <label class="ssearch">${icon("search", 16)}<input type="search" data-act="sq" placeholder="Einstellung suchen …" value="${esc(this.st.sq || "")}"></label>
      </div>
      ${body}
      <p class="hint">Änderungen werden sofort gespeichert. SmartHeat ${esc(this.config.version || "")}</p>
    </div>`;
  }

  _outlookStrip() {
    const o = (this.status.house || {}).outlook || [];
    if (!o.length) return "";
    return `<div class="section">Wetter der nächsten Tage</div><div class="outlook">${o.map((d) => {
      const day = new Date(d.date + "T12:00:00").toLocaleDateString("de-DE", { weekday: "short", day: "numeric", month: "numeric" });
      return `<div><div class="k">${day}</div><div class="v" style="color:${tempColor(d.mean)}">${num(d.mean)}°</div><div class="sub">${d.low != null ? num(d.low) + "° bis " : ""}${num(d.high)}°${d.litres != null ? `<br>≈ ${num(d.litres)} l Öl` : ""}</div></div>`;
    }).join("")}</div>`;
  }

  _seasonSettings() {
    const s = this.config.settings; const h = this.status.house || {};
    const helpers = Object.keys(this.hass.states).filter((e) => /^(input_boolean|switch|binary_sensor)\./.test(e)).sort((a, b) => this.name(a).localeCompare(this.name(b), "de"));
    const freeEnts = Object.keys(this.hass.states).filter((e) => e.startsWith("calendar.") || (e.startsWith("binary_sensor.") && (/workday|arbeitstag/i.test(e) || this.hass.states[e].attributes.workdays))).sort();
    const st = s.season_entity ? this.hass.states[s.season_entity] : null;
    const n = (k, label, help, unit, attrs = "") => `<span class="lbl">${label}${help ? `<small>${help}</small>` : ""}</span><span><input type="number" data-act="gset" data-k="${k}" value="${esc(s[k])}" ${attrs}> ${unit}</span>`;
    const dt = (iso) => (iso ? new Date(iso).toLocaleString("de-DE", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" }) : "–");
    const dayNames = { mon: "Montag", tue: "Dienstag", wed: "Mittwoch", thu: "Donnerstag", fri: "Freitag", sat: "Samstag", sun: "Sonntag" };
    return `<div class="card"><span class="h2">Heizsaison</span>
      <div class="rows" style="margin-top:12px">
        <span class="lbl">Heizsaison-Schalter<small>Dein Helfer, mit dem du die Heizperiode festlegst. Ist er aus, bleiben alle Thermostate aus, Fenster werden ignoriert und es gibt keine Fenster-Nachrichten. Lüftungs- und Schimmelhinweise bleiben aktiv. Ohne Schalter ist immer Heizsaison.</small></span>
        <span><select data-act="gset" data-k="season_entity"><option value="">keiner – immer Heizsaison</option>${helpers.map((e) => `<option value="${esc(e)}" ${s.season_entity === e ? "selected" : ""}>${esc(this.name(e))} (${esc(e)})</option>`).join("")}</select>
        ${st ? `<span class="badge ${st.state === "on" ? "ok" : "warnb"}" style="margin-left:8px">${st.state === "on" ? "Heizsaison" : "Heizpause"}</span>` : ""}</span>
        ${s.season_entity ? `<span class="lbl">Umschalten vorschlagen<small>Mit der Wettervorhersage: Nachricht, wenn die nächsten Tage kalt werden (oder Frost kommt) und die Heizsaison aus ist – oder umgekehrt im Frühjahr. Schalten musst du selbst.</small></span><label class="switch"><input type="checkbox" data-act="gset" data-k="season_hint" ${s.season_hint ? "checked" : ""}><span></span></label>
          ${s.season_hint ? `${n("season_start_below", "Einschalten vorschlagen unter", "Mittel der nächsten 3 Tage", "°C", 'step="0.5" min="5" max="18"')}${n("season_stop_above", "Ausschalten vorschlagen über", "Mittel der nächsten 3 Tage", "°C", 'step="0.5" min="10" max="25"')}` : ""}` : ""}
      </div>
      ${this._outlookStrip()}
      </div>

      <div class="card"><span class="h2">Heizkörper entlüften</span>
      <p class="hint">Öffnet alle Heizkörperventile ganz – auch in ausgeschalteten Räumen –, damit du die Heizkörper entlüften kannst. Danach heizt jeder Raum wieder nach seinem Plan. Auch als Schalter „Heizkörper entlüften“ in Home Assistant.</p>
      <div class="rows">${n("bleed_minutes", "Ventile offen halten", "", "Minuten", 'min="5" max="60" step="5"')}</div>
      <p class="hint" style="margin-top:12px">Zuletzt: ${dt(h.bleed_last)}</p>
      ${h.exercise_active && h.exercise_reason === "bleed" ? `<button class="btn ghost" data-act="bleed" data-stop="1">Läuft bis ${hhmm(h.exercise_until)} Uhr – beenden</button>`
        : `<button class="btn" data-act="bleed" ${h.exercise_active ? "disabled" : ""}>Jetzt alle Ventile öffnen</button>`}
      </div>

      <div class="card"><span class="h2">Ventilschutz</span>
      <p class="hint">Außerhalb der Heizsaison (Heizsaison-Schalter aus oder Sommerpause) öffnen alle Thermostate einmal im Monat für ein paar Minuten ganz und schließen danach wieder. So setzen sich die Ventile nicht fest. Wurde ein Termin verpasst, holt SmartHeat ihn nach.</p>
      <div class="rows">
        <span class="lbl">Ventilschutz</span><label class="switch"><input type="checkbox" data-act="gset" data-k="valve_exercise_enabled" ${s.valve_exercise_enabled ? "checked" : ""}><span></span></label>
        ${s.valve_exercise_enabled ? `${n("valve_exercise_day", "Am Tag des Monats", "1–28", "", 'min="1" max="28" step="1"')}
        <span class="lbl">Um</span><span><input type="time" data-act="gset" data-k="valve_exercise_time" value="${esc(s.valve_exercise_time)}"> Uhr</span>
        ${n("valve_exercise_minutes", "Ventil offen halten", "", "Minuten", 'min="2" max="30" step="1"')}` : ""}
      </div>
      <p class="hint" style="margin-top:12px">Zuletzt: ${dt(h.exercise_last)}${s.valve_exercise_enabled && h.out_of_season ? ` · nächster Termin: ${dt(h.exercise_next)}` : s.valve_exercise_enabled ? " · startet automatisch, sobald keine Heizsaison ist" : ""}</p>
      ${this.isAdmin ? `<button class="btn ghost" data-act="exercise" ${h.exercise_active ? "disabled" : ""}>${h.exercise_active ? "Läuft gerade …" : "Jetzt ausführen"}</button>` : ""}
      </div>

      <div class="card"><span class="h2">Freie Tage</span>
      <p class="hint">An Feiertagen, Brückentagen oder im Homeoffice gelten die Heizzeiten eines anderen Wochentags, zum Beispiel wie am Sonntag.</p>
      <div class="rows">
        <span class="lbl">Erkennen über<small>Arbeitstag-Sensor (Integration „Workday“: aus = frei) oder einen Kalender</small></span>
        <select data-act="gset" data-k="free_day_entity"><option value="">nicht verwenden</option>${freeEnts.map((e) => `<option value="${esc(e)}" ${s.free_day_entity === e ? "selected" : ""}>${esc(this.name(e))} (${esc(e)})</option>`).join("")}
          ${s.free_day_entity && !freeEnts.includes(s.free_day_entity) ? `<option value="${esc(s.free_day_entity)}" selected>${esc(s.free_day_entity)}</option>` : ""}</select>
        ${s.free_day_entity && s.free_day_entity.startsWith("calendar.") ? `<span class="lbl">Nur Termine mit diesen Wörtern<small>Durch Komma getrennt, z. B. „Feiertag, Urlaub, Homeoffice“. Leer = alle ganztägigen Termine.</small></span>
          <input type="text" data-act="gset" data-k="free_day_keywords" value="${esc(s.free_day_keywords)}" placeholder="Feiertag, Homeoffice">` : ""}
        ${s.free_day_entity ? `<span class="lbl">Dann heizen wie am</span><select data-act="gset" data-k="free_day_profile">${Object.entries(dayNames).map(([k, l]) => `<option value="${k}" ${s.free_day_profile === k ? "selected" : ""}>${l}</option>`).join("")}</select>` : ""}
      </div>
      ${s.free_day_entity ? `<p class="hint" style="margin-top:12px">${Object.keys(h.free_days || {}).length ? "Erkannt: " + Object.entries(h.free_days).map(([d, r]) => `${new Date(d).toLocaleDateString("de-DE", { weekday: "short", day: "numeric", month: "numeric" })} (${esc(r)})`).join(", ") : "In den nächsten Tagen ist kein freier Tag erkannt."}</p>` : ""}
      </div>`;
  }

  _healthSettings() {
    const s = this.config.settings; const rooms = Object.keys(this.config.rooms);
    const n = (k, label, help, unit, attrs = "") => `<span class="lbl">${label}${help ? `<small>${help}</small>` : ""}</span><span><input type="number" data-act="gset" data-k="${k}" value="${esc(s[k])}" ${attrs}> ${unit}</span>`;
    const dayNames = { mon: "Montag", tue: "Dienstag", wed: "Mittwoch", thu: "Donnerstag", fri: "Freitag", sat: "Samstag", sun: "Sonntag" };
    const total = rooms.reduce((x, a) => x + ((this.healthData && this.healthData[a]) || []).filter((y) => y.issue).length, 0);
    return `<div class="card"><span class="h2">Sensor-Check</span> ${this.healthData ? `<span class="badge ${total ? "warnb" : "ok"}">${total ? `${total} Problem${total > 1 ? "e" : ""}` : "alles in Ordnung"}</span>` : ""}
      <p class="hint">Prüft alle Fenster-, Temperatur- und Feuchtesensoren sowie die Thermostate. Ob ein Gerät noch lebt, erkennt SmartHeat an allen seinen Werten (z. B. Batterie oder Funksignal) – ein Fensterkontakt, der tagelang zu ist, gilt also nicht als defekt, solange er sich meldet. Probleme erscheinen auf der Startseite und auf Wunsch als Nachricht („Sensor-Problem“).</p>
      <div class="rows">
        <span class="lbl">Sensor-Check</span><label class="switch"><input type="checkbox" data-act="gset" data-k="health_enabled" ${s.health_enabled ? "checked" : ""}><span></span></label>
        ${s.health_enabled ? `${n("health_stale_hours_sensor", "Temperatur-/Feuchtesensor ohne Lebenszeichen", "", "Stunden", 'min="1" max="48"')}
        ${n("health_stale_hours_window", "Fenster-/Türsensor ohne Lebenszeichen", "Viele Kontakte melden sich nur ca. stündlich", "Stunden", 'min="2" max="96"')}
        ${n("health_stale_hours_thermostat", "Thermostat ohne Lebenszeichen", "", "Stunden", 'min="1" max="48"')}
        <span class="lbl">Thermostat misst wärmer als der Raum: ausgleichen<small>Sitzt ein Thermostat (z. B. Tado) direkt am Heizkörper, misst es mehr als der Raumfühler und hört zu früh auf. SmartHeat stellt es dann um den Unterschied höher (in 0,5-K-Schritten, höchstens 2 K, nur alle 30 Minuten neu)</small></span><label class="switch"><input type="checkbox" data-act="gset" data-k="sensor_compensation" ${s.sensor_compensation !== false ? "checked" : ""}><span></span></label>
        <span class="lbl">Aqara: Ventilerkennung ausgeschaltet halten<small>Die eingebaute Ventilerkennung („Valve detection“) meldet oft fälschlich ein Problem, wenn ein Raum langsam warm wird – etwa nach der Nachtabsenkung. SmartHeat prüft den Heizkörper selbst (Temperatur am Ventil), schaut alle 30 Minuten nach und schaltet die Erkennung bei Bedarf wieder aus</small></span><label class="switch"><input type="checkbox" data-act="gset" data-k="aqara_valve_detection_off" ${s.aqara_valve_detection_off !== false ? "checked" : ""}><span></span></label>
        <span class="lbl">Aqara: bei Ventilproblem neu kalibrieren<small>Meldet ein Aqara-Thermostat 20 Minuten lang ein Ventilproblem („Problem“), startet SmartHeat einmal am Tag automatisch „Calibrate“</small></span><label class="switch"><input type="checkbox" data-act="gset" data-k="auto_calibrate" ${s.auto_calibrate !== false ? "checked" : ""}><span></span></label>
        ${n("no_heat_minutes", "„Heizkörper wird nicht warm“ nach", "Thermostat heizt, Raum wird aber nicht wärmer", "Minuten", 'min="30" max="360" step="15"')}` : ""}
      </div>
      ${s.health_enabled && rooms.length ? `<details><summary>Alle Sensoren anzeigen</summary>${rooms.map((a) => `<div class="section" style="margin-top:12px">${esc(this.area(a).name)}</div>${this._sensorCheck(a, false)}`).join("")}</details>` : ""}
      </div>

      <div class="card"><span class="h2">Wochenbericht</span>
      <p class="hint">Einmal pro Woche eine kurze Nachricht mit Heizzeit und Fensterzeiten je Raum und offenen Sensor-Problemen. Wer ihn bekommt, legst du oben bei den Benachrichtigungen fest („Wochenbericht“).</p>
      <div class="rows">
        <span class="lbl">Senden am</span><select data-act="gset" data-k="weekly_report_day">${Object.entries(dayNames).map(([k, l]) => `<option value="${k}" ${s.weekly_report_day === k ? "selected" : ""}>${l}</option>`).join("")}</select>
        <span class="lbl">Um</span><span><input type="time" data-act="gset" data-k="weekly_report_time" value="${esc(s.weekly_report_time)}"> Uhr</span>
      </div>
      <button class="btn ghost" data-act="reportpreview" style="margin-top:12px">Vorschau anzeigen</button><pre id="report-preview" style="white-space:pre-wrap;font-family:inherit;background:var(--card2);padding:10px;border-radius:10px;display:none"></pre>
      </div>`;
  }


  _entityOptions(filter, current) {
    const ids = Object.keys(this.hass.states).filter(filter).sort((a, b) => this.name(a).localeCompare(this.name(b), "de"));
    return ids.map((e) => `<option value="${esc(e)}" ${current === e ? "selected" : ""}>${esc(this.name(e))} (${esc(e)})</option>`).join("");
  }

  _profileSettings() {
    const s = this.config.settings; const h = this.status.house || {};
    const profs = s.profiles || ["Normal"];
    return `<div class="card"><span class="h2">Heizprofile</span>
      <p class="hint">Verschiedene Heizzeiten für verschiedene Situationen, z. B. „Homeoffice“, „Schichtdienst“ oder „Gäste“. Jeder Raum kann für jedes Profil eigene Heizzeiten haben (unter Heizzeiten), sonst gelten die normalen.</p>
      <div class="checks" style="margin-bottom:10px">${profs.map((p) => `<span class="badge ${p === h.profile ? "ok" : ""}" style="font-size:14px;padding:5px 12px">${esc(p)}${p === h.profile ? " – aktiv" : ""}
        ${p !== "Normal" && this.isAdmin ? `<button class="iconbtn" style="width:24px;height:24px" data-act="profdel" data-p="${esc(p)}" title="Profil löschen">${icon("trash", 14)}</button>` : ""}</span>`).join("")}</div>
      ${this.isAdmin ? `<div style="display:flex;gap:8px;flex-wrap:wrap"><input type="text" id="newprof" placeholder="Neues Profil, z. B. Homeoffice"><button class="btn ghost" data-act="profadd">Hinzufügen</button></div>` : ""}
      <div class="rows" style="margin-top:12px">
        <span class="lbl">Aktives Profil</span><select data-act="gset" data-k="active_profile" ${s.profile_entity ? "disabled" : ""}>${profs.map((p) => `<option ${p === s.active_profile ? "selected" : ""}>${esc(p)}</option>`).join("")}</select>
        <span class="lbl">Oder umschalten über<small>Eine Auswahl-Liste (input_select), deren Optionen wie die Profile heißen – praktisch für Automationen. Außerdem gibt es die Aktion smartheat.set_profile.</small></span>
        <select data-act="gset" data-k="profile_entity"><option value="">keine</option>${this._entityOptions((e) => e.startsWith("input_select.") || e.startsWith("select."), s.profile_entity)}</select>
      </div></div>`;
  }

  _energySettings(part) {
    const all = this._energySettingsAll();
    const cut = all.indexOf('<div class="card"><span class="h2">Sonnenstrom zum Heizen</span>');
    return part === "pv" ? all.slice(cut) : all.slice(0, cut);
  }

  _energySettingsAll() {
    const s = this.config.settings; const h = this.status.house || {};
    const n = (k, label, help, unit, attrs = "") => `<span class="lbl">${label}${help ? `<small>${help}</small>` : ""}</span><span><input type="number" data-act="gset" data-k="${k}" value="${esc(s[k])}" ${attrs}> ${unit}</span>`;
    const sw = (k, label, help) => `<span class="lbl">${label}${help ? `<small>${help}</small>` : ""}</span><label class="switch"><input type="checkbox" data-act="gset" data-k="${k}" ${s[k] ? "checked" : ""}><span></span></label>`;
    const sel = (k, label, help, filter, none = "keiner") => `<span class="lbl">${label}${help ? `<small>${help}</small>` : ""}</span><select data-act="gset" data-k="${k}"><option value="">${none}</option>${this._entityOptions(filter, s[k])}</select>`;
    const isSensor = (dc) => (e) => e.startsWith("sensor.") && (!dc || this.hass.states[e].attributes.device_class === dc || (dc === "power" && /W$/.test(this.hass.states[e].attributes.unit_of_measurement || "")));
    const litreSensors = Object.keys(this.hass.states).filter((e) => e.startsWith("sensor.") && !e.startsWith("sensor.smartheat_") && /^(l|L|liter|Liter)$/.test(this.hass.states[e].attributes.unit_of_measurement || "")).sort();
    const pv = h.pv || {};
    return `<div class="card"><span class="h2">Heizöl</span>
      <p class="hint">Aus dem Füllstand (z. B. Oilfox) berechnet SmartHeat den Verbrauch pro Tag, erkennt Nachfüllungen, rechnet Kosten aus und schätzt, wie lange das Öl noch reicht.</p>
      <div class="rows">
        <span class="lbl">Tank-Füllstand (Liter)<small>Mehrere Tanks werden addiert</small></span>
        <div class="checks" style="margin:0">${litreSensors.length ? litreSensors.map((e) => `<label class="tg"><input type="checkbox" data-act="oilpick" value="${esc(e)}" ${(s.oil_entities || []).includes(e) ? "checked" : ""}> ${esc(this.name(e))}</label>`).join("") : `<span class="sub">Kein Sensor mit Einheit „L“ gefunden.</span>`}</div>
        ${sel("oil_time_entity", "Zeitpunkt der Messung", `Oilfox misst einmal am Tag zur selben Uhrzeit (lastMeasurement). Der Vergleich mit dem Brenner nimmt genau diesen Zeitraum – nicht Mitternacht.${h.energy?.measured_entity && !s.oil_time_entity ? ` Erkannt: ${esc(this.name(h.energy.measured_entity))}` : ""}`, isSensor("timestamp"), "automatisch")}
        ${n("oil_tank_litres", "Tankgröße", "Alle Tanks zusammen – für den Füllstand in Prozent und wie viel nachgefüllt werden kann", "Liter", 'step="100" min="0" max="100000"')}
        ${n("oil_tank_fill_pct", "Befüllen bis", "Tanks werden meist nur bis etwa 95 % befüllt", "%", 'step="1" min="50" max="100"')}
        ${n("oil_price", "Heizölpreis", "Für die Kostenberechnung", "€ pro Liter", 'step="0.01" min="0.3" max="3"')}
        ${n("oil_warn_litres", "Erinnern ab", "Nachricht „Heizöl wird knapp“", "Liter", 'step="50" min="0"')}
        ${n("oil_warn_days", "… oder wenn es nur noch so lange reicht", "", "Tage", 'min="1" max="120"')}
      </div></div>

      <div class="card"><span class="h2">Speicher im Heizschrank</span>
      <p class="hint">Mit einem Sensor oben und einem unten weiß SmartHeat, wie viel Wärme im Speicher steckt, steuert den Heizstab danach und warnt, wenn das Warmwasser knapp wird.</p>
      <div class="rows">
        ${sel("storage_top_entity", "Temperatur oben", "", isSensor("temperature"))}
        ${sel("storage_bottom_entity", "Temperatur unten", "", isSensor("temperature"))}
        ${s.storage_top_entity || s.storage_bottom_entity ? `
        ${n("storage_volume", "Inhalt", "Olymp HS220: 220 Liter", "Liter", 'min="30" max="3000" step="10"')}
        <span class="lbl">Art des Speichers</span><select data-act="gset" data-k="storage_type">
          <option value="combi" ${s.storage_type === "combi" ? "selected" : ""}>Pufferspeicher mit Warmwasser-Wärmetauscher</option>
          <option value="buffer" ${s.storage_type === "buffer" ? "selected" : ""}>Pufferspeicher (nur Heizwasser)</option>
          <option value="dhw" ${s.storage_type === "dhw" ? "selected" : ""}>Warmwasserspeicher (Trinkwasser im Speicher)</option></select>
        ${s.storage_type !== "buffer" ? n("hot_water_min", "„Warmwasser wird knapp“ unter", s.storage_type === "combi" ? "Gemessen oben im Puffer – aus dem Wärmetauscher kommt das Wasser etwas kühler" : "Gemessen oben", "°C", 'min="30" max="65"') : ""}
        ${s.storage_type === "dhw" ? `${sw("legionella_enabled", "Legionellenschutz", "Einmal pro Woche auf 60 °C – bevorzugt mit Sonnenstrom über den Heizstab. Klappt es nicht, kommt ein Hinweis.")}
          ${s.legionella_enabled ? n("legionella_days", "Mindestens alle", "", "Tage", 'min="1" max="14"') : ""}` : ""}
        ${s.storage_type === "combi" ? `<span class="lbl">Legionellenschutz<small>Nicht nötig: Das Trinkwasser fließt nur durch den Wärmetauscher und wird nicht im Speicher bevorratet.</small></span><span class="sub">–</span>` : ""}
        ${sel("wood_entity", "Holz- und Kohleofen", "Optional: Pumpe (Schalter oder Leistung) oder Vorlauftemperatur des Ofens. Dann weiß SmartHeat, ob Öl oder Holz den Speicher lädt – Holztage zählen nicht in den Ölverbrauch je Gradtag.", (e) => /^(switch|binary_sensor|input_boolean)\./.test(e) || isSensor("power")(e) || isSensor("temperature")(e), "nicht vorhanden")}
        ${(() => { const st = s.wood_entity && this.hass.states[s.wood_entity]; if (!st || !s.wood_entity.startsWith("sensor.")) return ""; const temp = st.attributes.device_class === "temperature" || /°/.test(st.attributes.unit_of_measurement || ""); return temp ? n("wood_temp_min", "Ofen läuft ab", "Vorlauftemperatur", "°C", 'min="25" max="90"') : n("wood_power_min", "Ofen läuft ab", "Leistung der Pumpe", "W", 'min="1" max="500"'); })()}` : ""}
      </div></div>

      <div class="card"><span class="h2">Sonnenstrom zum Heizen</span>
      <p class="hint">Bei PV-Überschuss schaltet SmartHeat den Heizstab ein und lässt Klimaanlagen (im jeweiligen Raum unter Einrichtung zugeordnet) mit Sonnenstrom heizen. Wird wieder Strom aus dem Netz bezogen, schaltet es nacheinander ab – mit Mindestlaufzeiten, damit nichts ständig schaltet.</p>
      ${pv.enabled ? `<p class="sub">Gerade ${pv.surplus == null ? "kein Messwert" : pv.surplus >= 0 ? `<b>${Math.round(pv.surplus)} W</b> Überschuss` : `<b>${Math.round(-pv.surplus)} W</b> Netzbezug`}${pv.running && pv.running.length ? ` · läuft: ${pv.running.map((c) => (c === "rod" ? "Heizstab" : `Klima ${esc(this.area(c.slice(3)).name)}`)).join(", ")}` : ""}${pv.blocked ? ` · ${esc(pv.blocked)}` : ""}</p>` : ""}
      <div class="rows">
        ${sw("pv_enabled", "Mit Sonnenstrom heizen", "")}
        ${sel("pv_grid_entity", "Netz-Leistung (Solax)", "Sensor für Einspeisung/Bezug in W oder kW", isSensor("power"), "bitte wählen")}
        <span class="lbl">Vorzeichen</span><select data-act="gset" data-k="pv_grid_sign"><option value="export_positive" ${s.pv_grid_sign === "export_positive" ? "selected" : ""}>positiv = Einspeisung</option><option value="import_positive" ${s.pv_grid_sign === "import_positive" ? "selected" : ""}>positiv = Netzbezug</option></select>
        ${sel("pv_battery_entity", "Hausbatterie (optional)", "Erst heizen, wenn die Batterie voll genug ist", isSensor("battery"))}
        ${s.pv_battery_entity ? n("pv_battery_min_soc", "Batterie mindestens", "", "%", 'min="0" max="100" step="5"') : ""}
        <span class="lbl">Reihenfolge</span><select data-act="gset" data-k="pv_priority"><option value="rod_first" ${s.pv_priority === "rod_first" ? "selected" : ""}>zuerst Heizstab, dann Klimaanlagen</option><option value="rooms_first" ${s.pv_priority === "rooms_first" ? "selected" : ""}>zuerst Klimaanlagen, dann Heizstab</option></select>
        ${n("pv_margin", "Reserve", "So viel Überschuss muss zusätzlich übrig sein", "W", 'step="50" min="0" max="2000"')}
        ${n("pv_min_on", "Mindestens an", "", "Minuten", 'min="1" max="120"')}
        ${n("pv_min_off", "Mindestens aus", "", "Minuten", 'min="1" max="120"')}
        ${n("pv_trv_reduce", "Heizkörper absenken, solange die Klimaanlage heizt", "Spart Öl", "°C", 'step="0.5" min="0" max="5"')}
        ${n("pv_ac_boost", "Klimaanlage darf wärmer heizen als geplant um", "Speichert Sonnenwärme im Raum", "°C", 'step="0.5" min="0" max="3"')}
      </div>
      <div class="section">Heizstab</div>
      <div class="rows">
        ${sel("rod_entity", "Schalter (z. B. Shelly)", "", (e) => e.startsWith("switch.") || e.startsWith("input_boolean."))}
        ${s.rod_entity ? `${n("rod_power", "Leistung", "", "W", 'step="100" min="200" max="9000"')}
          ${sel("rod_power_entity", "Leistungsmessung (optional)", "z. B. Shelly-Leistung – für genaue kWh", isSensor("power"))}
          ${s.storage_top_entity || s.storage_bottom_entity
            ? `${n("rod_max_temp", "Speicher (Mittelwert) höchstens", "Darüber schaltet der Heizstab ab – beim Legionellenschutz darf er kurz auf 62 °C", "°C", 'min="30" max="85"')}
               ${n("rod_max_top", "Oben höchstens", "Sicherheitsgrenze am oberen Sensor", "°C", 'min="40" max="95"')}`
            : `${sel("rod_temp_entity", "Wassertemperatur (optional)", "Besser: unten unter „Speicher“ beide Sensoren wählen", isSensor("temperature"))}
               ${s.rod_temp_entity ? n("rod_max_temp", "Abschalten ab", "", "°C", 'min="30" max="90"') : ""}`}
          ${sw("rod_pv", "Heizstab mit Sonnenstrom steuern", "Aus = SmartHeat schaltet ihn nicht, zählt aber den Verbrauch")}` : ""}
      </div></div>`;
  }

  _suggestionSettings() {
    const list = this.suggestions;
    return `<div class="card"><span class="h2">Heizplan-Vorschläge</span>
      <p class="hint">SmartHeat schaut sich an, wann ihr in den letzten 4 Wochen tatsächlich heimgekommen seid, und schlägt passende Heizzeiten vor. Dafür muss die Anwesenheit (Personen) in Home Assistant aufgezeichnet werden.</p>
      ${list == null ? `<button class="btn ghost" data-act="loadsug">Vorschläge berechnen</button>`
        : !list.length ? `<p class="sub">Keine Vorschläge – eure Heizzeiten passen zu euren Gewohnheiten${this.sugDays != null ? ` (${this.sugDays} Tage Daten)` : ""}.</p>`
        : list.map((g, i) => `<div class="therm"><div class="therm-head"><span class="n">${esc(this.area(g.area_id).name)} · ${DAY_LONG[g.day]}</span></div>
          <p style="margin:6px 0">Heizbeginn am Nachmittag <b>${g.current}</b> → <b>${g.suggested} Uhr</b></p><p class="hint" style="margin:0 0 8px">${esc(g.reason)} (${g.samples}× beobachtet)</p>
          ${this.isAdmin ? `<button class="btn" data-act="sugapply" data-i="${i}">Übernehmen</button> <button class="btn ghost" data-act="sugdismiss" data-i="${i}">Nicht vorschlagen</button>` : ""}</div>`).join("")}
    </div>`;
  }

  _assistBackupSettings() {
    const a = this.config.assist;
    return `<div class="card"><span class="h2">Sprachsteuerung (Assist)</span>
      <p class="hint">${a === "installiert" || a === "aktuell" ? "Die deutschen Sätze sind eingerichtet." : a === "eigene Datei behalten" ? "Du hast die Datei custom_sentences/de/smartheat.yaml angepasst – SmartHeat überschreibt sie nicht." : `Status: ${esc(a || "unbekannt")}`} Beispiele:</p>
      <ul class="hint" style="margin-top:0"><li>„Mach das Bad warm“ · „Boost im Wohnzimmer“</li><li>„Wie warm ist es in der Werkstatt?“</li><li>„Im Bad zurück zum Heizplan“ · „Wie läuft die Heizung?“</li><li>„Wir fahren in den Urlaub“ · „Urlaubsmodus aus“</li></ul></div>
      <div class="card"><span class="h2">Sicherung</span>
      <p class="hint">Alle Räume, Heizzeiten und Einstellungen als Datei speichern oder wiederherstellen.</p>
      <button class="btn ghost" data-act="export">Sicherung herunterladen</button>
      ${this.isAdmin ? `<label class="btn ghost" style="display:inline-block">Sicherung einspielen<input type="file" accept=".json,application/json" data-act="import" style="display:none"></label>` : ""}</div>`;
  }

  async _loadStorageStats() {
    this.storageStats = { loading: true };
    const ids = (this.status.house.storage || {}).entities || [];
    const end = new Date(); const start = new Date(end - 48 * 36e5);
    try {
      const r = await this.ws("recorder/statistics_during_period", { start_time: start.toISOString(), end_time: end.toISOString(), statistic_ids: ids, period: "5minute", types: ["mean"] });
      this.storageStats = { data: r, start: start.getTime(), end: end.getTime() };
    } catch (err) { this.storageStats = { data: {}, start: start.getTime(), end: end.getTime() }; }
    if (this.st.view === "energy") this.render();
  }

  _oilCheck(e) {
    const c = e.check || {};
    const d = (x) => new Date(x).toLocaleString("de-DE", { day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" });
    let txt;
    if (!e.check) txt = "Abgleich mit dem Oilfox startet mit der nächsten Messung (einmal am Tag).";
    else if (c.state === "learning") txt = `Abgleich mit dem Oilfox: Sammle noch Daten (${num(c.days)} von mindestens 5 Tagen, ${num(c.fox)} von 25 l) – bis dahin gilt die Düse mit ${num(e.burner_lph_set)} l/h.`;
    else if (c.state === "gaps") txt = `Abgleich mit dem Oilfox: Zwischen ${d(c.from)} und ${d(c.to)} fehlen Kesseldaten (${Math.round((1 - c.coverage) * 100)} % der Zeit) – kein Urteil möglich.`;
    else if (c.state === "ok") txt = `<span class="ok">✓ Passt zum Oilfox:</span> ${d(c.from)} bis ${d(c.to)} laut Oilfox ${num(c.fox)} l, laut Brenner ${num(c.burner)} l (${c.factor >= 1 ? "+" : ""}${num((c.factor - 1) * 100)} %). SmartHeat rechnet daher mit ${num(e.burner_lph)} l je Brennerstunde.`;
    else txt = `<span class="warnc"><b>Passt nicht zum Oilfox:</b></span> ${d(c.from)} bis ${d(c.to)} laut Oilfox ${num(c.fox)} l, laut Brenner nur ${num(c.burner)} l (${c.factor >= 1 ? "+" : ""}${num((c.factor - 1) * 100)} %). SmartHeat rechnet weiter mit ${num(e.burner_lph_set)} l/h – bitte Ölmenge je Brennerstunde (Kessel-Karte) oder den Oilfox prüfen.`;
    const rows = (e.readings || []).slice().reverse();
    const table = rows.length ? `<table class="tbl" style="margin-top:10px;width:100%;font-size:13px"><thead><tr><th style="text-align:left">Zeitraum (Oilfox-Messzeit)</th><th>Oilfox</th><th>Brenner</th><th>Brennerzeit</th></tr></thead><tbody>
      ${rows.map((r) => `<tr><td>${d(r.from)} → ${d(r.to)}${r.gaps_min > 30 ? ` <span class="warnc" title="Kesseldaten fehlten">⚠ ${Math.round(r.gaps_min)} min ohne Daten</span>` : ""}</td><td style="text-align:right">${num(r.fox)} l</td><td style="text-align:right">${num(r.burner)} l</td><td style="text-align:right">${num(r.burner_h)} h</td></tr>`).join("")}</tbody></table>
      <p class="sub" style="margin-top:6px">Beide Spalten zählen genau denselben Zeitraum: von einer Oilfox-Messung zur nächsten – nicht ab Mitternacht. Einzelne Tage schwanken (Messgenauigkeit des Oilfox ±1–2 %), entscheidend ist die Summe über mehrere Tage.${e.measured_entity ? "" : " <b>Kein Messzeitpunkt-Sensor gefunden</b> – es gilt der Zeitpunkt, an dem der Wert in Home Assistant ankam (Einstellungen → Energie)."}</p>` : "";
    return `<p class="sub" style="margin-top:12px">${txt}</p>${table}`;
  }

  /* -------------------------------------------------------------- Übersicht */
  _overview() { return `<div id="ov-live">${this._overviewLive()}</div>`; }

  _overviewLive() {
    const h = this.status.house || {}; const b = h.boiler || {}; const sto = h.storage || {}; const e = h.energy || {};
    const ids = Object.keys(this.config.rooms);
    const rooms = ids.map((id) => ({ id, name: this.area(id).name, s: this.rs(id) || {} })).filter((r) => r.s.current_temperature != null);
    const heating = rooms.filter((r) => r.s.heating);
    const windows = rooms.filter((r) => r.s.window_open);
    const cold = rooms.filter((r) => r.s.target != null && r.s.target - r.s.current_temperature >= 1 && r.s.hvac !== "off");
    const notesHtml = this._notes();
    const nNotes = (notesHtml.match(/class="note /g) || []).length;
    const problems = (h.problems || 0) + (b.mixer_alarm ? 1 : 0) + (b.error ? 1 : 0) + (b.found && !b.online ? 1 : 0);
    const mood = problems ? { cls: "bad", t: `${problems} ${problems === 1 ? "Problem braucht" : "Probleme brauchen"} Aufmerksamkeit` }
      : windows.length ? { cls: "warn", t: `${windows.length === 1 ? `Fenster offen im Raum ${esc(windows[0].name)}` : `${windows.length} Fenster offen`}` }
      : cold.length ? { cls: "heat", t: `${cold.length === 1 ? `${esc(cold[0].name)} heizt auf` : `${cold.length} Räume heizen auf`}` }
      : { cls: "ok", t: "Alles im grünen Bereich" };
    const pres = h.presence === "away" ? "Niemand zu Hause – abgesenkt" : h.presence === "returning" && h.returning ? `${esc(h.returning.name)} kommt heim` : h.vacation ? "Urlaub" : h.guest_until ? "Gäste da" : "Zu Hause";
    const now = new Date();
    const tile = (view, ico, title, body, cls = "") => `<div class="card ovtile ${cls}" data-act="nav" data-view="${view.split(":")[0]}"${view.includes(":") ? ` data-stab="${view.split(":")[1]}"` : ""}><div class="ovt-h">${icon(ico, 18)} ${title}<span class="ovt-go">›</span></div>${body}</div>`;
    const big = (v, sub = "") => `<div class="ovbig">${v}</div>${sub ? `<div class="sub">${sub}</div>` : ""}`;
    // Räume: kleine Thermometer-Liste
    const sorted = [...rooms].sort((a, b2) => (b2.s.target ?? 0) - b2.s.current_temperature - ((a.s.target ?? 0) - a.s.current_temperature));
    const roomRows = sorted.slice(0, 6).map((r) => { const t = r.s.current_temperature, tg = r.s.target;
      const pct = Math.max(4, Math.min(100, ((t - 10) / 16) * 100));
      return `<div class="ovroom"><span class="ovr-n">${esc(r.name)}</span><span class="ovr-bar"><i style="width:${pct}%;background:${tempColor(t)}"></i>${tg != null ? `<b style="left:${Math.max(0, Math.min(100, ((tg - 10) / 16) * 100))}%"></b>` : ""}</span><span class="ovr-t">${deg(t)}${r.s.heating ? ` ${icon("flame", 13)}` : ""}${r.s.window_open ? ` ${icon("window", 13)}` : ""}</span></div>`; }).join("");
    const acUnits = (h.ac || {}).units || [];
    const acTxt = (u) => u.reason ? ({ pv: "heizt mit Sonne", cheaper: "heizt (günstiger)", support: "hilft heizen", cool: "kühlt", cool_pv: "kühlt mit Sonne", manual: "von Hand", foreign: "läuft (fremd)" })[u.reason] || u.reason : u.quiet ? "Nachtruhe" : "aus";
    const tiles = [
      tile("home", "home", "Räume", `${big(h.avg_temperature != null ? deg(h.avg_temperature) : "–", `${heating.length ? `${heating.length} ${heating.length === 1 ? "Raum heizt" : "Räume heizen"}` : "kein Raum heizt"}${windows.length ? ` · ${windows.length} Fenster offen` : ""}`)}<div class="ovrooms">${roomRows}</div>`),
      b.found || sto.configured ? tile("system", "flame", "Heizsystem", `${big(b.kessel_ist != null ? `${Math.round(b.kessel_ist)}°` : sto.top != null ? deg(sto.top) : "–", b.found ? (b.online ? `Kessel ${b.burner ? "– Brenner läuft" : "– Brenner aus"} · Heizkreis ${b.pump ? (b.mode === "Absenkbetrieb" ? "abgesenkt" : "läuft") : "aus"}${b.dhw_active === false ? " · Warmwasser gesperrt" : ""}` : "keine Daten vom Kessel") : "Speicher oben")}
        <div class="ovsys">${sto.configured ? `<div class="ovtank"><i style="height:${Math.max(6, Math.min(100, ((sto.mean ?? sto.top ?? 20) - 20) / 55 * 100))}%;background:linear-gradient(${waterColor(sto.top)},${waterColor(sto.bottom ?? sto.top)})"></i></div>
          <div class="sub">Speicher ${deg(sto.top)} / ${deg(sto.bottom)}<br>${sto.kwh != null ? `${num(sto.kwh)} kWh gespeichert` : ""}${sto.wood_on ? "<br><b class='heat'>Holzofen brennt</b>" : ""}${b.vorlauf_ist != null ? `<br>Vorlauf ${deg(b.vorlauf_ist)}` : ""}</div>` : ""}</div>`, b.burner || sto.wood_on ? "ovhot" : "") : "",
      e.configured ? tile("energy", "drop", "Heizöl", `${big(e.level != null ? `${Math.round(e.level).toLocaleString("de-DE")} l` : "–", `${e.today != null ? `heute ${num(e.today)} l` : ""}${e.month_cost != null ? ` · Monat ${euro(e.month_cost)}` : ""}`)}
        ${e.fill_pct != null ? `<div class="ovbar"><i style="width:${e.fill_pct}%"></i></div>` : ""}<div class="sub">${e.reach_days ? `reicht noch ~${e.reach_days} Tage` : ""}${e.check && e.check.state === "ok" ? " · ✓ passt zum Oilfox" : e.check && e.check.state === "mismatch" ? " · <b class='warnc'>passt nicht zum Oilfox</b>" : ""}</div>`) : "",
      acUnits.length ? tile(this.isAdmin ? "settings:ac" : "energy", "ac", "Klimaanlagen", acUnits.map((u) => `<div class="ovac"><span>${esc(u.name)}</span><b class="${u.mode === "cool" ? "cool" : u.reason ? "heat" : ""}">${acTxt(u)}</b>
        <span class="sub">${u.power_now ? `${Math.round(u.power_now)} W` : u.power_entity_used ? "0 W" : ""}${u.today_measured && u.today_measured.total ? ` · heute ${num(u.today_measured.total)} kWh` : ""}</span></div>`).join(""), "") : "",
      h.pv && h.pv.enabled ? tile(this.isAdmin ? "settings:pv" : "energy", "sun", "Sonnenstrom", `${big(h.pv.surplus ? `${Math.round(h.pv.surplus)} W` : "0 W", "Überschuss gerade")}<div class="sub">${h.pv.running && h.pv.running.length ? `<b class="heat">nutzt: ${h.pv.running.map((c) => (c === "rod" ? "Heizstab" : "Klimaanlage")).join(", ")}</b>` : esc(h.pv.blocked || "nichts zu tun")}</div>`) : "",
    ].filter(Boolean);
    const fp = this._floorplanData();
    const ground = ((h.floors || []).find((f) => f.level === 0) || {}).floor_id;
    const fl = fp.floors.find((f) => f.id === this.st.ovFloor) || fp.floors.find((f) => f.id === "erdgeschoss" || f.id === ground)
      || fp.floors.find((f) => /erdgescho|^eg$|ground/i.test(f.name || "")) || fp.floors[0];
    return `<div class="card ovhero ovm-${mood.cls}">
        <div class="ovh-l"><div class="ovh-greet">${this.greeting()}!</div>
          <div class="ovh-mood">${mood.t}</div>
          <div class="ovh-meta">${now.toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" })} · ${pres}${h.season_active === false ? " · Heizpause" : ""}</div></div>
        <div class="ovh-r">
          <div><div class="ovh-k">Draußen</div><div class="ovh-v">${h.outdoor_temp != null ? deg(h.outdoor_temp) : "–"}</div></div>
          <div><div class="ovh-k">Drinnen</div><div class="ovh-v">${h.avg_temperature != null ? deg(h.avg_temperature) : "–"}</div></div>
          ${b.found && b.online ? `<div><div class="ovh-k">Kessel</div><div class="ovh-v">${b.kessel_ist != null ? Math.round(b.kessel_ist) + "°" : "–"}${b.burner ? ` ${icon("flame", 18)}` : ""}</div></div>` : ""}
        </div></div>
      ${nNotes ? `<div class="section" style="margin-top:16px">Hinweise</div>${notesHtml}` : ""}
      <div class="ovgrid">${tiles.join("")}</div>
      ${fl ? `<div class="card" style="margin-top:14px"><div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap"><span class="h2" style="flex:1">Grundriss</span>
        ${fp.floors.map((f) => `<button class="pill ${f === fl ? "on" : ""}" data-act="ovfloor" data-floor="${esc(f.id)}">${esc(f.name)}</button>`).join("")}
        <button class="pill" data-act="nav" data-view="plan">Ganzer Grundriss ›</button></div>
        <div class="syswrap">${this._planSvg(fl, true)}</div></div>` : ""}`;
  }

  /* -------------------------------------------------------------- Grundriss */
  _floorplanData() {
    const fp = this.config.settings.floorplan;
    if (fp && Array.isArray(fp.floors) && fp.floors.length) return { custom: true, floors: fp.floors };
    // ohne gezeichneten Grundriss: Räume je Etage als Kacheln
    const h = this.status.house || {}; const ids = Object.keys(this.config.rooms);
    const floors = (h.floors || []).filter((f) => f.rooms.some((r) => ids.includes(r)));
    const groups = floors.length ? floors.map((f) => ({ id: f.floor_id || "x", name: f.name, rooms: f.rooms.filter((r) => ids.includes(r)) }))
      : [{ id: "alle", name: "Alle Räume", rooms: ids }];
    return { custom: false, floors: groups.map((g) => ({ id: g.id, name: g.name, rooms: g.rooms.map((id, i) => {
      const x = (i % 4) * 160, y = Math.floor(i / 4) * 120;
      return { area: id, poly: [[x, y], [x + 160, y], [x + 160, y + 120], [x, y + 120]], radiators: [[x + 80, y + 110, "h"]] };
    }) })) };
  }

  _planSvg(fl, compact = false, fi = null) {
    const edit = fi != null && this.st.fpEdit; const sel = this.fpSel || {};
    const h = this.status.house || {}; const b = h.boiler || {}; const e = h.energy || {};
    const pts = fl.rooms.flatMap((r) => r.poly);
    const minx = Math.min(...pts.map((p) => p[0])), maxx = Math.max(...pts.map((p) => p[0]));
    const miny = Math.min(...pts.map((p) => p[1])), maxy = Math.max(...pts.map((p) => p[1]));
    const pad = 46;
    const vb = [minx - pad, miny - 20, maxx - minx + 2 * pad, maxy - miny + 40];
    const box = (poly) => { const xs = poly.map((p) => p[0]), ys = poly.map((p) => p[1]); return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]; };
    const acByRoom = {};
    for (const u of ((h.ac || {}).units || [])) for (const r of (u.rooms || [])) acByRoom[r] = u;
    const fs = Math.max(11, Math.min(16, (maxx - minx) / 42));
    const roomsSvg = fl.rooms.map((r, i) => {
      const [x0, y0, x1, y1] = box(r.poly); const cx = r.label_at ? r.label_at[0] : (x0 + x1) / 2, cy = r.label_at ? r.label_at[1] : (y0 + y1) / 2;
      const poly = r.poly.map((p) => p.join(",")).join(" ");
      const s = r.area ? this.rs(r.area) : null; const cur = s && s.current_temperature;
      const name = r.label || (r.area ? this.area(r.area).name : "");
      const small = x1 - x0 < 100 || y1 - y0 < 60;
      const t1 = (v) => `${Number(v).toLocaleString("de-DE", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}°`;
      let inner = "", act = "";
      if (r.area) {
        act = edit ? `data-act="fproom" data-ref="${fi},${i}" style="cursor:pointer"` : `data-act="open" data-room="${esc(r.area)}" style="cursor:pointer"`;
        const heat = s && s.heating, win = s && s.window_open;
        const clip = `fpc-${(fl.id || "f").replace(/[^a-z0-9]/gi, "")}-${i}${compact ? "s" : ""}`;
        inner = `<clipPath id="${clip}"><polygon points="${poly}"/></clipPath><polygon points="${poly}" fill="${cur != null ? tempColor(cur) : "#d9dde2"}" opacity=".42"/>
          ${win ? `<polygon points="${poly}" fill="none" stroke="#2b9af9" stroke-width="14" stroke-dasharray="10 7" class="fpwin" clip-path="url(#${clip})"/>` : ""}
          ${heat ? `<polygon points="${poly}" fill="none" stroke="#ff7a1a" stroke-width="12" class="fpheat" clip-path="url(#${clip})"/>` : ""}
          <text x="${cx}" y="${cy - (small ? 4 : 14)}" text-anchor="middle" class="fpname" style="font-size:${small ? fs * 0.75 : fs}px">${esc(name)}</text>
          <text x="${cx}" y="${cy + (small ? 12 : 12)}" text-anchor="middle" class="fptemp" style="font-size:${small ? fs * 0.95 : fs * 1.6}px">${cur != null ? t1(cur) : "–"}</text>
          ${!small && s ? `<text x="${cx}" y="${cy + 12 + fs * 1.15}" text-anchor="middle" class="fpsub" style="font-size:${fs * 0.8}px">${s.target != null && s.hvac !== "off" ? `Ziel ${t1(s.target)}` : "aus"}${s.current_humidity != null ? ` · ${Math.round(s.current_humidity)} %` : ""}</text>` : ""}
          ${!small && (heat || win) ? `<text x="${cx}" y="${cy + 12 + fs * 2.2}" text-anchor="middle" class="fpsub" style="font-size:${fs * 0.8}px;font-weight:600;fill:${win ? "#1e88e5" : "#e8590c"}">${win ? "Fenster offen" : "heizt"}</text>` : ""}`;
      } else {
        const kind = r.kind;
        if (kind === "boiler" && !edit) act = `data-act="nav" data-view="system" style="cursor:pointer"`;
        if (kind === "tank" && !edit) act = `data-act="nav" data-view="energy" style="cursor:pointer"`;
        if (edit) act = `data-act="fproom" data-ref="${fi},${i}" style="cursor:pointer"`;
        const extra = kind === "boiler" && b.found ? `<text x="${cx}" y="${cy + 14}" text-anchor="middle" class="fptemp" style="font-size:${fs * 1.2}px">${b.kessel_ist != null ? `Kessel ${Math.round(b.kessel_ist)}°` : ""}</text>
            <text x="${cx}" y="${cy + 14 + fs * 1.1}" text-anchor="middle" class="fpsub" style="font-size:${fs * 0.8}px;${b.burner ? "fill:#e8590c;font-weight:600" : ""}">${b.online ? (b.burner ? "Brenner läuft" : "Brenner aus") : "keine Daten"}${h.storage && h.storage.wood_on ? " · Holz brennt" : ""}</text>`
          : kind === "tank" && e.level != null ? `<text x="${cx}" y="${cy + 14}" text-anchor="middle" class="fptemp" style="font-size:${fs * 1.2}px">${Math.round(e.level).toLocaleString("de-DE")} l</text>
            <text x="${cx}" y="${cy + 14 + fs * 1.1}" text-anchor="middle" class="fpsub" style="font-size:${fs * 0.8}px">Heizöl${e.fill_pct != null ? ` · ${Math.round(e.fill_pct)} %` : ""}${e.reach_days ? ` · ~${e.reach_days} Tage` : ""}</text>` : "";
        inner = `<polygon points="${poly}" fill="url(#fpHatch)"/><text x="${cx}" y="${cy - (extra ? 8 : 0)}" text-anchor="middle" class="fpname fpunheated" style="font-size:${fs * 0.85}px">${esc(name)}</text>${extra}`;
      }
      // Heizkörper
      const rad = (r.radiators || []).map(([rx, ry, dir, len], k) => {
        const L = len || 44, heat = s && s.heating && !edit; const picked = edit && sel.type === "rad" && sel.f === fi && sel.r === i && sel.k === k;
        const col = picked ? "#1e88e5" : heat ? "#ff7a1a" : edit ? "#6b7178" : "#b9bfc6";
        const fins = Array.from({ length: Math.round(L / 6) }, (_, k) => dir === "v"
          ? `<line x1="${rx - 5}" y1="${ry - L / 2 + 3 + k * 6}" x2="${rx + 5}" y2="${ry - L / 2 + 3 + k * 6}" stroke="#fff" stroke-width="1.2" opacity=".7"/>`
          : `<line x1="${rx - L / 2 + 3 + k * 6}" y1="${ry - 5}" x2="${rx - L / 2 + 3 + k * 6}" y2="${ry + 5}" stroke="#fff" stroke-width="1.2" opacity=".7"/>`).join("");
        const body = dir === "v" ? `<rect x="${rx - 6}" y="${ry - L / 2}" width="12" height="${L}" rx="3" fill="${col}"/>` : `<rect x="${rx - L / 2}" y="${ry - 6}" width="${L}" height="12" rx="3" fill="${col}"/>`;
        const waves = heat ? [0, 1, 2].map((k) => dir === "v"
          ? `<path d="M${rx + (rx > cx ? -12 : 12)} ${ry - 10 + k * 10} q ${rx > cx ? -5 : 5} -3 0 -6" stroke="#ff9a4a" stroke-width="2" fill="none" class="fpwave" style="animation-delay:${k * 0.3}s"/>`
          : `<path d="M${rx - 12 + k * 12} ${ry + (ry > cy ? -12 : 12)} c -4 ${ry > cy ? -4 : 4} 4 ${ry > cy ? -8 : 8} 0 ${ry > cy ? -12 : 12}" stroke="#ff9a4a" stroke-width="2" fill="none" class="fpwave" style="animation-delay:${k * 0.3}s"/>`).join("") : "";
        const grab = edit ? (dir === "v" ? `<rect x="${rx - 14}" y="${ry - L / 2 - 8}" width="28" height="${L + 16}" fill="transparent"/>` : `<rect x="${rx - L / 2 - 8}" y="${ry - 14}" width="${L + 16}" height="28" fill="transparent"/>`) : "";
        return edit ? `<g data-fpd="rad" data-ref="${fi},${i},${k}" data-x="${rx}" data-y="${ry}" style="cursor:grab;touch-action:none">${grab}${body}${fins}</g>` : `${body}${fins}${waves}`; }).join("");
      // Klimaanlage an der oberen Wand
      const u = r.area && acByRoom[r.area];
      const ac = u ? (() => { const ax = r.ac_at ? r.ac_at[0] : cx, ay = r.ac_at ? r.ac_at[1] : y0 + 14; const run = !!u.reason && !["manual", "foreign"].includes(u.reason) && !edit;
        const picked = edit && sel.type === "ac" && sel.f === fi && sel.r === i;
        const col = picked ? "#1e88e5" : u.mode === "cool" && run ? "#2b9af9" : run ? "#ff7a1a" : "#9aa1a9";
        const L = r.ac_len || 60, rot = r.ac_rot || 0, side = rot % 180 !== 0;
        // drawn lying, air outlet below; rotated in 90° steps around its centre
        const body = `<g transform="translate(${ax} ${ay}) rotate(${rot})"><rect x="${-L / 2}" y="-8" width="${L}" height="16" rx="5" fill="#fff" stroke="${col}" stroke-width="2"/><line x1="${-L / 2 + 8}" y1="3" x2="${L / 2 - 8}" y2="3" stroke="${col}" stroke-width="2"/>${edit ? `<path d="M-5 12 l5 5 l5 -5" stroke="${col}" stroke-width="2" fill="none"/>` : ""}${run ? `<g><path d="M${-L / 4} 12 l0 8 M0 12 l0 10 M${L / 4} 12 l0 8" stroke="${col}" stroke-width="2" class="fpwave"/></g>` : ""}</g>`;
        if (edit) { const hw = (side ? 16 : L) / 2 + 8, hh = (side ? L : 16) / 2 + 8;
          return `<g data-fpd="ac" data-ref="${fi},${i}" data-x="${ax}" data-y="${ay}" style="cursor:grab;touch-action:none"><rect x="${ax - hw}" y="${ay - hh}" width="${hw * 2}" height="${hh * 2}" fill="transparent"/>${body}</g>`; }
        const lbl = `${u.power_now ? `${Math.round(u.power_now)} W` : run ? "läuft" : "aus"}`;
        return `${body}${side ? `<text x="${ax}" y="${ay - L / 2 - 6}" text-anchor="middle" class="fpsub" style="font-size:${fs * 0.72}px">${lbl}</text>`
          : `<text x="${ax + L / 2 + 6}" y="${ay + 4}" class="fpsub" style="font-size:${fs * 0.72}px">${lbl}</text>`}`; })() : "";
      const roomSel = edit && sel.type === "room" && sel.f === fi && sel.r === i
        ? `<polygon points="${poly}" fill="none" stroke="#1e88e5" stroke-width="10" clip-path="url(#fpc-${(fl.id || "f").replace(/[^a-z0-9]/gi, "")}-${i})"/>` : "";
      return `<g ${act}>${inner}${roomSel}${rad}${ac}</g>`;
    }).join("");
    const walls = fl.rooms.map((r) => `<polygon points="${r.poly.map((p) => p.join(",")).join(" ")}" fill="none" stroke="var(--ink)" stroke-width="${this._floorplanData().custom ? 4 : 2}" stroke-linejoin="round" opacity=".8"/>`).join("");
    const extras = (fl.extras || []).map((x) => x.type === "stairs"
      ? `<g opacity=".55"><rect x="${x.x}" y="${x.y}" width="${x.w}" height="${x.h}" fill="none" stroke="var(--ink)" stroke-width="1.5"/>${Array.from({ length: 7 }, (_, k) => `<line x1="${x.x}" y1="${x.y + (k + 1) * x.h / 8}" x2="${x.x + x.w}" y2="${x.y + (k + 1) * x.h / 8}" stroke="var(--ink)" stroke-width="1"/>`).join("")}<text x="${x.x + x.w / 2}" y="${x.y + x.h + 13}" text-anchor="middle" class="fpsub" style="font-size:10px">Stiege</text></g>`
      : x.type === "chimney" ? `<g><rect x="${x.x - 14}" y="${x.y - 26}" width="28" height="52" rx="3" fill="#8d949c"/><circle cx="${x.x}" cy="${x.y - 11}" r="7" fill="#3a3d41"/><circle cx="${x.x}" cy="${x.y + 11}" r="7" fill="#3a3d41"/></g>`
      : x.type === "slope" ? `<rect x="${x.x}" y="${x.y}" width="${x.w}" height="${x.h}" fill="url(#fpSlope)"/>`
      : x.type === "door" ? `<line x1="${x.x1}" y1="${x.y1}" x2="${x.x2}" y2="${x.y2}" stroke="var(--card)" stroke-width="6"/>` : "").join("");
    return `<svg viewBox="${vb.join(" ")}" class="fpimg ${compact ? "fpsmall" : ""}" role="img" aria-label="Grundriss ${esc(fl.name)}">
      <defs><pattern id="fpHatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="8" height="8" fill="var(--card2)"/><line x1="0" y1="0" x2="0" y2="8" stroke="var(--line)" stroke-width="3"/></pattern>
        <pattern id="fpSlope" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)"><line x1="0" y1="0" x2="0" y2="6" stroke="#9aa1a9" stroke-width="1.2" opacity=".5"/></pattern></defs>
      ${roomsSvg}${extras}${walls}
    </svg>`;
  }

  _planPage() {
    const fp = this._floorplanData();
    return `<div id="plan-live">${this._planLive()}</div>
      ${this.isAdmin && !this.st.fpEdit ? `<div class="card"><span class="h2">Grundriss einrichten</span>
        <p class="sub">${fp.custom ? "Dein gezeichneter Grundriss ist hinterlegt." : "Noch kein gezeichneter Grundriss – die Räume erscheinen als Kacheln je Etage."} Der Grundriss wird nur in deinem Home Assistant gespeichert, nicht im öffentlichen SmartHeat-Code.</p>
        <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-top:8px">
          <button class="btn" data-act="fpedit">${icon("move", 16)} Heizkörper &amp; Klimaanlagen verschieben</button>
          <label class="btn ghost">Grundriss-Datei laden (.json)<input type="file" accept=".json,application/json" data-act="fpimport" style="display:none"></label>
          ${fp.custom ? `<button class="btn ghost" data-act="fpexport">Datei sichern</button><button class="btn ghost" data-act="fpclear">Entfernen</button>` : ""}
        </div></div>` : ""}`;
  }

  _planLive() {
    if (this.st.fpEdit && this.fpDraft) return this._planEditLive();
    const fp = this._floorplanData();
    const legend = `<div class="fplegend"><span><i style="background:${tempColor(17)}"></i>kühl</span><span><i style="background:${tempColor(20)}"></i>angenehm</span><span><i style="background:${tempColor(23)}"></i>warm</span>
      <span><i style="background:#ff7a1a"></i>Heizkörper heizt</span><span><i style="border:2px dashed #2b9af9;background:none"></i>Fenster offen</span><span><i class="fphatch"></i>unbeheizt</span></div>`;
    return `${legend}${fp.floors.map((f) => `<div class="card"><span class="h2">${esc(f.name)}</span><div class="syswrap">${this._planSvg(f)}</div></div>`).join("")}
      <p class="hint">Auf einen Raum tippen öffnet ihn. Farbe = Raumtemperatur.</p>`;
  }

  _planEditLive() {
    const d = this.fpDraft; const sel = this.fpSel || {};
    const room = sel.f != null ? d.floors[sel.f].rooms[sel.r] : null;
    const rname = room ? (room.label || (room.area ? this.area(room.area).name : "")) : "";
    let tools = `<span class="sub">Ziehen verschiebt. Antippen wählt aus – dann drehen, länger/kürzer machen oder löschen. Raum antippen, um dort einen Heizkörper hinzuzufügen.</span>`;
    if (sel.type === "rad") tools = `<b>Heizkörper im Raum ${esc(rname)}</b>
      <button class="pill" data-act="fptool" data-t="rot">⟳ Drehen</button><button class="pill" data-act="fptool" data-t="long">＋ Länger</button>
      <button class="pill" data-act="fptool" data-t="short">－ Kürzer</button><button class="pill" data-act="fptool" data-t="del">Löschen</button>`;
    else if (sel.type === "ac") tools = `<b>Klimaanlage im Raum ${esc(rname)}</b> <span class="sub">an die Wand ziehen · der Pfeil zeigt, wohin sie bläst</span>
      <button class="pill" data-act="fptool" data-t="rot">⟳ Drehen</button><button class="pill" data-act="fptool" data-t="long">＋ Länger</button>
      <button class="pill" data-act="fptool" data-t="short">－ Kürzer</button><button class="pill" data-act="fptool" data-t="reset">Zurücksetzen</button>`;
    else if (sel.type === "room") tools = `<b>${esc(rname)}</b> <button class="pill" data-act="fptool" data-t="add">＋ Heizkörper hinzufügen</button>`;
    return `<div class="card fpbar"><div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap"><span class="h2" style="flex:1;min-width:200px">Grundriss bearbeiten</span>
        <button class="btn ghost" data-act="fpcancel">Abbrechen</button><button class="btn" data-act="fpsave">Speichern</button></div>
        <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:8px;min-height:34px">${tools}</div></div>
      ${d.floors.map((f, fi) => `<div class="card"><span class="h2">${esc(f.name)}</span><div class="syswrap">${this._planSvg(f, false, fi)}</div></div>`).join("")}`;
  }

  _fpBindDrag(root) {
    root.querySelectorAll("[data-fpd]").forEach((el) => el.addEventListener("pointerdown", (ev) => {
      ev.preventDefault(); ev.stopPropagation();
      const svg = el.ownerSVGElement; const toSvg = (e) => { const p = svg.createSVGPoint(); p.x = e.clientX; p.y = e.clientY; return p.matrixTransform(svg.getScreenCTM().inverse()); };
      const p0 = toSvg(ev); let dx = 0, dy = 0;
      el.setPointerCapture(ev.pointerId); el.style.cursor = "grabbing";
      const move = (e) => { const p = toSvg(e); dx = p.x - p0.x; dy = p.y - p0.y; el.setAttribute("transform", `translate(${dx} ${dy})`); };
      const up = () => {
        el.removeEventListener("pointermove", move); el.removeEventListener("pointerup", up); el.removeEventListener("pointercancel", up);
        const ref = el.dataset.ref.split(",").map(Number); const room = this.fpDraft.floors[ref[0]].rooms[ref[1]];
        const moved = Math.hypot(dx, dy) > 2;
        if (el.dataset.fpd === "rad") {
          if (moved) { const r = room.radiators[ref[2]]; r[0] = Math.round(r[0] + dx); r[1] = Math.round(r[1] + dy); }
          this.fpSel = { type: "rad", f: ref[0], r: ref[1], k: ref[2] };
        } else {
          if (moved) room.ac_at = [Math.round(+el.dataset.x + dx), Math.round(+el.dataset.y + dy)];
          this.fpSel = { type: "ac", f: ref[0], r: ref[1] };
        }
        this._fpJust = Date.now(); this._fpRedraw();
      };
      el.addEventListener("pointermove", move); el.addEventListener("pointerup", up); el.addEventListener("pointercancel", up);
    }));
  }

  _fpRedraw() {
    const g = this.shadowRoot.querySelector("#plan-live");
    if (g) { g.innerHTML = this._planLive(); this._bind(g); this._fpBindDrag(g); }
  }

  _systemExtra(b) {
    if (!b.found) return "";
    const v = (x, u = "°C", d = 1) => (x == null ? "–" : `${Number(x).toLocaleString("de-DE", { maximumFractionDigits: d })}${u ? " " + u : ""}`);
    return `<div class="card"><span class="h2">Regler-Einstellungen &amp; Zähler</span>
      <p class="sub">Direkt aus dem Bedienmodul (BM8) und dem Kesselregler (E6) gelesen – SmartHeat verstellt nichts.</p>
      <div class="kv" style="margin-top:10px">
        <div><div class="k">Betriebsart (Bedienmodul)</div><div class="v">${esc(b.program || "–")}</div><div class="sub">${b.program && !b.program_auto ? (b.program_off ? "<b class='warnc'>Heizkreis heizt so nicht</b>" : "kein Zeitprogramm – dauerhaft") : "Zeitprogramm aktiv"}</div></div>
        <div><div class="k">Heizbetrieb</div><div class="v">${b.mode ? (b.mode === "Absenkbetrieb" ? "☾ Absenkung" : "☀ Heizbetrieb") : "–"}</div><div class="sub">${b.raum_soll_aktuell != null ? `wirksamer Raum-Soll ${v(b.raum_soll_aktuell, "°")} (inkl. Drehknopf)` : ""}</div></div>
        <div><div class="k">Heizkurve</div><div class="v">${v(b.heizkurve, "", 2)}</div></div>
        <div><div class="k">Heizgrenze Tag / Nacht</div><div class="v">${v(b.heizgrenze_tag, "°")} / ${v(b.heizgrenze_nacht, "°")}</div><div class="sub">darüber bleibt der Heizkreis aus</div></div>
        <div><div class="k">Raum-Soll / Absenkung (BM8)</div><div class="v">${v(b.raum_soll_1, "°")} / ${v(b.raum_soll_absenk, "°")}</div></div>
        <div><div class="k">Warmwasser-Soll (Kessel)</div><div class="v">${b.ww_soll != null && b.ww_soll <= 15 ? "aus" : v(b.ww_soll, "°")}</div><div class="sub">${b.dhw_active === false ? "Ladung gesperrt – Zeitprogramm" : b.dhw_active ? "Ladung frei" : ""} · gilt am Kesselregler, nicht am Bedienmodul</div></div>
        <div><div class="k">Kessel-Anforderung Heizkreis</div><div class="v">${v(b.kessel_anforderung)}</div><div class="sub">Vorlauf-Soll + Abstand</div></div>
        <div><div class="k">Feststoff-Rücklauf</div><div class="v">${v(b.e6_fuehler_17)}</div><div class="sub">Leitung vom Speicher zurück zum Holzofen</div></div>
        <div><div class="k">Holzofen heizt</div><div class="v">${b.wood_on == null ? "–" : b.wood_on ? "ja" : "nein"}</div><div class="sub">${b.wood_on ? "Pumpe läuft – Ölbrenner gesperrt" : b.wood_on === false ? "Ölbrenner freigegeben" : "Signal vom Kesselregler"}</div></div>
        <div><div class="k">Brenner gesamt</div><div class="v">${b.brenner_laufzeit != null ? `${Math.round(b.brenner_laufzeit).toLocaleString("de-DE")} h` : "–"}</div><div class="sub">${b.brenner_starts != null ? `${Math.round(b.brenner_starts).toLocaleString("de-DE")} Starts` : ""} · seit Start des CAN-Dienstes</div></div>
        <div><div class="k">Öl gesamt (Brenner)</div><div class="v">${b.oel != null ? `${num(b.oel)} l` : "–"}</div><div class="sub">seit Start des CAN-Dienstes</div></div>
        <div><div class="k">Uhr der Heizung</div><div class="v">${b.uhr_abweichung == null ? "–" : Math.abs(b.uhr_abweichung) < 2 ? "stimmt" : `${b.uhr_abweichung > 0 ? "+" : ""}${Math.round(b.uhr_abweichung)} min`}</div><div class="sub">${b.uhr_abweichung != null && Math.abs(b.uhr_abweichung) >= 5 ? "<b class='warnc'>am Bedienmodul stellen – sonst verschieben sich die Heizzeiten</b>" : "Abweichung zur Home-Assistant-Zeit"}</div></div>
      </div></div>`;
  }

  /* -------------------------------------------------------------- Heizsystem (Zeichnung) */
  _system() { return `<div id="sys-live">${this._systemLive()}</div>`; }

  /* Zeichnung + Zustands-Plaketten; nutzt nur this.status und this.config (auch von der Dashboard-Karte) */
  _systemDrawing() {
    const h = this.status.house || {}; const b = h.boiler || {}; const sto = h.storage || {}; const e = h.energy || {};
    const s = this.config.settings;
    const T = (v, dec = 0) => (v == null || isNaN(v) ? "–" : `${Number(v).toLocaleString("de-DE", { maximumFractionDigits: dec, minimumFractionDigits: dec })}°`);
    const on = b.found && b.online;
    const burner = on && b.burner, pump = on && b.pump, wood = !!sto.wood_on, rod = !!(h.pv && h.pv.rod_on);
    const top = sto.top ?? b.ww_ist, bottom = sto.bottom;
    const boilerT = b.kessel_ist, flowT = b.vorlauf_ist, woodT = b.feststoffkessel != null && b.feststoffkessel > -30 ? b.feststoffkessel : null;
    const woodRet = b.e6_fuehler_17 != null && b.e6_fuehler_17 > -30 ? b.e6_fuehler_17 : null;
    // the stove's circulation pump runs exactly while the oil boiler is locked (bus service "Holzofen heizt")
    const woodPump = on && b.wood_on != null ? !!b.wood_on : wood;
    const pipe = (d, t, moving, w = 9) => `<path d="${d}" fill="none" stroke="#5f6670" stroke-width="${w + 4}" stroke-linecap="round" stroke-linejoin="round" opacity=".25"/>
      <path d="${d}" fill="none" stroke="${waterColor(t)}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"/>
      ${moving ? `<path d="${d}" fill="none" stroke="#fff" stroke-width="2.5" stroke-linecap="round" class="sysflow" opacity=".85"/>` : ""}`;
    const flame = (x, y, sc = 1) => `<g transform="translate(${x} ${y}) scale(${sc})"><g class="sysflame">
      <path d="M0 0 C -22 -18 -14 -42 2 -62 C 4 -44 22 -36 18 -14 C 16 -4 8 2 0 0 Z" fill="#ff7a1a"/>
      <path d="M2 -4 C -8 -14 -4 -30 4 -40 C 6 -28 14 -22 11 -10 C 9 -4 6 -2 2 -4 Z" fill="#ffd34d"/></g></g>`;
    const label = (x, y, title, value, sub, anchor = "start") => `<text x="${x}" y="${y}" text-anchor="${anchor}" class="syslbl">${title}</text>
      <text x="${x}" y="${y + 22}" text-anchor="${anchor}" class="sysval">${value}</text>${sub ? `<text x="${x}" y="${y + 40}" text-anchor="${anchor}" class="syssub">${sub}</text>` : ""}`;
    const led = (x, y, lit, col, txt) => `<circle cx="${x}" cy="${y}" r="6" fill="${lit ? col : "#9aa1a9"}" ${lit ? `class="sysled"` : ""}/><text x="${x + 11}" y="${y + 4}" class="sysled-t">${txt}</text>`;
    const tankLevel = e.fill_pct != null ? Math.max(0, Math.min(1, e.fill_pct / 100)) : null;   // needs the tank size (Einstellungen → Energie)
    const mixArrow = b.mixer === "warmer" ? "▲ wärmer" : b.mixer === "colder" ? "▼ kälter" : "";
    const state = [
      !b.found ? `<span class="badge">Kessel nicht verbunden – nur Speicher und Holzofen</span>` : !on ? `<span class="badge warnb">Keine Daten vom Kessel</span>` : "",
      b.mixer_alarm ? `<span class="badge badb">Mischer reagiert nicht</span>` : "", b.error ? `<span class="badge badb" title="${esc(b.error_hint || "")}">${esc(b.error)}</span>` : "",
      burner ? `<span class="badge warnb">Ölbrenner läuft</span>` : on ? `<span class="badge">Ölbrenner aus</span>` : "",
      wood ? `<span class="badge warnb">Holzofen brennt</span>` : "",
      b.wood_refill ? `<span class="badge badb">Holz nachlegen</span>` : "",
      pump ? `<span class="badge ok">Heizkreis läuft</span>` : on ? `<span class="badge">Heizkreis aus</span>` : "",
      rod ? `<span class="badge warnb">Heizstab an (Sonnenstrom)</span>` : "",
      on && b.dhw_active === false ? `<span class="badge">Warmwasser-Ladung gesperrt (Zeitprogramm)</span>` : on && b.dhw_active ? `<span class="badge ok">Warmwasser-Ladung frei</span>` : "",
      on && b.program && !b.program_auto ? `<span class="badge ${b.program_off ? "warnb" : ""}">Bedienmodul: ${esc(b.program)}</span>` : "",
      on && b.mode ? `<span class="badge">${b.mode === "Absenkbetrieb" ? "☾ Absenkbetrieb" : "☀ Heizbetrieb"}</span>` : "",
    ].filter(Boolean).join(" ");
    const svg = `<svg viewBox="0 0 1000 640" class="sysimg" role="img" aria-label="Heizsystem">
      <defs>
        <linearGradient id="sysTank" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${waterColor(top)}"/><stop offset="1" stop-color="${waterColor(bottom ?? top)}"/></linearGradient>
        <linearGradient id="sysCab" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#eef0f3"/><stop offset=".5" stop-color="#fbfbfc"/><stop offset="1" stop-color="#e6e9ed"/></linearGradient>
        <radialGradient id="sysGlow"><stop offset="0" stop-color="#ffb347" stop-opacity=".9"/><stop offset="1" stop-color="#ff5a1a" stop-opacity="0"/></radialGradient>
      </defs>

      <!-- Außen -->
      <g transform="translate(978 18)"><rect x="-6" y="0" width="12" height="54" rx="6" fill="#fff" stroke="#9aa1a9"/><circle cx="0" cy="62" r="11" fill="${tempColor(h.outdoor_temp ?? 10)}" stroke="#9aa1a9"/>
        <rect x="-2.5" y="${Math.max(6, 50 - ((h.outdoor_temp ?? 0) + 15) * 1.2)}" width="5" height="${Math.min(48, Math.max(2, ((h.outdoor_temp ?? 0) + 15) * 1.2))}" fill="${tempColor(h.outdoor_temp ?? 10)}"/></g>
      ${label(958, 28, "Außen", T(h.outdoor_temp, 1), "", "end")}

      <!-- Bedienmodul (Wohnzimmer) -->
      ${on && (b.program || b.mode) ? `<g transform="translate(690 22)"><rect width="150" height="62" rx="8" fill="#f3f4f6" stroke="#b9bec5"/><circle cx="128" cy="31" r="13" fill="#e0e3e7" stroke="#9aa1a9"/>
        <text x="10" y="18" class="syssub">Bedienmodul</text><text x="10" y="37" class="sysled-t" style="font-size:14px;font-weight:600">${esc(b.program || "–")}</text>
        <text x="10" y="54" class="sysled-t" style="fill:${b.mode === "Absenkbetrieb" ? "#5c6bc0" : "#e8590c"}">${b.mode === "Absenkbetrieb" ? "☾ Absenkbetrieb" : b.mode ? "☀ Heizbetrieb" : ""}</text></g>` : ""}
      <!-- Holzofen links -->
      <rect x="112" y="70" width="26" height="190" fill="#6b6f75"/><rect x="104" y="62" width="42" height="14" rx="3" fill="#575b60"/>
      <rect x="50" y="250" width="150" height="270" rx="12" fill="#3a3d41"/><rect x="44" y="244" width="162" height="16" rx="5" fill="#2c2e31"/>
      <rect x="72" y="300" width="106" height="110" rx="10" fill="${wood ? "#2a1408" : "#1d1f22"}" stroke="#6b6f75" stroke-width="3"/>
      ${wood ? `<ellipse cx="125" cy="380" rx="52" ry="36" fill="url(#sysGlow)"/>${flame(110, 400, 0.9)}${flame(140, 402, 0.7)}` : `<rect x="88" y="388" width="74" height="10" rx="4" fill="#4a3b2e"/>`}
      <rect x="72" y="430" width="106" height="60" rx="6" fill="#2f3235"/><rect x="85" y="452" width="80" height="8" rx="4" fill="#45494e"/>
      <rect x="60" y="520" width="14" height="22" fill="#2c2e31"/><rect x="176" y="520" width="14" height="22" fill="#2c2e31"/>
      ${label(125, 572, "Holzofen", woodT != null ? T(woodT) : "–", wood ? "brennt – lädt den Speicher" : "aus", "middle")}

      <!-- Holzofen: oben Vorlauf in den Speicher, unten Rücklauf mit Umwälzpumpe zurück zum Ofen -->
      ${pipe("M200 300 H322", woodT, woodPump)}${pipe("M322 480 H200", woodRet, woodPump)}
      <circle cx="262" cy="480" r="15" fill="#d23b3b" stroke="#7b1f1f" stroke-width="2"/>
      <g transform="translate(262 480)"><path d="M7 -8 L-9 0 L7 8 Z" fill="#fff" ${woodPump ? `class="syspump"` : ""}/></g>
      <text x="212" y="288" class="syssub">Vorlauf ${T(woodT)}</text>
      <text x="212" y="510" class="syssub">Rücklauf ${T(woodRet)}</text>
      <text x="212" y="526" class="syssub">${woodPump ? "Pumpe läuft" : "Pumpe aus"}</text>

      <!-- Heizschrank -->
      <rect x="300" y="30" width="370" height="565" rx="16" fill="url(#sysCab)" stroke="#b9bec5" stroke-width="2"/>
      <rect x="318" y="46" width="334" height="88" rx="10" fill="#dfe3e8" stroke="#c4c9cf"/>
      <rect x="334" y="60" width="118" height="58" rx="6" fill="#18242e"/>
      <text x="393" y="84" text-anchor="middle" class="syslcd-s">KESSEL</text><text x="393" y="108" text-anchor="middle" class="syslcd">${boilerT != null ? Math.round(boilerT) + "°" : "--"}</text>
      ${led(475, 72, burner, "#ff7a1a", "Brenner")}${led(475, 96, pump, "#3cb371", "Pumpe")}${led(475, 120, on && !!b.dhw_active, "#2b9af9", "Warmwasser")}
      ${led(570, 72, wood, "#ff7a1a", "Holz")}${led(570, 96, rod, "#f5c400", "Heizstab")}${led(570, 120, !!(b.mixer_alarm || b.error), "#e53935", "Störung")}
      <rect x="316" y="148" width="338" height="432" rx="10" fill="#ffffff" stroke="#d3d7dc" stroke-dasharray="6 5"/>

      <!-- Pufferspeicher 220 l -->
      <rect x="322" y="166" width="128" height="396" rx="58" fill="url(#sysTank)" stroke="#8d949c" stroke-width="2"/>
      <rect x="336" y="180" width="18" height="368" rx="9" fill="#fff" opacity=".22"/>
      <text x="386" y="214" text-anchor="middle" class="systank">${T(top, 1)}</text><text x="386" y="232" text-anchor="middle" class="systank-s">oben</text>
      <text x="386" y="350" text-anchor="middle" class="systank-s">Speicher ${s.storage_volume || 220} l</text>
      <text x="386" y="372" text-anchor="middle" class="systank">${sto.kwh != null ? num(sto.kwh) + " kWh" : ""}</text>
      <text x="386" y="512" text-anchor="middle" class="systank">${T(bottom, 1)}</text><text x="386" y="530" text-anchor="middle" class="systank-s">unten</text>
      <!-- Heizstab -->
      <rect x="392" y="452" width="66" height="9" rx="4" fill="${rod ? "#ffcf33" : "#8d949c"}" ${rod ? `class="sysled"` : ""}/><rect x="450" y="446" width="14" height="21" rx="3" fill="#6b7178"/>
      <text x="470" y="461" class="syssub">Heizstab${rod ? " an" : ""}</text>

      <!-- Heizkreis: Mischer + Pumpe -->
      ${pipe("M450 200 H515", top, pump)}
      <path d="M515 186 L545 200 L515 214 Z M575 186 L545 200 L575 214 Z" fill="#7b828a"/><path d="M531 230 L545 200 L559 230 Z" fill="#7b828a"/>
      <circle cx="545" cy="200" r="6" fill="#4f565e"/>
      ${pipe("M575 200 H600", flowT, pump)}
      <circle cx="616" cy="200" r="17" fill="#d23b3b" stroke="#7b1f1f" stroke-width="2"/>
      <g transform="translate(616 200)"><path d="M-7 -8 L9 0 L-7 8 Z" fill="#fff" ${pump ? `class="syspump"` : ""}/></g>
      ${pipe("M633 200 H790", flowT, pump)}
      ${pipe("M790 252 H545 V230", b.vorlauf_ist != null ? b.vorlauf_ist - 10 : null, pump, 7)}
      ${pipe("M545 252 V262 H450", b.vorlauf_ist != null ? b.vorlauf_ist - 10 : null, false, 7)}
      ${mixArrow ? `<text x="545" y="176" text-anchor="middle" class="syssub">Mischer ${mixArrow}</text>` : `<text x="545" y="176" text-anchor="middle" class="syssub">Mischer</text>`}

      <!-- Frischwasser-Station (Plattenwärmetauscher) -->
      ${pipe("M450 300 H520", top, false, 7)}
      <rect x="520" y="284" width="40" height="76" rx="4" fill="#c9ced4" stroke="#8d949c"/>
      ${[0, 1, 2, 3, 4, 5].map((i) => `<line x1="524" y1="${292 + i * 11}" x2="556" y2="${292 + i * 11}" stroke="#9aa1a9" stroke-width="2"/>`).join("")}
      ${pipe("M560 300 H790", b.ww_ist ?? top, false, 7)}
      ${pipe("M612 346 H560", 12, false, 7)}<text x="620" y="351" class="syssub">Kaltwasser</text>
      <text x="466" y="378" class="syssub">Warmwasser-Wärmetauscher</text>
      ${on ? `<text x="466" y="394" class="syssub" style="font-weight:600;fill:${b.dhw_active ? "#1e88e5" : "#8d949c"}">${b.dhw_active ? "Ladung frei" : "Ladung gesperrt (Zeitprogramm)"}</text>` : ""}

      <!-- Ölkessel mit Brenner -->
      ${pipe("M470 430 H450", boilerT, burner, 8)}${pipe("M470 532 H450", bottom, burner, 8)}
      <rect x="470" y="400" width="150" height="160" rx="10" fill="#d5d9de" stroke="#8d949c" stroke-width="2"/>
      <rect x="490" y="430" width="78" height="70" rx="8" fill="${burner ? "#2a1408" : "#2b2f33"}"/>
      ${burner ? `<ellipse cx="529" cy="474" rx="40" ry="26" fill="url(#sysGlow)"/>${flame(522, 494, 0.75)}${flame(542, 496, 0.55)}` : ""}
      <rect x="620" y="440" width="34" height="50" rx="6" fill="#c0392b"/><rect x="626" y="448" width="22" height="8" rx="2" fill="#e57368"/>
      <text x="545" y="525" text-anchor="middle" class="syssub-d">Ölkessel</text>
      <text x="545" y="548" text-anchor="middle" class="sysval-d">${T(boilerT)}${b.kessel_soll != null ? ` <tspan class="syssub-d">Soll ${T(b.kessel_soll)}</tspan>` : ""}</text>
      ${pipe("M654 468 H735", null, false, 4)}

      <!-- Haus / Heizkreis -->
      <path d="M770 150 L880 92 L990 150 Z" fill="#c9653f"/><rect x="790" y="150" width="180" height="140" rx="4" fill="#fbf7f2" stroke="#d8cfc4"/>
      <rect x="840" y="214" width="80" height="44" rx="5" fill="#fff" stroke="#9aa1a9"/>${[0, 1, 2, 3, 4, 5].map((i) => `<rect x="${846 + i * 12}" y="219" width="8" height="34" rx="3" fill="${waterColor(pump ? flowT : 22)}"/>`).join("")}
      <text x="880" y="178" text-anchor="middle" class="syslbl">Räume</text>
      <text x="880" y="203" text-anchor="middle" class="sysval">${h.avg_temperature != null ? T(h.avg_temperature, 1) : "–"}</text>
      <text x="880" y="280" text-anchor="middle" class="syssub">${h.rooms_heating ? `${h.rooms_heating} ${h.rooms_heating === 1 ? "Raum heizt" : "Räume heizen"}` : "kein Raum heizt"}</text>
      <text x="700" y="192" class="syssub">Vorlauf ${T(flowT)}${b.vorlauf_soll != null ? ` · Soll ${T(b.vorlauf_soll)}` : ""}</text>
      <text x="700" y="272" class="syssub">Rücklauf</text>
      <!-- Wasserhahn -->
      <path d="M790 300 h26 a10 10 0 0 1 10 10 v14 h-8 v-10 h-28 Z" fill="#9aa1a9"/><path d="M790 340 h36" stroke="#9aa1a9" stroke-width="6"/>
      <text x="836" y="312" class="syslbl">Warmwasser</text><text x="836" y="334" class="sysval">${T(b.ww_ist ?? top)}</text>
      ${b.ww_soll != null ? `<text x="836" y="352" class="syssub">Soll ${T(b.ww_soll)}</text>` : ""}

      <!-- Öltank -->
      <rect x="735" y="410" width="230" height="150" rx="30" fill="#efe8d6" stroke="#b5a885" stroke-width="2"/>
      ${tankLevel != null ? `<clipPath id="sysOil"><rect x="737" y="412" width="226" height="146" rx="28"/></clipPath><rect x="737" y="${412 + 146 * (1 - tankLevel)}" width="226" height="${146 * tankLevel}" fill="#c9a94e" opacity=".55" clip-path="url(#sysOil)"/>` : ""}
      <text x="850" y="462" text-anchor="middle" class="syslbl">Heizöl</text>
      <text x="850" y="490" text-anchor="middle" class="sysval">${e.level != null ? Math.round(e.level).toLocaleString("de-DE") + " l" : "–"}</text>
      <text x="850" y="512" text-anchor="middle" class="syssub">${e.fill_pct != null ? `${Math.round(e.fill_pct)} % voll · ` : ""}${e.today != null ? `heute ${num(e.today)} l` : ""}${e.reach_days ? ` · reicht ~${e.reach_days} Tage` : ""}</text>
      ${e.refill_litres != null ? `<text x="850" y="532" text-anchor="middle" class="syssub">passen noch ~${e.refill_litres.toLocaleString("de-DE")} l hinein</text>` : e.level != null && e.tank_litres == null ? `<text x="850" y="532" text-anchor="middle" class="syssub">Tankgröße unter Einstellungen → Energie eintragen</text>` : ""}
      <text x="485" y="618" text-anchor="middle" class="syslbl">Heizschrank · 220 l Pufferspeicher</text>
    </svg>`;
    return { state, svg };
  }

  _systemLive() {
    const { state, svg } = this._systemDrawing();
    const h = this.status.house || {}; const b = h.boiler || {}; const sto = h.storage || {};
    const t = b.today || {};
    return `<div class="stack">
      <div class="card"><div style="display:flex;gap:6px;flex-wrap:wrap">${state}</div>
        ${b.error && b.error_hint ? `<p class="sub" style="margin-top:8px"><b class="warnc">Was tun?</b> ${esc(b.error_hint)}</p>` : ""}
        <div class="syswrap">${svg}</div>
        <div class="kv" style="margin-top:12px">
          <div><div class="k">Ölbrenner heute</div><div class="v">${minutesText(t.burner_min)}</div><div class="sub">${b.brenner_starts_heute != null ? `${Math.round(b.brenner_starts_heute)} Starts · ` : ""}Heizkreis ${minutesText(t.heat_min)} · Speicher ${minutesText(t.ww_min)}</div></div>
          <div><div class="k">Holzofen heute</div><div class="v">${minutesText(sto.wood_min_today)}</div></div>
          <div><div class="k">Heizstab heute</div><div class="v">${minutesText(sto.rod_min_today)}</div></div>
          ${b.mischer_fahrten_heute != null ? `<div><div class="k">Mischer heute</div><div class="v">${Math.round(b.mischer_fahrten_heute)} Fahrten</div></div>` : ""}
          ${b.raum_ist != null ? `<div><div class="k">Bedienmodul Wohnzimmer</div><div class="v">${deg(b.raum_ist)}</div></div>` : ""}
        </div>
        <p class="hint" style="margin-top:10px">Auf dem Handy seitlich wischen. Leitungsfarbe = Wassertemperatur. Bewegte Linien: Hier fließt gerade Wasser (Pumpe, Brenner oder Holzofen an). Werte direkt vom Kessel (CAN-Bus) und von den Speicherfühlern.</p>
      </div>
      ${b.found ? this._boilerCard(b) : ""}
      ${this._systemExtra(b)}
    </div>`;
  }

  _boilerCard(b) {
    const t = b.today || {};
    const v = (x) => (x != null ? deg(x) : "–");
    const prog = b.online && (b.program || b.mode) ? ` <span class="badge ${b.program_off ? "warnb" : ""}">${esc(b.program || "")}${b.program && b.mode ? " · " : ""}${b.mode ? esc(b.mode) : ""}</span>` : "";
    const state = !b.online ? `<span class="badge warnb">keine Daten vom Kessel</span>`
      : `${b.burner ? `<span class="badge warnb">Brenner an</span>` : `<span class="badge">Brenner aus</span>`} ${b.pump ? `<span class="badge ok">Heizkreis läuft</span>` : `<span class="badge">Heizkreis aus</span>`}${b.dhw_active === false ? ` <span class="badge">Warmwasser-Ladung gesperrt (Zeitprogramm)</span>` : b.dhw_active ? ` <span class="badge ok">Warmwasser-Ladung frei</span>` : ""}${b.mixer ? ` <span class="badge">Mischer fährt ${b.mixer === "warmer" ? "wärmer" : "kälter"}</span>` : ""}`;
    const a = b.advice;
    return `<div class="card"><span class="h2">Kessel</span>
      <div style="margin-top:8px">${state}${prog}</div>
      ${b.mixer_alarm ? `<p class="sub warnc" style="margin-top:8px"><b>Mischer reagiert nicht:</b> Vorlauf ${v(b.vorlauf_ist)} statt ${v(b.vorlauf_soll)} seit über 30 Minuten.</p>` : ""}
      ${b.error ? `<p class="sub warnc" style="margin-top:8px"><b>Fehlermeldung:</b> ${esc(b.error)}</p>` : ""}
      <div class="kv" style="margin-top:12px">
        <div><div class="k">Kessel</div><div class="v ${b.burner ? "heat" : ""}">${v(b.kessel_ist)}</div><div class="sub">Soll ${v(b.kessel_soll)}${b.kessel_anforderung != null ? ` · Heizkreis will ${v(b.kessel_anforderung)}` : ""}</div></div>
        <div><div class="k">Vorlauf Heizkreis</div><div class="v">${v(b.vorlauf_ist)}</div><div class="sub">Soll ${v(b.vorlauf_soll)}</div></div>
        <div><div class="k">Warmwasser</div><div class="v">${v(b.ww_ist)}</div><div class="sub">Soll ${v(b.ww_soll)}</div></div>
        <div><div class="k">Außen (am Kessel)</div><div class="v">${v(b.aussen)}</div>${b.raum_ist != null ? `<div class="sub">Bedienmodul im Wohnzimmer misst ${v(b.raum_ist)}</div>` : ""}</div>
        ${b.feststoffkessel != null && b.feststoffkessel > -30 ? `<div><div class="k">Holzofen</div><div class="v">${v(b.feststoffkessel)}</div></div>` : ""}
        <div><div class="k">Brenner heute</div><div class="v">${minutesText(t.burner_min)}</div><div class="sub">${b.brenner_starts_heute != null ? `${Math.round(b.brenner_starts_heute)} Starts · ` : ""}Heizkreis ${minutesText(t.heat_min)} · nur Speicher/Warmwasser ${minutesText(t.ww_min)}</div></div>
        ${b.oel_heute != null ? `<div><div class="k">Öl heute (Brenner)</div><div class="v">${num(b.oel_heute)} l</div><div class="sub">aus der Brennerlaufzeit</div></div>` : ""}
        ${b.mischer_fahrten_heute != null ? `<div><div class="k">Mischer heute</div><div class="v">${Math.round(b.mischer_fahrten_heute)} Fahrten</div><div class="sub">${b.mischer_laufzeit_heute != null ? `Motor ${minutesText(b.mischer_laufzeit_heute)} gelaufen` : ""}</div></div>` : ""}
        ${b.circuit ? `<div><div class="k">Heizkreis läuft</div><div class="v">${b.circuit.start}–${b.circuit.end}</div><div class="sub">gelernt aus den letzten Tagen (Zeitprogramm Bedienmodul)</div></div>` : ""}
      </div>
      ${a ? `<p class="sub warnc" style="margin-top:12px">Die Räume wollen meist ab <b>${a.want} Uhr</b> warm werden, der Heizkreis startet aber erst um <b>${a.start} Uhr</b> (rund ${a.minutes} Minuten ohne Wärme). Stell die Heizzeit am Bedienmodul im Wohnzimmer auf etwa <b>${a.suggest} Uhr</b> vor – oder die Heizzeiten in SmartHeat später.</p>` : ""}
      ${b.plan && b.plan.groups.some((g) => g.periods.length) ? `<div style="margin-top:14px"><b>Empfohlene Heizzeiten für das Bedienmodul</b>
        <p class="sub" style="margin:4px 0 8px">Abgeleitet aus den Heizzeiten deiner Räume in SmartHeat, inklusive Vorheizen und Nachtabsenkung. Kürzere Pausen als 1,5 Stunden sind zusammengefasst, höchstens 3 Zeiten pro Tag.</p>
        <table class="data"><tr><th>Tage</th><th>Heizkreis an</th><th>Grund</th></tr>${b.plan.groups.map((g) => `<tr><td>${g.days}</td><td>${g.periods.length ? g.periods.map((p) => `${p.start}–${p.end}`).join(", ") : "aus"}</td><td class="sub">${g.periods.map((p) => p.first === p.last ? esc(p.first) : `ab ${esc(p.first)}, bis ${esc(p.last)}`).join(" · ")}</td></tr>`).join("")}</table>
        ${b.circuit ? `<p class="sub" style="margin-top:6px">Derzeit läuft der Heizkreis laut Kessel meist ${b.circuit.start}–${b.circuit.end} Uhr.</p>` : ""}</div>` : ""}
      ${this.isAdmin ? `<div class="rows" style="margin-top:12px"><span class="lbl">Ölmenge je Brennerstunde<small>Düse 0,50 gph bei 10 bar ≈ 2,26 l/h. Passt die Rechnung über mindestens 5 Tage zum Oilfox (±25 %), stimmt SmartHeat den Wert selbst darauf ab.</small></span><span><input type="number" min="0.5" max="10" step="0.01" data-act="gset" data-k="burner_lph" value="${this.config.settings.burner_lph ?? 2.26}"> l/h</span></div>` : ""}
      ${this.isAdmin ? `<div class="rows" style="margin-top:12px"><span class="lbl">Kesseldaten verwenden<small>Brennerzeiten, Außentemperatur, Holzofen und Meldungen aus dem CAN-Bus (olymp-can-mqtt). SmartHeat liest nur, es verstellt am Kessel nichts.</small></span><label class="switch"><input type="checkbox" data-act="gset" data-k="boiler_use" ${this.config.settings.boiler_use !== false ? "checked" : ""}><span></span></label></div>` : ""}
    </div>`;
  }

  _storageCard(sto) {
    const s = this.config.settings;
    const pct = (t) => Math.max(4, Math.min(100, ((t ?? 10) - 10) / 60 * 100));
    const col = (t) => tempColor(t == null ? 12 : 12 + (t - 20) / 45 * 13);
    let chart = `<div class="empty">Verlauf wird geladen …</div>`;
    if (this.storageStats && !this.storageStats.loading) {
      const d = this.storageStats.data || {};
      const series = [
        { name: "Unten", color: "var(--s1)", points: this._pts(d[s.storage_bottom_entity]) },
        { name: "Oben", color: "var(--s2)", points: this._pts(d[s.storage_top_entity]) },
      ].filter((x) => x.points.length);
      this.charts.stor = { series, unit: " °C", x0: this.storageStats.start, x1: this.storageStats.end };
      chart = series.length ? lineChart("stor", series, { x0: this.storageStats.start, x1: this.storageStats.end, unit: "°" })
        : `<div class="empty">Für diese Sensoren zeichnet Home Assistant keine Langzeitstatistik auf (state_class fehlt).</div>`;
    }
    const last = sto.last_hot ? new Date(sto.last_hot).toLocaleDateString("de-DE", { weekday: "short", day: "numeric", month: "numeric" }) : "noch nie gemessen";
    return `<div class="card"><span class="h2">Speicher</span>
      <div style="display:flex;gap:24px;align-items:center;flex-wrap:wrap;margin-top:12px">
        <div style="width:70px;height:150px;border-radius:35px;border:2px solid var(--line);position:relative;overflow:hidden;background:var(--card2)" title="oben ${num(sto.top)} °C · unten ${num(sto.bottom)} °C">
          <div style="position:absolute;left:0;right:0;top:0;height:50%;background:${col(sto.top)};opacity:${0.35 + pct(sto.top) / 160}"></div>
          <div style="position:absolute;left:0;right:0;bottom:0;height:50%;background:${col(sto.bottom)};opacity:${0.35 + pct(sto.bottom) / 160}"></div>
          <div style="position:absolute;top:18%;width:100%;text-align:center;font-weight:500">${num(sto.top)}°</div>
          <div style="position:absolute;bottom:18%;width:100%;text-align:center;font-weight:500">${num(sto.bottom)}°</div>
        </div>
        <div class="kv" style="flex:1;min-width:260px">
          <div><div class="k">Wärme im Speicher</div><div class="v">${sto.kwh != null ? num(sto.kwh) + " kWh" : "–"}</div><div class="sub">bei ${s.storage_volume} l${sto.type === "combi" ? " · Heizung und Warmwasser" : ""}</div></div>
          <div><div class="k">Gerade</div><div class="v ${sto.charging || sto.wood_on ? "heat" : ""}">${sto.wood_on ? "Holzofen heizt" : sto.charging ? (sto.wood_configured ? "Ölkessel lädt" : "Heizung lädt") : this.status.house.pv && this.status.house.pv.rod_on ? "Heizstab heizt" : "Ruhe"}</div><div class="sub">${sto.wood_on ? "" : sto.charging ? (sto.wood_configured ? "Temperatur steigt ohne Heizstab und Holzofen (geschätzt)" : "Ölkessel oder Holzofen – Temperatur steigt ohne Heizstab (geschätzt)") : ""}</div></div>
          <div><div class="k">Heute geladen</div><div class="v">${minutesText(sto.boiler_min_today)}</div><div class="sub">${sto.wood_configured ? "vom Ölkessel" : "von der Heizung"} (${sto.boiler_measured ? "Brennerlaufzeit" : "geschätzt"}) · Heizstab ${minutesText(sto.rod_min_today)}${sto.wood_configured ? ` · Holzofen ${minutesText(sto.wood_min_today)}` : ""}</div></div>
          ${sto.type === "dhw" && s.legionella_enabled ? `<div><div class="k">Legionellenschutz</div><div class="v ${sto.legionella_due ? "warnc" : "ok"}">${sto.legionella_due ? "fällig" : "erledigt"}</div><div class="sub">zuletzt ≥ ${s.legionella_temp} °C: ${last}</div></div>` : ""}
        </div>
      </div>
      <div class="section">Verlauf der letzten 48 Stunden</div>${chart}
    </div>`;
  }

  _energy() {
    const e = (this.status.house || {}).energy || {}; const pv = (this.status.house || {}).pv || {};
    if (!e.configured && !pv.enabled && !this.config.settings.rod_entity) return `<div class="card"><span class="h2">Energie</span><p class="sub">Wähle unter Einstellungen → Heizöl deine Tank-Sensoren (z. B. Oilfox) und richte „Sonnenstrom zum Heizen“ ein.</p>${this.isAdmin ? `<button class="btn" data-act="nav" data-view="settings" data-stab="cabinet">Zu den Einstellungen</button>` : ""}</div>`;
    const euro = (v) => (v == null ? "–" : v.toLocaleString("de-DE", { style: "currency", currency: "EUR" }));
    const days = (e.days || []).slice(-30);
    this.charts = {};
    const oilBars = days.map((d) => ({ label: new Date(d.date).toLocaleDateString("de-DE", { day: "numeric", month: "numeric" }), value: d.oil || 0 }));
    const hddBars = days.map((d) => ({ label: new Date(d.date).toLocaleDateString("de-DE", { day: "numeric", month: "numeric" }), value: d.hdd || 0 }));
    const pvBars = days.map((d) => ({ label: new Date(d.date).toLocaleDateString("de-DE", { day: "numeric", month: "numeric" }), value: (d.pv_wh || 0) / 1000 }));
    this.charts.oil = { bars: oilBars, fmt: (v) => `${num(v)} l` }; this.charts.hdd = { bars: hddBars, fmt: (v) => `${num(v)} Gradtage` }; this.charts.pvb = { bars: pvBars, fmt: (v) => `${num(v)} kWh` };
    const sto = (this.status.house || {}).storage || {};
    if (sto.configured && !this.storageStats) this._loadStorageStats();
    const boiler = (this.status.house || {}).boiler || {};
    return `<div class="stack">
      ${boiler.found ? this._boilerCard(boiler) : ""}
      ${sto.configured ? this._storageCard(sto) : ""}
      ${e.configured ? `<div class="card"><span class="h2">Heizöl</span>
        <div class="kv" style="margin-top:12px">
          <div><div class="k">Im Tank</div><div class="v">${e.level != null ? Math.round(e.level).toLocaleString("de-DE") + " l" : "–"}${e.fill_pct != null ? ` <span class="sub">(${Math.round(e.fill_pct)} % von ${Math.round(e.tank_litres).toLocaleString("de-DE")} l)</span>` : ""}</div>${e.level_now != null && e.level_gauge != null ? `<div class="sub">Oilfox zuletzt ${Math.round(e.level_gauge).toLocaleString("de-DE")} l, seither laut Brenner verbraucht</div>` : ""}</div>
          <div><div class="k">Nachfüllen</div><div class="v">${e.refill_litres != null ? `~${e.refill_litres.toLocaleString("de-DE")} l` : "–"}</div><div class="sub">${e.refill_litres != null ? `passen bis ${this.config.settings.oil_tank_fill_pct || 95} % hinein${e.refill_cost ? ` · ca. ${e.refill_cost.toLocaleString("de-DE")} €` : ""}` : "Tankgröße unter Einstellungen → Energie eintragen"}</div></div>
          <div><div class="k">Reicht bei diesem Wetter</div><div class="v">${e.reach_days ? `~${e.reach_days} Tage` : "wird gelernt"}</div>${e.reach_date ? `<div class="sub">bis ca. ${new Date(e.reach_date).toLocaleDateString("de-DE", { day: "numeric", month: "long" })}</div>` : ""}</div>
          <div><div class="k">Heute</div><div class="v">${num(e.today)} l</div>${e.source === "burner" ? `<div class="sub">aus der Brennerlaufzeit (${num(e.burner_lph)} l/h)</div>` : ""}</div>
          <div><div class="k">Dieser Monat</div><div class="v">${num(e.month)} l</div><div class="sub">${euro(e.month_cost)}</div></div>
          <div><div class="k">Heizsaison (ab Juli)</div><div class="v">${Math.round(e.season || 0).toLocaleString("de-DE")} l</div><div class="sub">${euro(e.season_cost)} · ${Math.round(e.season_kwh || 0).toLocaleString("de-DE")} kWh</div></div>
          <div><div class="k">Verbrauch je Gradtag</div><div class="v">${e.litres_per_hdd != null ? num(e.litres_per_hdd) + " l" : "–"}</div><div class="sub">wetterbereinigt – je kleiner, desto sparsamer</div></div>
          ${e.forecast_litres != null ? `<div><div class="k">Nächste ${e.forecast_days} Tage</div><div class="v">≈ ${num(e.forecast_litres)} l</div><div class="sub">${euro(e.forecast_cost)} · laut Wettervorhersage</div></div>` : ""}
        </div>
        ${e.source === "burner" ? this._oilCheck(e) : ""}
        ${this._outlookStrip()}
        ${e.refills && e.refills.length ? `<p class="hint" style="margin-top:12px">Letzte Befüllungen: ${e.refills.map((r) => `${new Date(r.date).toLocaleDateString("de-DE")} (${r.litres.toLocaleString("de-DE")} l)`).join(", ")}</p>` : ""}</div>
      <div class="card"><span class="h2">Ölverbrauch pro Tag</span><p class="sub">Letzte 30 Tage. Oilfox misst nur wenige Male am Tag – einzelne Tage können daher schwanken.</p>${barChart("oil", oilBars, { unit: " l", emptyText: "Noch keine Verbrauchsdaten – kommt mit den nächsten Messungen." })}</div>
      <div class="card"><span class="h2">Kälte pro Tag (Heizgradtage)</span><p class="sub">Je kälter es draußen ist, desto höher der Balken. So lässt sich der Verbrauch fair zwischen milden und kalten Tagen vergleichen.</p>${barChart("hdd", hddBars, { unit: "", color: "var(--s1)", emptyText: "Noch keine Daten." })}</div>` : ""}
      ${pv.enabled || this.config.settings.rod_entity ? `<div class="card"><span class="h2">Sonnenstrom zum Heizen</span>
        <div class="kv" style="margin-top:12px">
          <div><div class="k">Gerade</div><div class="v">${pv.surplus == null ? "–" : pv.surplus >= 0 ? `${Math.round(pv.surplus)} W Überschuss` : `${Math.round(-pv.surplus)} W Bezug`}</div></div>
          <div><div class="k">Diesen Monat mit Sonne geheizt</div><div class="v">${num(e.pv_kwh_month)} kWh</div><div class="sub">spart etwa ${num(e.pv_saved_litres_month)} l Heizöl</div></div>
          <div><div class="k">Heizstab</div><div class="v">${pv.rod_on ? "an" : "aus"}</div></div>
        </div>
        ${(pv.consumers || []).length ? `<table class="data" style="margin-top:12px"><tr><th>Verbraucher</th><th class="r">Leistung</th><th class="r">Status</th></tr>${pv.consumers.map((c) => `<tr><td>${c.id === "rod" ? "Heizstab" : `Klimaanlage ${esc(this.area(c.id.slice(3)).name)}`}</td><td class="r">${Math.round(c.power)} W</td><td class="r">${c.on ? `<span class="heat">läuft mit Sonnenstrom</span>` : c.allowed ? "bereit" : `<span class="sub">nicht nötig</span>`}</td></tr>`).join("")}</table>` : ""}
      </div>
      <div class="card"><span class="h2">Mit Sonnenstrom geheizt pro Tag</span>${barChart("pvb", pvBars, { unit: " kWh", color: "var(--s2)", emptyText: "Noch nichts mit Sonnenstrom geheizt." })}</div>` : ""}
    </div>`;
  }

  async _loadSuggestions() {
    try { const r = await this.ws("smartheat/suggestions"); this.suggestions = r.suggestions; this.sugDays = r.days_of_data; } catch (e) { this.suggestions = []; }
  }

  _presenceSettings() {
    const s = this.config.settings; const h = this.status.house || {}; const persons = h.persons || [];
    const chosen = s.presence_persons && s.presence_persons.length ? s.presence_persons : persons.map((p) => p.entity_id);
    const sw = (k, label, help) => `<span class="lbl">${label}<small>${help}</small></span><label class="switch"><input type="checkbox" data-act="gset" data-k="${k}" ${s[k] !== false ? "checked" : ""}><span></span></label>`;
    const n = (k, label, help, unit, attrs = "") => `<span class="lbl">${label}${help ? `<small>${help}</small>` : ""}</span><span><input type="number" data-act="gset" data-k="${k}" value="${esc(s[k])}" ${attrs}> ${unit}</span>`;
    return `<div class="card"><span class="h2">Anwesenheit</span>
      <div class="rows" style="margin-top:12px">
        <span class="lbl">Absenken, wenn niemand zu Hause ist<small>Nutzt die Personen aus Home Assistant (z. B. über die Companion-App)</small></span>
        <label class="switch"><input type="checkbox" data-act="gset" data-k="presence_enabled" ${s.presence_enabled ? "checked" : ""}><span></span></label>
        ${s.presence_enabled ? `
        <span class="lbl">Wer wohnt hier?</span><div class="checks" style="margin:0">${persons.length ? persons.map((p) => `<label class="tg"><input type="checkbox" data-act="person" value="${esc(p.entity_id)}" ${chosen.includes(p.entity_id) ? "checked" : ""}> ${esc(p.name)} <span class="sub">(${p.home ? "zu Hause" : "unterwegs"})</span></label>`).join("") : `<span class="sub">In Home Assistant sind keine Personen angelegt.</span>`}</div>
        ${n("away_delay", "Absenken nach", "Wenn wirklich alle weg sind", "Minuten", 'min="0" max="240" step="5"')}
        <span class="lbl">Gäste-Schalter<small>Optional: dein Helfer (input_boolean). Ist er an, wird nie abgesenkt – z. B. wenn Oma oder Gäste da sind. Ohne Schalter geht es auch über „Gäste da?“ auf der Startseite oder den Knopf in der Benachrichtigung.</small></span>
        <select data-act="gset" data-k="guest_entity"><option value="">keiner</option>${Object.keys(this.hass.states).filter((e) => e.startsWith("input_boolean.") || e.startsWith("switch.")).sort().map((e) => `<option value="${esc(e)}" ${s.guest_entity === e ? "selected" : ""}>${esc(this.name(e))}</option>`).join("")}</select>
        ${n("away_temp", "Höchstens so warm, solange niemand da ist", "Räume, die laut Plan kühler sind, bleiben kühler", "°C", 'min="10" max="22" step="0.5"')}
        <span class="lbl">Heimkehr erkennen und vorheizen<small>Über die Handy-Ortung (Companion-App).</small></span>
        <label class="switch"><input type="checkbox" data-act="gset" data-k="return_enabled" ${s.return_enabled ? "checked" : ""}><span></span></label>
        ${s.return_enabled ? `${n("return_near_km", "Vorheizen, sobald jemand näher ist als", "Kommt jemand näher als diese Entfernung, wird auf jeden Fall vorgeheizt.", "km", 'min="0.5" max="50" step="0.5"')}
          ${sw("return_predict", "Auch früher vorheizen, wenn jemand heimfährt", "Fährt jemand mindestens 10 Minuten und 2 km am Stück auf das Haus zu, schätzt SmartHeat die Ankunft – auch weiter weg als die Entfernung oben – und heizt so früh, dass es beim Heimkommen warm ist. Fährt die Person wieder weg, hört das Vorheizen sofort auf.")}
          ${s.return_predict !== false ? `<span class="lbl">Nur nach Entfernung<small>Für Personen, die beruflich in der Gegend herumfahren (z. B. Zustellung) – bei ihnen zählt nur die Entfernung oben, keine Schätzung.</small></span>
            <span class="checks" style="margin:0">${persons.filter((p) => chosen.includes(p.entity_id)).map((p) => `<label class="tg"><input type="checkbox" data-act="distonly" data-p="${esc(p.entity_id)}" ${(s.return_distance_only || []).includes(p.entity_id) ? "checked" : ""}> ${esc(p.name)}</label>`).join("") || `<span class="sub">keine Personen</span>`}</span>` : ""}` : ""}` : ""}
      </div>
      ${s.presence_enabled && h.presence ? `<p class="hint" style="margin-top:12px">Gerade: ${h.presence === "home" ? "jemand ist zu Hause" : h.presence === "away" ? "niemand zu Hause – Heizung abgesenkt" : `${esc(h.returning ? h.returning.name : "")} ist auf dem Heimweg`}.</p>` : ""}
      ${s.presence_enabled ? `<div class="section">Verlauf</div>
        <p class="hint" style="margin-top:0">So hat SmartHeat eure Anwesenheit zuletzt erkannt. Ist jemand mit dem Handy zu Hause, zählt er als da – auch wenn die Ortung kurz „unterwegs“ meldet.</p>
        ${(h.presence_log || []).length ? "" : `<p class="sub">Noch keine Einträge – sobald alle weg sind oder jemand heimkommt, steht es hier.</p>`}
        <div class="plog">${(h.presence_log || []).slice().reverse().map((e) => {
          const d = new Date(e.t);
          const when = d.toLocaleString("de-DE", { weekday: "short", day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" });
          const what = { home: "Jemand zu Hause", away: "Niemand zu Hause – abgesenkt", returning: "Heimweg erkannt – heizt vor", away_wait: "Niemand zu Hause – wartet noch" }[e.state] || e.state;
          return `<div><span class="sub">${when}</span><span class="${e.state === "away" ? "warnc" : ""}">${what}</span><span class="sub">${esc(e.detail || "")}</span></div>`;
        }).join("")}</div>` : ""}
    </div>`;
  }

  _vacationSettings() {
    const s = this.config.settings; const h = this.status.house || {};
    const local = (iso) => { if (!iso) return ""; const d = new Date(iso); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 16); };
    const planned = s.vacation_start && s.vacation_end && new Date(s.vacation_end) > new Date();
    const helpers = Object.keys(this.hass.states).filter((e) => /^(input_boolean|switch|binary_sensor)\./.test(e)).sort((a, b) => this.name(a).localeCompare(this.name(b), "de"));
    const hs = s.vacation_entity ? this.hass.states[s.vacation_entity] : null;
    return `<div class="card"><span class="h2">Urlaub</span>
      <p class="hint">Während des Urlaubs bleibt die Heizung auf niedriger Temperatur. Zur Rückkehr heizt SmartHeat rechtzeitig wieder auf.</p>
      <div class="rows" style="margin-bottom:14px">
        <span class="lbl">Urlaubsmodus-Schalter<small>Dein Helfer (z. B. input_boolean), den du auch für andere Automationen nutzt. Ist er an, ist Urlaub. Ist zusätzlich unten eine Rückkehr eingetragen, wird bis dahin wieder aufgeheizt.</small></span>
        <span><select data-act="gset" data-k="vacation_entity"><option value="">keiner</option>${helpers.map((e) => `<option value="${esc(e)}" ${s.vacation_entity === e ? "selected" : ""}>${esc(this.name(e))} (${esc(e)})</option>`).join("")}</select>
        ${hs ? `<span class="badge ${hs.state === "on" ? "warnb" : "ok"}" style="margin-left:8px">${hs.state === "on" ? "an – Urlaub aktiv" : "aus"}</span>` : ""}</span>
      </div>
      <div class="rows">
        <span class="lbl">Von<small>Leer = ab sofort</small></span><input type="datetime-local" id="vac-start" value="${local(s.vacation_start)}">
        <span class="lbl">Bis (Rückkehr)</span><input type="datetime-local" id="vac-end" value="${local(s.vacation_end)}">
        <span class="lbl">Temperatur im Urlaub</span><span><input type="number" data-act="gset" data-k="vacation_temp" value="${esc(s.vacation_temp)}" min="5" max="20" step="0.5"> °C</span>
      </div>
      <div style="display:flex;gap:8px;margin-top:12px;flex-wrap:wrap"><button class="btn" data-act="vacset">${planned ? "Urlaub ändern" : "Urlaub planen"}</button>
        ${planned ? `<button class="btn ghost" data-act="vacend">${h.vacation_until ? "Urlaub beenden" : "Urlaub löschen"}</button>` : ""}</div>
      ${planned ? `<p class="hint">${h.vacation_until ? "Der Urlaubsmodus ist gerade aktiv." : `Geplant ab ${new Date(s.vacation_start).toLocaleString("de-DE", { dateStyle: "medium", timeStyle: "short" })} Uhr.`}</p>` : ""}
    </div>`;
  }

  _notifySettings() {
    const s = this.config.settings; const info = this.config.notify_info || {};
    const services = (this.config.notify_services || []).filter((x) => !["notify", "send_message", "persistent_notification"].includes(x));
    const targets = s.notify_targets || []; const labels = this.config.notify_events || {};
    const pname = (p) => (p ? this.name(p) : "");
    const pretty = (svc) => { const m = svc.match(/^mobile_app_(.+)$/); return m ? `Handy: ${m[1].replace(/_/g, " ")}` : svc.replace(/_/g, " "); };
    const homeBadge = (h) => (h === true ? `<span class="badge ok">zu Hause</span>` : h === false ? `<span class="badge warnb">unterwegs</span>` : "");
    const persons = Object.keys(this.hass.states).filter((e) => e.startsWith("person.")).sort();
    const evKeys = Object.keys(labels).filter((k) => s.presence_enabled || (k !== "away" && k !== "returning"));
    const groups = services.filter((x) => info[x] && info[x].group); const devices = services.filter((x) => !(info[x] && info[x].group));
    const card = (svc) => {
      const t = targets.find((x) => x.service === svc); const inf = info[svc] || {};
      const who = inf.group
        ? `<div class="sub" style="margin-top:6px">Mitglieder: ${inf.members.length ? inf.members.map((m) => `${esc(m.person ? pname(m.person) : pretty(m.service))} ${homeBadge(m.home)}`).join(" · ") : "keine gefunden"}</div>`
        : `<div style="margin-top:8px;display:flex;gap:8px;align-items:center;flex-wrap:wrap"><span class="sub">Gehört zu</span>
            <select data-act="nperson" data-svc="${esc(svc)}">
              <option value="" ${!(s.notify_person_map || {})[svc] ? "selected" : ""}>${inf.auto_person ? `automatisch: ${esc(pname(inf.auto_person))}` : "unbekannt – immer zustellen"}</option>
              ${persons.map((p) => `<option value="${esc(p)}" ${(s.notify_person_map || {})[svc] === p ? "selected" : ""}>${esc(pname(p))}</option>`).join("")}
              <option value="-" ${(s.notify_person_map || {})[svc] === "-" ? "selected" : ""}>niemandem – immer zustellen</option></select>
            ${homeBadge(inf.home)}${inf.pending ? `<span class="badge warnb">${inf.pending} Nachricht${inf.pending > 1 ? "en" : ""} warten auf Ankunft</span>` : ""}</div>`;
      return `<div class="therm"><div class="therm-head">${icon(inf.group ? "home" : "bell")}<span class="n">${esc(inf.group ? `Gruppe „${svc}“` : pretty(svc))}</span>
          ${t ? `<button class="btn ghost" data-act="ntest" data-svc="${esc(svc)}">Test senden</button> <button class="btn ghost" data-act="ntestc" data-svc="${esc(svc)}">Kritisch testen</button>` : ""}
          <label class="switch"><input type="checkbox" data-act="ntarget" data-svc="${esc(svc)}" ${t ? "checked" : ""}><span></span></label></div>
        ${who}
        ${t ? `<div class="checks">${evKeys.map((k) => `<label class="tg"><input type="checkbox" data-act="ntarget" data-svc="${esc(svc)}" data-ev="${k}" ${t.events.includes(k) || (({ boiler_error: "no_heat", boiler_mixer: "no_heat", boiler_offline: "no_heat", oil_mismatch: "oil_low", wood_refill: "no_heat", thermostat_silent: "no_heat", valve_problem: "no_heat" })[k] && t.events.includes(({ boiler_error: "no_heat", boiler_mixer: "no_heat", boiler_offline: "no_heat", oil_mismatch: "oil_low", wood_refill: "no_heat", thermostat_silent: "no_heat", valve_problem: "no_heat" })[k]) && !(t.events_off || []).includes(k)) ? "checked" : ""}> ${esc(labels[k])}</label>`).join("")}</div>` : ""}</div>`;
    };
    return `<div class="card"><span class="h2">Benachrichtigungen</span>
      <p class="hint">Wähle Gruppen oder einzelne Handys und welche Nachrichten sie bekommen. Wer in mehreren gewählten Gruppen ist, bekommt jede Nachricht trotzdem nur einmal. Nachrichten verschwinden vom Handy, sobald sich das Thema erledigt hat. Manche haben einen Knopf zum direkten Antworten, z. B. „Kein Fenster offen“, „Doch jemand da“, „Komme nicht heim“ oder „Heizsaison einschalten“.</p>
      <div class="rows" style="margin-bottom:12px">
        <span class="lbl">Nur an Personen, die zu Hause sind<small>Wer unterwegs ist, bekommt die Nachricht bei der Ankunft – aber nur, wenn sie dann noch aktuell ist.</small></span>
        <label class="switch"><input type="checkbox" data-act="gset" data-k="notify_presence" ${s.notify_presence !== false ? "checked" : ""}><span></span></label>
      </div>
      ${s.notify_presence !== false ? `<details style="margin-bottom:12px"><summary>Welche Nachrichten kommen auch unterwegs?</summary>
        <table class="data"><tr><th>Nachricht</th><th>Zu Hause</th><th>Unterwegs</th></tr>
        <tr><td>Fenster zu lange offen</td><td>sofort</td><td>sofort, wenn <b>niemand</b> zu Hause ist – sonst bei Ankunft, falls noch offen</td></tr>
        <tr><td>Lüften, genug gelüftet, Temperatursturz, Schimmelgefahr</td><td>sofort</td><td>bei Ankunft, falls noch aktuell</td></tr>
        <tr><td>Batterie, nicht erreichbar, Sensor-Problem, Übertragung, Heizkörper kalt</td><td>sofort</td><td>bei Ankunft, falls noch nicht behoben</td></tr>
        <tr><td>Niemand zu Hause, Rückkehr erkannt, Wochenbericht</td><td>sofort</td><td>sofort</td></tr>
        <tr><td>Ventilschutz</td><td>sofort</td><td>entfällt</td></tr></table>
        <p class="hint">Während der Ruhezeit werden Nachrichten zurückgehalten und danach zugestellt, falls noch aktuell. „Fenster zu lange offen“ kommt immer sofort.</p></details>` : ""}
      ${groups.length ? `<div class="section" style="margin-top:6px">Gruppen</div>${groups.map(card).join("")}` : ""}
      ${devices.length ? `<div class="section">Einzelne Geräte</div>${devices.map(card).join("")}` : ""}
      ${!services.length ? `<p class="sub">Kein Benachrichtigungsdienst gefunden. Installiere die Home-Assistant-App auf deinem Handy, dann erscheint es hier.</p>` : ""}
      <div class="section" style="margin-top:14px">Kritische Benachrichtigungen</div>
      <p class="sub" style="margin:0 0 8px">Diese Meldungen kommen als <b>kritische Benachrichtigung</b>: sofort, auch in der Ruhezeit und an alle Empfänger (auch unterwegs). Auf dem iPhone mit Ton trotz Lautlos und Fokus, auf Android über den Alarm-Kanal. Alles andere kommt normal.</p>
      <div class="checks">${Object.keys(labels).filter((k) => k !== "weekly_report").map((k) => `<label><input type="checkbox" data-act="ncrit" data-ev="${k}" ${(s.notify_critical || []).includes(k) ? "checked" : ""}> ${esc(labels[k])}</label>`).join("")}</div>
      <p class="hint">iPhone: Beim ersten Mal fragt die Home-Assistant-App, ob kritische Hinweise erlaubt sind – mit „Erlauben“ bestätigen (sonst in den iPhone-Einstellungen → Mitteilungen → Home Assistant → Kritische Hinweise).</p>
      <div class="rows" style="margin-top:14px">
        <span class="lbl">Ruhezeit<small>Leer lassen = keine Ruhezeit. Kritische Benachrichtigungen kommen trotzdem.</small></span>
        <span><input type="time" data-act="gset" data-k="notify_quiet_start" value="${esc(s.notify_quiet_start)}"> bis <input type="time" data-act="gset" data-k="notify_quiet_end" value="${esc(s.notify_quiet_end)}"> Uhr</span>
        <span class="lbl">„Holz nachlegen“ nicht nachts<small>Bis zur ersten Uhrzeit Mo–Fr, bis zur zweiten Sa/So, an Feiertagen und freien Tagen. Nachts wird die Erinnerung verworfen und auch am Morgen nicht nachgeholt.</small></span>
        <span>ab <input type="time" data-act="gset" data-k="wood_refill_night_start" value="${esc(s.wood_refill_night_start || "22:00")}"> bis <input type="time" data-act="gset" data-k="wood_refill_night_end" value="${esc(s.wood_refill_night_end || "05:30")}"> / <input type="time" data-act="gset" data-k="wood_refill_night_end_free" value="${esc(s.wood_refill_night_end_free || "07:30")}"> Uhr</span>
        <span class="lbl">„Fenster zu lange offen“ nach</span><span><input type="number" data-act="gset" data-k="window_long_minutes" value="${esc(s.window_long_minutes)}" min="5" max="240" step="5"> Minuten</span>
        <span class="lbl">„Batterie fast leer“ ab</span><span><input type="number" data-act="gset" data-k="battery_low" value="${esc(s.battery_low)}" min="5" max="50" step="5"> %</span>
      </div></div>`;
  }

  /* -------------------------------------------------------------- actions */
  async _action(act, el) {
    const i = Number(el.dataset.i);
    const sched = () => this._sched();
    const dayPts = () => normDay(sched()[this.st.day]);
    const setDay = (pts) => this.change(() => { sched()[this.st.day] = pts.map((p) => ({ start: p.start, temp: Math.round(Number(p.temp) * 2) / 2 })); });
    const copyTo = (targets) => { const src = clone(sched()[this.st.day]); this.change(() => targets.forEach((t) => { sched()[t] = clone(src); }));
      this.toast(`${DAY_LONG[this.st.day]} übernommen für ${targets.filter((t) => t !== this.st.day).map((t) => DAY_LABEL[t]).join(", ")}`); };
    try {
      switch (act) {
        case "menu": this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true })); break;
        case "back": this.go(this.st.back === "settings" ? "settings" : "home"); break;
        case "logfilter": this.st.logFilter = el.dataset.f; this.render(); break;
        case "logopen": this.st.logOpen = this.st.logOpen === el.dataset.id ? null : el.dataset.id; this.render(); break;
        case "logcopy": { const e = (this.notifyLog || []).find((x) => x.id === el.dataset.id); if (e) this._copyText(JSON.stringify(this._logExport(e), null, 1)); break; }
        case "logcopyall": { const f = this.st.logFilter || "all";
          const items = (this.notifyLog || []).filter((e) => f === "all" || (f === "critical" ? e.critical : e.room === f));
          this._copyText(JSON.stringify(items.map((e) => this._logExport(e)), null, 1)); break; }
        case "logclear": if (confirm("Alle gespeicherten Meldungen löschen?")) { this.notifyLog = (await this.ws("smartheat/notify/log_clear")).items; this.render(); } break;
        case "nav": if (el.dataset.stab) { this.st.stab = el.dataset.stab; this.st.sq = ""; } this.go(el.dataset.view); break;
        case "stab": this.st.stab = el.dataset.stab; this.st.sq = ""; try { localStorage.setItem("smartheat-stab", el.dataset.stab); } catch (e) { /* ignore */ } this.render(); break;
        case "sq":
          this.st.sq = el.value; clearTimeout(this._sqTimer);
          this._sqTimer = setTimeout(() => {
            this.render();
            const i = this.shadowRoot.querySelector('[data-act="sq"]');
            if (i) { i.focus(); i.setSelectionRange(i.value.length, i.value.length); }
          }, 250);
          break;
        case "seasonon": await this.hass.callService("homeassistant", "turn_on", { entity_id: this.config.settings.season_entity }); this.toast("Heizsaison eingeschaltet."); break;
        case "seasonoff": await this.hass.callService("homeassistant", "turn_off", { entity_id: this.config.settings.season_entity }); this.toast("Heizsaison ausgeschaltet."); break;
        case "open": this.go("room", { room: el.dataset.room, tab: el.dataset.tab || "plan" }); break;
        case "tab": this.st.tab = el.dataset.tab; this.render(); if (this.st.tab === "device") this._loadDevice(); if (this.st.tab === "stats") this._loadStats(); if (this.st.tab === "setup") this._loadHealth(); break;
        case "range": this.st.range = el.dataset.r; this.stats = null; this.render(); this._loadStats(); break;
        case "reset": this.dirty = false; this.go("room", { room: this.st.room, tab: this.st.tab }); break;
        case "save": await this._save(); break;
        case "ov": {
          const s = this.rs(el.dataset.room); const base = s.target ?? (s.current_temperature ?? 20);
          this.status.rooms[el.dataset.room] = await this.ws("smartheat/override", { area_id: el.dataset.room, temp: Math.min(30, Math.max(5, base + Number(el.dataset.d))) });
          this._live(); break;
        }
        case "boost": this.status.rooms[el.dataset.room] = await this.ws("smartheat/override", { area_id: el.dataset.room, boost: true }); this._live(); this.toast("Boost gestartet."); break;
        case "copyroom": { const src = this.config.rooms[el.value]; if (!src) break;
          if (!confirm(`Heizzeiten und Nachtruhe von „${this.area(el.value).name}“ übernehmen? Die bisherigen Zeiten dieses Raums werden ersetzt.`)) { el.value = ""; break; }
          this.change((x) => { x.schedule = clone(src.schedule); x.night_setback = clone(src.night_setback); }); this.toast("Übernommen – jetzt speichern."); break; }
        case "seennews": try { localStorage.setItem("smartheat-seen-version", el.dataset.v); } catch (e) { /* ignore */ } this.render(); break;
        case "nodrop": this.status.rooms[el.dataset.room] = await this.ws("smartheat/dismiss_drop", { area_id: el.dataset.room }); this.toast("Alles klar – es wird weitergeheizt. 2 Stunden lang fragt SmartHeat hier nicht mehr nach."); this._live(); break;
        case "ovclear": this.status.rooms[el.dataset.room] = await this.ws("smartheat/override", { area_id: el.dataset.room, clear: true }); this._live(); break;
        case "enabled": this.change((x) => { x.enabled = el.checked; }); break;
        case "roomon": this.change((x) => { x.mode = el.checked ? "auto" : "off"; }); break;
        case "day": this.st.day = el.dataset.day; this.render(); break;
        case "snap": this.st.snap = Number(el.value); break;
        case "planfor": this.st.planFor = el.value; this.render(); break;
        case "ownplan": this.change((x) => { x.thermostats.find((t) => t.entity_id === this.st.planFor).schedule = clone(x.schedule); }); break;
        case "dropplan": this.change((x) => { x.thermostats.find((t) => t.entity_id === this.st.planFor).schedule = null; this.st.planFor = "room"; }); break;
        case "ptime": { const pts = dayPts(); const m = pm(el.value || "00:00"); if (m <= 0) { this.toast("Der Tag beginnt immer um 00:00 Uhr."); this.render(); break; } pts[i].start = fm(m); setDay(pts); break; }
        case "ptemp": { const pts = dayPts(); pts[i].temp = Math.min(30, Math.max(5, Number(el.value))); setDay(pts); break; }
        case "pstep": { const pts = dayPts(); pts[i].temp = Math.min(30, Math.max(5, pts[i].temp + Number(el.dataset.d))); setDay(pts); break; }
        case "pdel": { const pts = dayPts(); pts.splice(i, 1); setDay(pts); break; }
        case "psplit": { const pts = dayPts(); const s = pm(pts[i].start); const end = i + 1 < pts.length ? pm(pts[i + 1].start) : 1440;
          const mid = Math.round((s + end) / 2 / this.st.snap) * this.st.snap; if (mid <= s || mid >= end) { this.toast("Dieser Zeitraum ist zu kurz zum Teilen."); break; }
          pts.splice(i + 1, 0, { start: fm(mid), temp: pts[i].temp }); setDay(pts); break; }
        case "padd": { const pts = dayPts(); const last = pts[pts.length - 1]; const s = pm(last.start); const mid = Math.round((s + 1440) / 2 / 15) * 15;
          if (mid >= 1440 || mid <= s) { this.toast("Am Tagesende ist kein Platz mehr – nutze „Zeitraum teilen“."); break; }
          pts.push({ start: fm(mid), temp: last.temp }); setDay(pts); break; }
        case "copy": copyTo(el.dataset.to === "all" ? DAYS : el.dataset.to === "weekdays" ? DAYS.slice(0, 5) : DAYS.slice(5)); break;
        case "copy1": if (el.value) copyTo([el.value]); break;
        case "night": this.change((x) => { const k = el.dataset.k; x.night_setback[k] = k === "enabled" ? el.checked : k === "temp" ? Number(el.value) : el.value; }); break;
        case "tset": this.change((x) => { const k = el.dataset.k; const t = x.thermostats[i];
          t[k] = el.type === "checkbox" ? el.checked : k === "offset" ? Number(el.value) : el.value;
          if (k === "kind") t.device_backup = this.config.backup_kinds.includes(t.kind); }); break;
        case "usesensor": { const area = el.dataset.room; const cfg = clone(this.config.rooms[area]);
          for (const t of cfg.thermostats) if (t.entity_id === el.dataset.e) { if (el.dataset.how === "external") t.external_sensor = true; else t.auto_calibrate = true; }
          const res = await this.ws("smartheat/room/save", { area_id: area, room: cfg, push: false });
          this.config.rooms[area] = res.room; this.status.rooms[area] = res.status; if (this.st.room === area) { this.draft = clone(res.room); this.dirty = false; }
          this.toast(el.dataset.how === "external" ? "Das Thermostat bekommt jetzt die Raumtemperatur." : "Die Temperatur-Korrektur wird jetzt automatisch angepasst."); this.render(); break; }
        case "tdel": this.change((x) => { x.thermostats.splice(i, 1); }); break;
        case "tadd": { const eid = this.shadowRoot.getElementById("addtherm").value; if (!eid) break;
          const c = this.candidates.flatMap((x) => x.climates).find((x) => x.entity_id === eid);
          this.change((x) => x.thermostats.push({ entity_id: eid, kind: c.kind, z2m_name: c.z2m_name, device_backup: this.config.backup_kinds.includes(c.kind), offset: 0, schedule: null })); break; }
        case "push": { const res = await this.ws("smartheat/device_schedule/push", { area_id: this.st.room, entity_id: el.dataset.eid });
          this.toast(res.length ? "Zeitplan wird übertragen – die Bestätigung erscheint gleich." : "Nichts zu übertragen."); break; }
        case "preview": { const res = await this.ws("smartheat/device_schedule/preview", { area_id: this.st.room }); const r = res.find((x) => x.entity_id === el.dataset.eid);
          const box = this.shadowRoot.querySelector(`[data-preview="${CSS.escape(el.dataset.eid)}"]`);
          if (box && r) box.innerHTML = `<div class="hint">MQTT-Topic: ${esc(r.topic)}</div><pre style="background:var(--card2);padding:10px;border-radius:10px;font-size:12px;overflow:auto">${esc(JSON.stringify(r.payload, null, 2))}</pre>`; break; }
        case "sauto": this.change((x) => { const k = el.dataset.k; const sk = { window_sensors: "window_entities", temperature_sensors: "temperature_entities", humidity_sensors: "humidity_entities", co2_sensors: "co2_entities" }[k];
          x[k] = el.value === "auto" ? null : [...(((this.rs(this.st.room) || {})[sk]) || [])]; }); break;
        case "sdrop": this.change((x) => { const k = { window: "window_sensors", temperature: "temperature_sensors", humidity: "humidity_sensors" }[el.dataset.role];
          const sk = { window_sensors: "window_entities", temperature_sensors: "temperature_entities", humidity_sensors: "humidity_entities" }[k];
          const cur = x[k] != null ? x[k] : [...(((this.rs(this.st.room) || {})[sk]) || [])];
          x[k] = cur.filter((e) => e !== el.dataset.eid); }); break;
        case "spick": this.change((x) => { const k = el.dataset.k; const set = new Set(x[k]); el.checked ? set.add(el.value) : set.delete(el.value); x[k] = [...set]; }); break;
        case "rbool": this.change((x) => { x[el.dataset.k] = el.checked; }); break;
        case "reportpreview": { const r = await this.ws("smartheat/report_preview"); const box = this.shadowRoot.getElementById("report-preview"); box.textContent = r.text; box.style.display = "block"; break; }
        case "exercise": this.status.house = await this.ws("smartheat/valve_exercise"); this.render(); this.toast("Ventilschutz gestartet."); break;
        case "bleed": { const stop = !!el.dataset.stop; this.status.house = await this.ws("smartheat/bleed", { stop }); this.render();
          this.toast(stop ? "Entlüften beendet – alle Räume heizen wieder nach Plan." : `Alle Ventile sind jetzt ${this.config.settings.bleed_minutes || 15} Minuten ganz offen.`); break; }
        case "profadd": { const v = this.shadowRoot.getElementById("newprof").value.trim(); if (!v) break;
          this.config.settings = await this.ws("smartheat/settings/save", { settings: { profiles: [...(this.config.settings.profiles || ["Normal"]), v] } }); this.render(); this.toast(`Profil „${v}“ angelegt`); break; }
        case "profdel": { if (!confirm(`Profil „${el.dataset.p}“ löschen? Die Heizzeiten dafür bleiben in den Räumen gespeichert, werden aber nicht mehr verwendet.`)) break;
          const settings = { profiles: (this.config.settings.profiles || []).filter((p) => p !== el.dataset.p) };
          if (this.config.settings.active_profile === el.dataset.p) settings.active_profile = "Normal";
          this.config.settings = await this.ws("smartheat/settings/save", { settings }); this.render(); break; }
        case "oilpick": { const set = new Set(this.config.settings.oil_entities || []); el.checked ? set.add(el.value) : set.delete(el.value);
          this.config.settings = await this.ws("smartheat/settings/save", { settings: { oil_entities: [...set] } }); this.toast("Gespeichert"); break; }
        case "loadsug": await this._loadSuggestions(); this.render(); break;
        case "sugapply": case "sugdismiss": { const g = this.suggestions[i];
          const r = await this.ws("smartheat/suggestion/apply", { area_id: g.area_id, day: g.day, current: g.current, suggested: g.suggested, dismiss: act === "sugdismiss" });
          if (r && r.room) this.config.rooms[g.area_id] = r.room;
          this.suggestions.splice(i, 1); this.render(); this.toast(act === "sugapply" ? "Heizzeit angepasst." : "Wird nicht mehr vorgeschlagen."); break; }
        case "export": { const data = await this.ws("smartheat/export");
          const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
          a.download = `smartheat-sicherung-${new Date().toISOString().slice(0, 10)}.json`; a.click(); break; }
        case "import": { const f = el.files && el.files[0]; if (!f) break;
          const data = JSON.parse(await f.text());
          if (!confirm(`Sicherung vom ${data.exported ? new Date(data.exported).toLocaleString("de-DE") : "?"} mit ${Object.keys(data.rooms || {}).length} Räumen einspielen? Die aktuelle Konfiguration wird ersetzt.`)) break;
          await this.ws("smartheat/import", { data }); this.config = await this.ws("smartheat/config"); this.status = await this.ws("smartheat/status"); this.render(); this.toast("Sicherung eingespielt."); break; }
        case "vachelperoff": await this.hass.callService("homeassistant", "turn_off", { entity_id: this.config.settings.vacation_entity }); this.toast("Urlaubsmodus ausgeschaltet."); break;
        case "vacend": this.config.settings = await this.ws("smartheat/settings/save", { settings: { vacation_start: "", vacation_end: "" } }); this.toast("Urlaubsmodus beendet."); break;
        case "vacset": {
          const st = this.shadowRoot.getElementById("vac-start").value || new Date().toISOString(), en = this.shadowRoot.getElementById("vac-end").value;
          if (!en || new Date(en) <= new Date(st)) { this.toast("Bitte angeben, wann ihr zurückkommt (nach dem Beginn)."); break; }
          this.config.settings = await this.ws("smartheat/settings/save", { settings: { vacation_start: new Date(st).toISOString(), vacation_end: new Date(en).toISOString() } });
          this.render(); this.toast("Urlaub gespeichert."); break; }
        case "acuadd": { const climates = Object.keys(this.hass.states).filter((e) => e.startsWith("climate.") && (this.hass.states[e].attributes.hvac_modes || []).some((m) => m === "cool" || m === "fan_only"));
          const used = (this.config.settings.ac_units || []).map((u) => u.entity); const e = climates.find((x) => !used.includes(x)) || climates[0];
          await this._saveUnits([...(this.config.settings.ac_units || []), { entity: e, name: this.name(e), rooms: [], heat_mode: "support", cool: true, pv: true, power: 900 }]); break; }
        case "acudel": { const u = [...(this.config.settings.ac_units || [])]; u.splice(Number(el.dataset.i), 1); await this._saveUnits(u); break; }
        case "acu": { const u = (this.config.settings.ac_units || []).map((x) => ({ ...x })); const x = u[Number(el.dataset.i)]; const k = el.dataset.k;
          x[k] = el.type === "checkbox" ? el.checked : k === "power" ? Number(el.value) : k === "offset" ? (el.value === "" ? null : Number(el.value)) : el.value; await this._saveUnits(u); break; }
        case "acuroom": { const u = (this.config.settings.ac_units || []).map((x) => ({ ...x, rooms: [...(x.rooms || [])] })); const x = u[Number(el.dataset.i)];
          x.rooms = el.checked ? [...new Set([...x.rooms, el.dataset.r])] : x.rooms.filter((r) => r !== el.dataset.r); await this._saveUnits(u); break; }
        case "acufloor": { const f = (this.status.house.floors || []).find((y) => y.floor_id === el.dataset.floor); if (!f) break;
          const u = (this.config.settings.ac_units || []).map((x) => ({ ...x })); u[Number(el.dataset.i)].rooms = [...f.rooms]; await this._saveUnits(u); break; }
        case "linknew": this.st.newLink = { ...(this.st.newLink || {}), [el.dataset.k]: el.value }; this.render(); break;
        case "linkadd": { const nl = this.st.newLink || {}; const links = [...(this.config.settings.room_links || []), { a: nl.a, b: nl.b, kind: nl.kind || "open", share_windows: (nl.kind || "open") === "open" }]; this.st.newLink = {}; await this._saveLinks(links); this.toast("Verbindung gespeichert."); break; }
        case "linkdel": { const links = [...(this.config.settings.room_links || [])]; links.splice(Number(el.dataset.i), 1); await this._saveLinks(links); break; }
        case "linkset": { const links = (this.config.settings.room_links || []).map((l) => ({ ...l })); const l = links[Number(el.dataset.i)];
          if (el.dataset.k === "kind") { l.kind = el.value; l.share_windows = el.value === "open"; } else l.share_windows = el.checked;
          await this._saveLinks(links); break; }
        case "guest": this.status.house = await this.ws("smartheat/guest", { hours: Number(el.dataset.h) }); this.toast(Number(el.dataset.h) ? "Gäste-Modus an – bis morgen 8 Uhr wird nicht abgesenkt." : "Gäste-Modus aus."); this.render(); break;
        case "distonly": { const set = new Set(this.config.settings.return_distance_only || []); el.checked ? set.add(el.dataset.p) : set.delete(el.dataset.p);
          this.config.settings = await this.ws("smartheat/settings/save", { settings: { return_distance_only: [...set] } }); this.render(); break; }
        case "person": { const set = new Set(this.config.settings.presence_persons || []);
          const all = (this.status.house.persons || []).map((p) => p.entity_id);
          if (!set.size) all.forEach((p) => set.add(p));
          el.checked ? set.add(el.value) : set.delete(el.value);
          const list = all.every((p) => set.has(p)) ? [] : [...set];
          this.config.settings = await this.ws("smartheat/settings/save", { settings: { presence_persons: list } }); this.toast("Gespeichert"); break; }
        case "ntarget": { const targets = clone(this.config.settings.notify_targets || []); const svc = el.dataset.svc;
          const idx = targets.findIndex((t) => t.service === svc);
          if (el.dataset.ev) { if (idx >= 0) { const ev = new Set(targets[idx].events); const off = new Set(targets[idx].events_off || []);
            if (el.checked) { ev.add(el.dataset.ev); off.delete(el.dataset.ev); } else { ev.delete(el.dataset.ev); off.add(el.dataset.ev); }
            targets[idx].events = [...ev]; targets[idx].events_off = [...off]; } }
          else if (el.checked && idx < 0) targets.push({ service: svc, name: "", events: ["window_long", "ventilation_recommended", "ventilation_done", "mould_risk", "battery_low", "offline", "push_failed"] });
          else if (!el.checked && idx >= 0) targets.splice(idx, 1);
          this.config.settings = await this.ws("smartheat/settings/save", { settings: { notify_targets: targets } }); this.render(); this.toast("Gespeichert"); break; }
        case "nperson": { const map = { ...(this.config.settings.notify_person_map || {}) };
          if (el.value) map[el.dataset.svc] = el.value; else delete map[el.dataset.svc];
          this.config.settings = await this.ws("smartheat/settings/save", { settings: { notify_person_map: map } });
          this.config.notify_info = await this.ws("smartheat/notify/info"); this.render(); this.toast("Gespeichert"); break; }
        case "ntestc": { const r = await this.ws("smartheat/notify/test", { service: el.dataset.svc, critical: true }); this.toast(r.ok ? "Kritische Testnachricht verschickt." : "Konnte nicht gesendet werden."); break; }
        case "ntest": { const r = await this.ws("smartheat/notify/test", { service: el.dataset.svc }); this.toast(r.ok ? "Testnachricht verschickt." : "Konnte nicht gesendet werden."); break; }
        case "rset": this.change((x) => { const k = el.dataset.k; x[k] = (k === "window_action" || k === "ac_entity") ? (el.value || null) : el.value === "" ? null : Number(el.value); }); break;
        case "profedit": this.st.profile = el.dataset.p; this.render(); break;
        case "profcreate": this.change((x) => { x.profiles = { ...(x.profiles || {}), [this.st.profile]: clone(x.schedule) }; }); break;
        case "setprofile": this.config.settings = await this.ws("smartheat/settings/save", { settings: { active_profile: el.value } }); this.toast(`Profil „${el.value}“ aktiv`); break;
        case "floorboost": case "floorreset": await this.hass.callService("smartheat", act === "floorboost" ? "boost" : "reset", { floor: el.dataset.floor }); this.toast(act === "floorboost" ? "Boost für die Etage gestartet." : "Etage wieder nach Plan."); break;
        case "delroom": if (!confirm("Diesen Raum wirklich aus SmartHeat entfernen?")) break;
          await this.ws("smartheat/room/delete", { area_id: this.st.room }); delete this.config.rooms[this.st.room]; delete this.status.rooms[this.st.room];
          this.dirty = false; this.go("home"); break;
        case "ovfloor": { this.st.ovFloor = el.dataset.floor; const g = this.shadowRoot.querySelector("#ov-live");
          if (g) { g.innerHTML = this._overviewLive(); this._bind(g); } break; }
        case "fpimport": { const f = el.files && el.files[0]; if (!f) break;
          try { const data = JSON.parse(await f.text());
            if (!data || !Array.isArray(data.floors) || !data.floors.length) throw new Error("keine Etagen in der Datei");
            const unknown = data.floors.flatMap((fl) => fl.rooms.filter((r) => r.area && !this.config.rooms[r.area]).map((r) => r.area));
            this.config.settings = await this.ws("smartheat/settings/save", { settings: { floorplan: data } });
            this.render(); this.toast(unknown.length ? `Grundriss geladen – unbekannte Räume: ${unknown.join(", ")}` : "Grundriss geladen");
          } catch (err) { this.toast(`Datei passt nicht: ${err.message || err}`); }
          break; }
        case "fpedit": { const fp = this._floorplanData(); this.fpDraft = clone({ version: 1, floors: fp.floors }); this.fpSel = null; this.st.fpEdit = true; this.render(); break; }
        case "fpcancel": this.st.fpEdit = false; this.fpDraft = null; this.fpSel = null; this.render(); break;
        case "fpsave": { const fp = { ...(this.config.settings.floorplan || {}), version: 1, floors: this.fpDraft.floors };
          this.config.settings = await this.ws("smartheat/settings/save", { settings: { floorplan: fp } });
          this.st.fpEdit = false; this.fpDraft = null; this.fpSel = null; this.render(); this.toast("Grundriss gespeichert"); break; }
        case "fproom": { if (this._fpJust && Date.now() - this._fpJust < 400) break;
          const [f, r] = el.dataset.ref.split(",").map(Number); this.fpSel = { type: "room", f, r }; this._fpRedraw(); break; }
        case "fptool": { const sel = this.fpSel; if (!sel) break; const room = this.fpDraft.floors[sel.f].rooms[sel.r]; const t = el.dataset.t;
          if (t === "add") { const xs = room.poly.map((p) => p[0]), ys = room.poly.map((p) => p[1]);
            room.radiators = room.radiators || []; room.radiators.push([Math.round((Math.min(...xs) + Math.max(...xs)) / 2), Math.round(Math.max(...ys) - 12), "h", 44]);
            this.fpSel = { type: "rad", f: sel.f, r: sel.r, k: room.radiators.length - 1 }; }
          else if (sel.type === "rad") { const rad = room.radiators[sel.k]; rad[3] = rad[3] || 44;
            if (t === "rot") rad[2] = rad[2] === "v" ? "h" : "v";
            if (t === "long") rad[3] = Math.min(200, rad[3] + 8);
            if (t === "short") rad[3] = Math.max(16, rad[3] - 8);
            if (t === "del") { room.radiators.splice(sel.k, 1); this.fpSel = { type: "room", f: sel.f, r: sel.r }; } }
          else if (sel.type === "ac") {
            if (t === "rot") room.ac_rot = ((room.ac_rot || 0) + 90) % 360;
            if (t === "long") room.ac_len = Math.min(160, (room.ac_len || 60) + 8);
            if (t === "short") room.ac_len = Math.max(28, (room.ac_len || 60) - 8);
            if (t === "reset") { delete room.ac_rot; delete room.ac_len; delete room.ac_at; } }
          this._fpRedraw(); break; }
        case "fpexport": { const blob = new Blob([JSON.stringify(this.config.settings.floorplan, null, 1)], { type: "application/json" });
          const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "smartheat-grundriss.json"; a.click(); break; }
        case "fpclear": if (!confirm("Gezeichneten Grundriss entfernen?")) break;
          this.config.settings = await this.ws("smartheat/settings/save", { settings: { floorplan: {} } }); this.render(); break;
        case "ncrit": { const c = new Set(this.config.settings.notify_critical || []);
          el.checked ? c.add(el.dataset.ev) : c.delete(el.dataset.ev);
          this.config.settings = await this.ws("smartheat/settings/save", { settings: { notify_critical: [...c] } });
          this.toast("Gespeichert"); break; }
        case "acht": case "achtcopy": { const t = JSON.parse(JSON.stringify(this.config.settings.ac_heat_times || {}));
          if (el.dataset.act === "acht") { if (!el.value) break; t[el.dataset.day] = { ...(t[el.dataset.day] || { from: "07:30", until: "21:00" }), [el.dataset.k]: el.value }; }
          else for (const d of ["tue", "wed", "thu", "fri"]) t[d] = { ...(t.mon || { from: "07:30", until: "21:00" }) };
          this.config.settings = await this.ws("smartheat/settings/save", { settings: { ac_heat_times: t } });
          if (el.dataset.act === "achtcopy") this.render();
          this.toast("Gespeichert"); break; }
        case "gset": { const k = el.dataset.k; const v = el.type === "checkbox" ? el.checked : el.type === "number" ? Number(el.value) : el.value;
          if ((k === "notify_quiet_start" || k === "notify_quiet_end") && !el.value) { /* allowed: empty = no quiet time */ }
          this.config.settings = await this.ws("smartheat/settings/save", { settings: { [k]: v } });
          if (el.type === "checkbox" || el.tagName === "SELECT" || k === "vacation_temp") this.render();
          this.toast("Gespeichert"); break; }
        case "ent": { const id = el.dataset.eid; const dom = el.dataset.domain;
          if (dom === "switch") await this.hass.callService("switch", el.checked ? "turn_on" : "turn_off", { entity_id: id });
          else if (dom === "select") await this.hass.callService("select", "select_option", { entity_id: id, option: el.value });
          else if (dom === "number") await this.hass.callService("number", "set_value", { entity_id: id, value: Number(el.value) });
          else if (dom === "text") await this.hass.callService("text", "set_value", { entity_id: id, value: el.value });
          else if (dom === "button") await this.hass.callService("button", "press", { entity_id: id });
          this.toast("An das Thermostat geschickt"); setTimeout(() => this._loadDevice(), 2500); break; }
      }
    } catch (err) { this.toast(`Das hat nicht geklappt: ${err.message || err}`); }
  }

  async _save() {
    const isNew = !this.config.rooms[this.st.room];
    const res = await this.ws("smartheat/room/save", { area_id: this.st.room, room: this.draft });
    this.config.rooms[this.st.room] = res.room; this.status.rooms[this.st.room] = res.status;
    this.draft = clone(res.room); this.dirty = false;
    if (isNew) this.st.tab = "plan";
    this.render();
    const pushed = res.room.thermostats.filter((t) => t.device_backup && this.config.backup_kinds.includes(t.kind)).length;
    this.toast(isNew ? "Raum eingerichtet – SmartHeat regelt jetzt." : pushed ? `Gespeichert. Heizzeiten werden auf ${pushed} Thermostat${pushed > 1 ? "e" : ""} übertragen.` : "Gespeichert.");
  }

  /* -------------------------------------------------------------- drag */
  _dragStart(e, handle) {
    if (!this.isAdmin) return; e.preventDefault();
    const bar = handle.parentElement; const rect = bar.getBoundingClientRect(); const idx = Number(handle.dataset.drag);
    const pts = normDay(this._sched()[this.st.day]);
    const lo = pm(pts[idx - 1].start) + this.st.snap; const hi = (idx + 1 < pts.length ? pm(pts[idx + 1].start) : 1440) - this.st.snap;
    const segPrev = bar.querySelector(`[data-seg="${idx - 1}"]`); const segCur = bar.querySelector(`[data-seg="${idx}"]`); const tip = handle.querySelector(".tip");
    handle.classList.add("drag"); let minute = pm(pts[idx].start);
    const move = (ev) => {
      const x = Math.min(Math.max(ev.clientX - rect.left, 0), rect.width);
      minute = Math.min(hi, Math.max(lo, Math.round(((x / rect.width) * 1440) / this.st.snap) * this.st.snap));
      handle.style.left = `${minute / 14.4}%`; tip.textContent = fm(minute);
      const ps = pm(pts[idx - 1].start); const ce = idx + 1 < pts.length ? pm(pts[idx + 1].start) : 1440;
      segPrev.style.width = `${(minute - ps) / 14.4}%`; segCur.style.left = `${minute / 14.4}%`; segCur.style.width = `${(ce - minute) / 14.4}%`;
    };
    const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up);
      if (lo > hi) return this.render(); pts[idx].start = fm(minute); this.change(() => { this._sched()[this.st.day] = pts; }); };
    window.addEventListener("pointermove", move); window.addEventListener("pointerup", up);
  }
  _addPointAt(e, bar) {
    if (!this.isAdmin || e.target.closest(".handle")) return;
    const rect = bar.getBoundingClientRect(); const minute = Math.round((((e.clientX - rect.left) / rect.width) * 1440) / this.st.snap) * this.st.snap;
    const pts = normDay(this._sched()[this.st.day]);
    if (minute <= 0 || minute >= 1440 || pts.some((p) => pm(p.start) === minute)) return;
    let cur = pts[0]; for (const p of pts) if (pm(p.start) < minute) cur = p;
    pts.push({ start: fm(minute), temp: cur.temp }); this.change(() => { this._sched()[this.st.day] = normDay(pts); });
  }
}
if (!customElements.get("smartheat-panel")) customElements.define("smartheat-panel", SmartHeatPanel);
// für die Dashboard-Karte: dieselbe Zeichnung wie im Panel
window.SmartHeatDraw = {
  style: SYS_STYLE,
  system: (status, config) => SmartHeatPanel.prototype._systemDrawing.call({ status, config }),
};
