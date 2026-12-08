/* SmartHeat – Dashboard-Karten.
   type: custom:smartheat-room-card, area: <bereich_id>   (ein Raum)
   type: custom:smartheat-system-card                    (Zeichnung Heizsystem, wie im Panel) */
(() => {
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const num = (t) => (t == null || isNaN(t) ? "–" : Number(t).toFixed(1).replace(".", ","));
  const hhmm = (iso) => (iso ? new Date(iso).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" }) : "");

  // one shared subscription for all cards on a dashboard
  const hub = { hass: null, status: null, config: null, listeners: new Set(), unsub: null, loading: null, readyHooked: null };
  // readable text for websocket errors (they are objects like {code, message}, not Error)
  const errText = (e) => (e && (e.message || (e.error && e.error.message))) || (e && e.code === 3 ? "Verbindung unterbrochen" : "") || (typeof e === "string" ? e : "Verbindung unterbrochen");
  async function connect(hass) {
    hub.hass = hass;
    if (hub.loading) return hub.loading;
    // after a lost connection (tab in the background, HA restart): fetch fresh data once it is back
    if (hass.connection && hub.readyHooked !== hass.connection) {
      hub.readyHooked = hass.connection;
      hass.connection.addEventListener("ready", () => {
        Promise.all([hub.hass.callWS({ type: "smartheat/config" }), hub.hass.callWS({ type: "smartheat/status" })])
          .then(([c, st]) => { hub.config = c; hub.status = st; hub.listeners.forEach((fn) => fn()); }).catch(() => {});
      });
    }
    hub.loading = (async () => {
      [hub.config, hub.status] = await Promise.all([hass.callWS({ type: "smartheat/config" }), hass.callWS({ type: "smartheat/status" })]);
      hub.unsub = await hass.connection.subscribeMessage((ev) => {
        if (ev.area_id) hub.status.rooms[ev.area_id] = ev.status;
        if (ev.house) hub.status.house = ev.house;
        hub.listeners.forEach((fn) => fn());
      }, { type: "smartheat/subscribe" });
      hub.listeners.forEach((fn) => fn());
    })().catch((e) => { hub.loading = null; throw e; });   // failed: the next call tries again
    return hub.loading;
  }

  function sentence(s, settings) {
    if (!s) return ["", "Lädt …", ""];
    const until = s.until ? hhmm(s.until) : "";
    const next = s.until && s.next_temp != null ? `ab ${until} ${num(s.next_temp)} °C` : "";
    switch (s.reason) {
      case "window": return ["cool", s.window_by_drop && !s.window_open ? "Fenster offen? Heizung pausiert" : "Fenster offen – Heizung pausiert", ""];
      case "room_off": return ["", "Ausgeschaltet", "Frostschutz aktiv"];
      case "disabled": return ["", "Nicht von SmartHeat geregelt", ""];
      case "season_off": return ["", "Heizpause (außerhalb der Heizsaison)", ""];
      case "exercise": return ["heat", "Ventilschutz läuft", "Ventil öffnet kurz ganz"];
      case "summer": return ["", "Sommerpause", ""];
      case "vacation": return ["cool", `Urlaub – ${s.hvac === "off" ? "aus" : num(s.target) + " °C"}`, ""];
      case "away": return ["cool", `Niemand zu Hause – ${num(s.target)} °C`, ""];
      case "override": return ["heat", s.override && s.override.boost ? `Boost auf ${num(s.target)} °C` : `Von Hand ${num(s.target)} °C`, s.until ? `bis ${until} Uhr` : "dauerhaft"];
      case "preheat": return ["heat", `Heizt vor auf ${num(s.target)} °C`, `warm um ${until} Uhr`];
      case "night": return ["cool", `Nachtruhe – ${num(s.target)} °C`, next];
      default: return [s.heating ? "heat" : "ok", s.heating ? `Heizt auf ${num(s.target)} °C` : `Ziel ${num(s.target)} °C`, next];
    }
  }

  function dial(s, size) {
    const lo = 10, hi = 28, r = size / 2 - 8, c = size / 2, a0 = 135, sweep = 270;
    const ang = (t) => a0 + ((Math.min(hi, Math.max(lo, t)) - lo) / (hi - lo)) * sweep;
    const pt = (a) => [c + r * Math.cos((a * Math.PI) / 180), c + r * Math.sin((a * Math.PI) / 180)];
    const arc = (a1, a2) => { const [x1, y1] = pt(a1), [x2, y2] = pt(a2); return `M${x1},${y1}A${r},${r} 0 ${a2 - a1 > 180 ? 1 : 0} 1 ${x2},${y2}`; };
    const cur = s && s.current_temperature; const tgt = s && s.hvac !== "off" ? s.target : null;
    const col = !s ? "var(--divider-color)" : ["window", "night", "vacation", "away"].includes(s.reason) ? "var(--state-climate-cool-color, #2b9af9)"
      : s.heating ? "var(--state-climate-heat-color, #ff8100)" : "var(--success-color, #43a047)";
    let dot = ""; if (tgt != null) { const [x, y] = pt(ang(tgt)); dot = `<circle cx="${x}" cy="${y}" r="5.5" fill="var(--card-background-color,#fff)" stroke="var(--primary-text-color)" stroke-width="2"/>`; }
    return `<div class="dial" style="width:${size}px;height:${size}px"><svg width="${size}" height="${size}">
      <path d="${arc(a0, a0 + sweep)}" fill="none" stroke="var(--secondary-background-color,#eee)" stroke-width="9" stroke-linecap="round"/>
      ${cur != null ? `<path d="${arc(a0, Math.max(a0 + 1, ang(cur)))}" fill="none" stroke="${col}" stroke-width="9" stroke-linecap="round"/>` : ""}${dot}</svg>
      <div class="center"><div class="cur">${cur != null ? num(cur) : "–"}<small>°</small></div><div class="tgt">${s && s.hvac === "off" ? "aus" : tgt != null ? `Ziel ${num(tgt)}°` : ""}</div></div></div>`;
  }

  const STYLE = `
    ha-card { padding:16px; cursor:pointer; font-family: var(--ha-font-family-body, Roboto, sans-serif); }
    .row { display:flex; gap:14px; align-items:center; }
    .dial { position:relative; flex:none; } .dial .center { position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center; }
    .cur { font-size:26px; line-height:1; } .cur small { font-size:14px; } .tgt { font-size:12px; color:var(--secondary-text-color); margin-top:3px; }
    .name { font-size:16px; font-weight:500; } .say { margin-top:2px; } .sub { color:var(--secondary-text-color); font-size:13px; }
    .heat { color: var(--state-climate-heat-color, #ff8100); } .cool { color: var(--state-climate-cool-color, #2b9af9); } .ok { color: var(--success-color, #43a047); }
    .btns { display:flex; gap:8px; margin-top:12px; align-items:center; }
    button { font:inherit; color:var(--primary-text-color); background:var(--secondary-background-color,#f2f2f2); border:1px solid var(--divider-color); border-radius:999px; height:34px; min-width:34px; padding:0 12px; cursor:pointer; }
    button:hover { border-color: var(--primary-color); }
    .warn { color: var(--warning-color, #ffa600); font-size:13px; margin-top:6px; }`;

  class SmartHeatRoomCard extends HTMLElement {
    static getStubConfig() { return { area: "" }; }
    static getConfigElement() { return document.createElement("smartheat-room-card-editor"); }
    setConfig(config) {
      if (!config || config.area === undefined) throw new Error("Bitte einen Raum (area) angeben.");
      this._config = { compact: false, ...config };
      if (!this.shadowRoot) this.attachShadow({ mode: "open" });
      this._render();
    }
    set hass(hass) {
      this._hass = hass;
      if (!this._listening) { this._listening = () => this._render(); hub.listeners.add(this._listening); }
      connect(hass).then(() => { if (this._error) { this._error = null; this._render(); } })
        .catch((e) => { this._error = errText(e); this._render(); });
    }
    disconnectedCallback() { if (this._listening) { hub.listeners.delete(this._listening); this._listening = null; } }
    getCardSize() { return this._config && this._config.compact ? 2 : 3; }

    _render() {
      if (!this.shadowRoot || !this._config) return;
      const a = this._config.area;
      if (this._error) { this.shadowRoot.innerHTML = `<ha-card><div style="padding:16px">SmartHeat nicht erreichbar: ${esc(this._error)} – versucht es gleich wieder …</div></ha-card>`; return; }
      if (!hub.status) { this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card><div class="sub">SmartHeat lädt …</div></ha-card>`; return; }
      const s = hub.status.rooms[a];
      if (!a || !s) {
        this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card><div class="name">SmartHeat</div><div class="sub">${a ? `Der Raum „${esc(a)}“ ist in SmartHeat nicht eingerichtet.` : "Bitte im Karteneditor einen Raum auswählen."}</div></ha-card>`;
        return;
      }
      const areaName = this._config.name || (this._hass && this._hass.areas && this._hass.areas[a] && this._hass.areas[a].name) || a;
      const [cls, say, sub] = sentence(s, hub.config && hub.config.settings);
      const adjust = s.enabled && s.mode !== "off" && !["window", "season_off", "exercise"].includes(s.reason);
      const boost = hub.config ? hub.config.settings : { boost_temp: 24, boost_minutes: 30 };
      const vent = s.ventilation && s.ventilation.recommended;
      this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card>
        <div class="row">${this._config.compact ? "" : dial(s, 96)}
          <div style="flex:1;min-width:0"><div class="name">${esc(areaName)}${this._config.compact ? ` · ${num(s.current_temperature)} °C` : ""}</div>
            <div class="say ${cls}">${esc(say)}</div>${sub ? `<div class="sub">${esc(sub)}</div>` : ""}
            ${s.current_humidity != null ? `<div class="sub">${Math.round(s.current_humidity)} % Luftfeuchtigkeit${vent ? ` · <span class="warn">bitte lüften</span>` : ""}</div>` : ""}
          </div></div>
        ${adjust ? `<div class="btns">
          <button data-d="-0.5" title="Kühler">−</button><button data-d="0.5" title="Wärmer">+</button><span style="flex:1"></span>
          ${s.override ? `<button data-a="clear">Zum Plan</button>` : `<button data-a="boost" title="${num(boost.boost_temp)} °C für ${boost.boost_minutes} min">Boost</button>`}</div>` : ""}
      </ha-card>`;
      const card = this.shadowRoot.querySelector("ha-card");
      card.addEventListener("click", () => {
        history.pushState(null, "", "/smartheat");
        window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
      });
      this.shadowRoot.querySelectorAll("button").forEach((b) => b.addEventListener("click", async (e) => {
        e.stopPropagation();
        const msg = { type: "smartheat/override", area_id: a };
        if (b.dataset.d) msg.temp = Math.min(30, Math.max(5, (s.target ?? s.current_temperature ?? 20) + Number(b.dataset.d)));
        else if (b.dataset.a === "boost") msg.boost = true;
        else msg.clear = true;
        hub.status.rooms[a] = await this._hass.callWS(msg); this._render();
      }));
    }
  }

  class SmartHeatRoomCardEditor extends HTMLElement {
    setConfig(config) { this._config = { ...config }; this._render(); }
    set hass(hass) { this._hass = hass; if (!this._rooms) { hass.callWS({ type: "smartheat/config" }).then((c) => { this._rooms = Object.keys(c.rooms); this._render(); }).catch(() => {}); } }
    _render() {
      if (!this._config) return;
      const name = (a) => (this._hass && this._hass.areas && this._hass.areas[a] ? this._hass.areas[a].name : a);
      this.innerHTML = `<div style="display:grid;gap:12px;padding:4px 0">
        <label>Raum<br><select data-k="area" style="width:100%;padding:8px">${["", ...(this._rooms || [])].map((a) => `<option value="${esc(a)}" ${this._config.area === a ? "selected" : ""}>${a ? esc(name(a)) : "– bitte wählen –"}</option>`).join("")}</select></label>
        <label>Eigener Name (optional)<br><input data-k="name" value="${esc(this._config.name || "")}" style="width:100%;padding:8px;box-sizing:border-box"></label>
        <label><input type="checkbox" data-k="compact" ${this._config.compact ? "checked" : ""}> Kompakt (ohne Ringanzeige)</label></div>`;
      this.querySelectorAll("[data-k]").forEach((el) => el.addEventListener("change", () => {
        const k = el.dataset.k; const v = el.type === "checkbox" ? el.checked : el.value;
        this._config = { ...this._config, [k]: v }; if (k === "name" && !v) delete this._config.name;
        this.dispatchEvent(new CustomEvent("config-changed", { detail: { config: this._config }, bubbles: true, composed: true }));
      }));
    }
  }


  // ---------------------------------------------------------------- Heizsystem (Zeichnung aus dem Panel)
  let drawLoading = null;
  function loadDrawing() {
    if (window.SmartHeatDraw) return Promise.resolve(window.SmartHeatDraw);
    if (!drawLoading) {
      // the panel module (same URL as the sidebar panel, so it is loaded only once) brings the drawing
      drawLoading = import(hub.config.panel_url).then(() => {
        if (!window.SmartHeatDraw) throw new Error("Zeichnung nicht gefunden");
        return window.SmartHeatDraw;
      }).catch((e) => { drawLoading = null; throw e; });
    }
    return drawLoading;
  }

  const SYS_CARD_STYLE = `
    :host { --ink: var(--primary-text-color, #212121); --ink2: var(--secondary-text-color, #727272);
      --warn: var(--warning-color, #ffa600); --bad: var(--error-color, #db4437); }
    ha-card { padding:16px; font-family: var(--ha-font-family-body, Roboto, sans-serif); }
    .head { display:flex; align-items:center; gap:8px; } .title { font-size:16px; font-weight:500; flex:1; }
    .open { font:inherit; font-size:13px; color:var(--primary-color); background:none; border:none; cursor:pointer; padding:4px; }
    .badges { display:flex; gap:6px; flex-wrap:wrap; margin-top:8px; }
    .badge { display:inline-flex; align-items:center; padding:3px 10px; border-radius:999px; font-size:12.5px; background:var(--secondary-background-color,#f2f2f2); }
    .badge.ok { background:rgba(67,160,71,.14); } .badge.warnb { background:rgba(255,166,0,.16); color:var(--warn); } .badge.badb { background:rgba(219,68,55,.12); color:var(--bad); }
    .sub { color:var(--secondary-text-color); font-size:13px; }`;

  class SmartHeatSystemCard extends HTMLElement {
    static getStubConfig() { return { badges: true }; }
    static getConfigElement() { return document.createElement("smartheat-system-card-editor"); }
    setConfig(config) {
      this._config = { badges: true, ...(config || {}) };
      if (!this.shadowRoot) {
        this.attachShadow({ mode: "open" });
        // no redraw while a finger is on the drawing (sideways scrolling on the phone)
        this._calm = 0;
        this.shadowRoot.addEventListener("touchstart", () => { this._calm = Infinity; }, { passive: true });
        const end = () => { this._calm = Date.now() + 1500; };
        this.shadowRoot.addEventListener("touchend", end, { passive: true });
        this.shadowRoot.addEventListener("touchcancel", end, { passive: true });
        this.shadowRoot.addEventListener("scroll", () => { this._calm = Math.max(this._calm, Date.now() + 800); }, { passive: true, capture: true });
      }
      this._render();
    }
    set hass(hass) {
      this._hass = hass;
      if (!this._listening) { this._listening = () => this._render(); hub.listeners.add(this._listening); }
      connect(hass).then(() => loadDrawing()).then(() => { this._error = null; this._render(); })
        .catch((e) => { this._error = errText(e); this._render(); });
    }
    disconnectedCallback() { if (this._listening) { hub.listeners.delete(this._listening); this._listening = null; } }
    getCardSize() { return 7; }
    getGridOptions() { return { columns: 12, min_columns: 6, rows: "auto" }; }

    _render() {
      if (!this.shadowRoot || !this._config) return;
      if (this._error) { this.shadowRoot.innerHTML = `<ha-card><div style="padding:16px">SmartHeat nicht erreichbar: ${esc(this._error)} – versucht es gleich wieder …</div></ha-card>`; return; }
      if (!hub.status || !hub.config || !window.SmartHeatDraw) {
        if (!this.shadowRoot.querySelector("ha-card")) this.shadowRoot.innerHTML = `<style>${SYS_CARD_STYLE}</style><ha-card><div class="sub">SmartHeat lädt …</div></ha-card>`;
        return;
      }
      if (Date.now() < this._calm) {
        clearTimeout(this._calmTimer);
        this._calmTimer = setTimeout(() => this._render(), Math.min(2000, Math.max(300, this._calm - Date.now() + 50)));
        return;
      }
      const { state, svg } = window.SmartHeatDraw.system(hub.status, hub.config);
      const c = this._config;
      const key = JSON.stringify([c.title, c.badges]);
      // the frame (ha-card, the scrolling box) is built once and stays: only its content changes,
      // so a sideways scrolled drawing stays where it is (ha-card renders its slot later –
      // a rebuilt box would always start at the left edge again)
      if (this._frameKey !== key || !this.shadowRoot.querySelector(".syswrap")) {
        this._frameKey = key;
        const head = c.title !== "" ? `<div class="head"><span class="title">${esc(c.title || "Heizsystem")}</span><button class="open">Öffnen ›</button></div>` : "";
        this.shadowRoot.innerHTML = `<style>${window.SmartHeatDraw.style}${SYS_CARD_STYLE}</style><ha-card>${head}
          <div class="badges" ${c.badges ? "" : "hidden"}></div><div class="syswrap"></div></ha-card>`;
        const open = this.shadowRoot.querySelector(".open");
        if (open) open.addEventListener("click", () => {
          history.pushState(null, "", "/smartheat");
          window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
        });
      }
      if (c.badges) { const bd = this.shadowRoot.querySelector(".badges"); if (bd.innerHTML !== state) bd.innerHTML = state; }
      const wrap = this.shadowRoot.querySelector(".syswrap");
      if (this._svg !== svg) {
        this._svg = svg;
        const left = wrap.scrollLeft;
        wrap.innerHTML = svg;                 // same box: the browser keeps its scroll position
        if (left && wrap.scrollLeft !== left) wrap.scrollLeft = left;
      }
    }
  }

  class SmartHeatSystemCardEditor extends HTMLElement {
    setConfig(config) { this._config = { badges: true, ...config }; this._render(); }
    set hass(hass) { this._hass = hass; }
    _render() {
      if (!this._config) return;
      this.innerHTML = `<div style="display:grid;gap:12px;padding:4px 0">
        <label>Titel (leer lassen = „Heizsystem“)<br><input data-k="title" value="${esc(this._config.title || "")}" style="width:100%;padding:8px;box-sizing:border-box"></label>
        <label><input type="checkbox" data-k="badges" ${this._config.badges !== false ? "checked" : ""}> Zustand oberhalb anzeigen (Brenner, Holzofen, Heizkreis …)</label></div>`;
      this.querySelectorAll("[data-k]").forEach((el) => el.addEventListener("change", () => {
        const k = el.dataset.k; const v = el.type === "checkbox" ? el.checked : el.value;
        this._config = { ...this._config, [k]: v }; if (k === "title" && !v) delete this._config.title;
        this.dispatchEvent(new CustomEvent("config-changed", { detail: { config: this._config }, bubbles: true, composed: true }));
      }));
    }
  }

  if (!customElements.get("smartheat-room-card")) customElements.define("smartheat-room-card", SmartHeatRoomCard);
  if (!customElements.get("smartheat-room-card-editor")) customElements.define("smartheat-room-card-editor", SmartHeatRoomCardEditor);
  window.customCards = window.customCards || [];
  if (!window.customCards.some((c) => c.type === "smartheat-room-card")) {
    window.customCards.push({ type: "smartheat-room-card", name: "SmartHeat Raum", description: "Ein Raum aus SmartHeat mit Temperatur, Status, Wärmer/Kühler und Boost.", preview: false });
  }
  if (!customElements.get("smartheat-system-card")) customElements.define("smartheat-system-card", SmartHeatSystemCard);
  if (!customElements.get("smartheat-system-card-editor")) customElements.define("smartheat-system-card-editor", SmartHeatSystemCardEditor);
  if (!window.customCards.some((c) => c.type === "smartheat-system-card")) {
    window.customCards.push({ type: "smartheat-system-card", name: "SmartHeat Heizsystem", description: "Die gezeichnete Heizungsanlage aus SmartHeat mit Live-Werten (Kessel, Speicher, Holzofen, Warmwasser).", preview: false });
  }
})();
