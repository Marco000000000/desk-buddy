/* Desk Buddy: the "Personalizza" window. Loaded by index.html.
 *
 * On top: every animation. Below: one row for each thing that can set an animation off, in the modes
 * "Segue Claude" (Claude Code's signals, and what plays between two of them) and "Segue i consumi" (the states
 * and the one-off events). Drag an animation onto a row (or click the animation, then the row). Saved at once:
 * the rules go to /api/rules, the rest to /api/custom.
 *
 *   DeskCustomize.open({ sprites: "clawd", onChange() })
 */
(function () {
  "use strict";

  const PC_ROWS = [
    ["Quando Claude lavora", [
      ["prompt", "Gli scrivi un messaggio"], ["stop", "Ha finito di rispondere"], ["tool_read", "Legge il codice"],
      ["tool_edit", "Scrive codice"], ["tool_bash", "Esegue un comando"], ["tool_web", "Cerca sul web"],
      ["tool_agent", "Lavora con altri agenti"], ["tool_other", "Usa un altro strumento"], ["compact", "Riassume la conversazione"],
      ["idle_prompt", "Ha finito e ti aspetta"], ["session", "Apri Claude Code"]]],
    ["Tempo e consumi", [
      ["idle", "Non succede niente da un po' (si addormenta)"], ["usage_high", "Consumi oltre la soglia"],
      ["heavy", "Consumi che salgono in fretta"], ["reset", "Limite azzerato"], ["remote", "Claude usato da un altro dispositivo"],
      ["schedule", "Appuntamento della settimana"]]],
  ];
  const REMOTE_MULTI = ["calm", "light", "work", "full"];
  const REMOTE_SINGLE = ["rest", "limit"];                      // one scene by default (it stays on); add more and they take turns

  // one tab for every mode (and for the minute after a touch)
  const TABS = [["pc", "Segue Claude"], ["remote", "Segue i consumi"], ["quiet", "Tranquilla"], ["giro", "Giro delle animazioni"],
                ["random", "A caso"], ["standard", "Umore dai consumi"], ["wake", "Dopo un tocco"]];
  const QUIET_ROWS = [["quiet_eyes", "Ti tiene compagnia", "compaiono ogni tanto, per qualche secondo"],
                      ["break_start", "Inizio della pausa", "con la frase «Pausa? Alzati e bevi un po' d'acqua»"],
                      ["break_calm", "Durante la pausa", "una a caso, con la stessa frase"],
                      ["break_end", "Fine della pausa", "«Bentornato!», poi lo schermo si spegne"]];

  let S = null, opts = {}, tab = "pc", picked = null, sprites = {}, root = null;

  function el(tag, attrs, ...kids) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k === "class") e.className = v; else if (k === "text") e.textContent = v;
      else if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else e.setAttribute(k, v);
    }
    for (const k of kids) if (k != null) e.append(k);
    return e;
  }
  async function api(path, body) {
    const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    return r.json();
  }
  function toast(m) { const t = document.getElementById("toast"); if (!t) return; t.textContent = m; t.classList.add("on"); setTimeout(() => t.classList.remove("on"), 1800); }
  const nameOf = id => (S.anims.find(a => a.id === id) || { it: id }).it;

  // a small picture of the animation, drawn like the buttons of "Fagli fare qualcosa": the middle frame, cropped to the
  // character (and what it holds), as big as fits
  const IMGS = {}, BOX = {};
  function thumb(id, w, h) {
    w = w || 56; h = h || 42;
    const c = el("canvas", { width: String(w), height: String(h), "aria-hidden": "true", class: "cz-th" });
    const e = sprites[id];
    if (id === "face") {                                          // the eyes: drawn, like on the screen
      const x = c.getContext("2d"), f = (S.face_hint || { bg: "#8a8f98", eye: "#222" });
      const dark = (e => { const m = /^#?([0-9a-f]{6})$/i.exec(e || ""); if (!m) return true; const v = [0, 2, 4].map(i => parseInt(m[1].substr(i, 2), 16)); return v[0] * .3 + v[1] * .59 + v[2] * .11 < 90; })(f.eye);
      x.fillStyle = f.bg; x.beginPath(); x.roundRect(w * .12, h * .08, w * .76, h * .84, 6); x.fill();   // the face, with its eyes
      x.fillStyle = f.eye; void dark; for (const ex of [w / 2 - w * .16, w / 2 + w * .08]) { x.beginPath(); x.roundRect(ex, h * .3, w * .09, h * .32, 2.5); x.fill(); }
      return c;
    }
    if (!e) return c;
    const im = IMGS[e.url] || (IMGS[e.url] = Object.assign(new Image(), { src: e.url }));
    const paint = () => {
      const n = e.frames || 1, fw = Math.floor(im.naturalWidth / n), fh = im.naturalHeight;
      let bb = BOX[e.url];
      if (!bb) {
        bb = { x: 0, y: 0, w: fw, h: fh };
        try {
          const t = document.createElement("canvas"); t.width = im.naturalWidth; t.height = fh;
          const tx = t.getContext("2d", { willReadFrequently: true }); tx.drawImage(im, 0, 0);
          const px = tx.getImageData(0, 0, t.width, fh).data;
          let x0 = fw, y0 = fh, x1 = -1, y1 = -1;
          for (let y = 0; y < fh; y++) for (let X = 0; X < t.width; X++) if (px[(y * t.width + X) * 4 + 3] > 40) {
            const fx = X % fw; if (fx < x0) x0 = fx; if (fx > x1) x1 = fx; if (y < y0) y0 = y; if (y > y1) y1 = y;
          }
          if (x1 >= 0) bb = { x: x0, y: y0, w: x1 - x0 + 1, h: y1 - y0 + 1 };
        } catch (er) { /* whole frame */ }
        BOX[e.url] = bb;
      }
      const k = Math.min(w / bb.w, h / bb.h), x = c.getContext("2d"); x.imageSmoothingEnabled = false;
      const i = id === "sleep" ? 0 : id === "lurking" ? Math.floor(n / 4) : Math.floor(n / 2);   // (sbircia: quando si vede)
      x.drawImage(im, i * fw + bb.x, bb.y, bb.w, bb.h, (w - bb.w * k) / 2, (h - bb.h * k) / 2, bb.w * k, bb.h * k);
    };
    if (im.complete && im.naturalWidth) paint(); else im.addEventListener("load", paint, { once: true });
    return c;
  }
  // an animation already put in a row: the same little card, smaller, with an x to take it away
  function chip(id, onRemove) {
    const b = el("span", { class: "cz-card small" }, thumb(id, 44, 33), el("span", { text: nameOf(id) }));
    if (onRemove) b.append(el("button", { class: "cz-x", "aria-label": "Togli " + nameOf(id), text: "×", onclick: e => { e.stopPropagation(); onRemove(); } }));
    return b;
  }

  // ---------- saving ----------
  async function setRule(sid, list) {
    const r = await api("/api/rules", { [sid]: { anims: list, on: list.length > 0 } });
    if (r.rules) S.rules = r.rules;
    done();
  }
  const ruleList = r => r.anims && r.anims.length ? r.anims : (r.on && r.anim && r.anim !== "none" && r.anim !== "alert" ? [r.anim] : []);

  // a row with one or more animations: dropping adds one (they take turns), the x takes one away
  function multiRow(label, sub, list, save, keepOne) {
    const content = list.length ? list.map((a, i) => chip(a, !keepOne || list.length > 1 ? () => save(list.filter((_x, j) => j !== i)) : null))
      : [el("span", { class: "cz-none", text: "niente" })];
    return dropRow(label, sub, content, a => { if (!list.includes(a)) save(list.concat([a])); });
  }
  async function setCustom(patch) {
    const r = await api("/api/custom", patch);
    if (r.custom) S.custom = r.custom;
    done();
  }
  function done() { picked = null; render(); toast("Salvato"); if (opts.onChange) opts.onChange(); }

  // a row anything can be dropped on (or clicked after picking an animation)
  function dropRow(label, sub, content, onDrop) {
    const zone = el("div", { class: "cz-zone" }, ...content);
    const row = el("div", { class: "cz-row", role: "button", tabindex: "0", "aria-label": label + ": metti qui l'animazione scelta" },
      el("div", { class: "cz-lab" }, el("strong", { text: label }), sub ? el("small", { text: sub }) : null), zone);
    row.addEventListener("dragover", e => { e.preventDefault(); row.classList.add("over"); });
    row.addEventListener("dragleave", () => row.classList.remove("over"));
    row.addEventListener("drop", e => { e.preventDefault(); row.classList.remove("over"); const a = e.dataTransfer.getData("text/plain"); if (a) onDrop(a); });
    const place = () => { if (picked) onDrop(picked); };
    row.addEventListener("click", place);
    row.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); place(); } });
    return row;
  }

  function renderPc(box) {
    for (const [title, rows] of PC_ROWS) {
      box.append(el("h3", { text: title }));
      for (const [sid, label] of rows) {
        const r = S.rules[sid]; if (!r) continue;
        const lst = ruleList(r);
        box.append(multiRow(label, lst.length > 1 ? "girano a turno" : null, lst, l => setRule(sid, l), false));
      }
    }
    box.append(el("h3", { text: "Fra un segnale e l'altro" }));
    box.append(multiRow("Quando Claude non sta facendo niente", "girano a turno", S.custom.pc_filler, l => setCustom({ pc_filler: l }), true));
  }
  function renderRemote(box) {
    const names = S.custom.names, st = S.custom.remote_states, ev = S.custom.remote_events;
    box.append(el("h3", { text: "Stati (durano fino alla lettura dei consumi dopo)" }));
    for (const k of REMOTE_MULTI.concat(REMOTE_SINGLE)) {
      box.append(multiRow(names.states[k][0], names.states[k][1] + (st[k].length > 1 ? " · girano a turno" : ""), st[k],
        l => setCustom({ remote_states: { [k]: l } }), true));
    }
    box.append(el("h3", { text: "Eventi (una volta, poi si torna allo stato)" }));
    for (const k of Object.keys(ev)) box.append(multiRow(names.events[k], ev[k].length > 1 ? "una a turno, ogni volta che succede" : null, ev[k],
      l => setCustom({ remote_events: { [k]: l } }), true));
  }

  function renderList(box, key, label, sub) {
    box.append(multiRow(label, sub, S.custom[key], l => setCustom({ [key]: l }), true));
  }
  function renderQuiet(box) {
    box.append(el("h3", { text: "Lo schermo è spento; queste sono le uniche cose che compaiono" }));
    for (const [k, label, sub] of QUIET_ROWS) renderList(box, k, label, sub);
  }
  function renderStandard(box) {
    const bands = (S.activity_cfg && S.activity_cfg.bands) || [];
    box.append(el("h3", { text: "Un gruppo di animazioni per ogni umore (secondo i consumi della sessione)" }));
    bands.forEach((b, i) => {
      const upto = i < bands.length - 1 ? "fino al " + Math.round(b.upto) + "% della sessione" : "oltre";
      box.append(multiRow(b.name, upto + " · girano a turno", b.anims || [], async l => {
        await api("/api/activity", { bands: { [i]: { anims: l } } }); b.anims = l; done();
      }, true));
    });
  }

  function render() {
    const pal = el("div", { class: "cz-pal", role: "group", "aria-label": "Animazioni" });
    for (const a of S.anims) {
      if (a.id === "none" || a.id === "alert") continue;
      const b = el("button", { class: "cz-card pick", draggable: "true", "aria-pressed": String(picked === a.id), title: "Trascina su una riga, o clicca e poi clicca la riga" },
        thumb(a.id), el("span", { text: a.it }));
      b.addEventListener("dragstart", e => { e.dataTransfer.setData("text/plain", a.id); e.dataTransfer.effectAllowed = "copy"; });
      b.addEventListener("click", () => { picked = picked === a.id ? null : a.id; render(); });
      pal.append(b);
    }
    const tabs = el("div", { class: "cz-tabs", role: "tablist" },
      ...TABS.map(([k, t]) =>
        el("button", { role: "tab", "aria-selected": String(tab === k), class: tab === k ? "on" : "", text: t, onclick: () => { tab = k; render(); } })));
    const list = el("div", { class: "cz-list" });
    if (tab === "pc") renderPc(list);
    else if (tab === "remote") renderRemote(list);
    else if (tab === "quiet") renderQuiet(list);
    else if (tab === "standard") renderStandard(list);
    else if (tab === "giro") renderList(list, "giro", "Girano a turno", "una dopo l'altra, senza ripetizioni, con il nero in mezzo");
    else if (tab === "random") renderList(list, "random", "Pesca fra queste", "a caso, senza ripetizioni (anche «A caso, tutti i personaggi»)");
    else if (tab === "wake") renderList(list, "wake", "Il minuto dopo un tocco", "in tutte le modalità: una scena nuova ogni 12 secondi");
    const panel = root.querySelector(".cz-panel");
    const scroll = panel.querySelector(".cz-body") ? panel.querySelector(".cz-body").scrollTop : 0;
    panel.replaceChildren(
      el("div", { class: "cz-head" }, el("h2", { text: "Scegli le animazioni" }),
        el("button", { class: "btn", text: "Chiudi", onclick: close })),
      el("p", { class: "sub", text: "Trascina un'animazione su una riga (oppure clicca l'animazione e poi la riga). Ogni riga può averne più di una: girano a turno. La stessa animazione può stare in più righe. Si salva subito; «Automatica» usa le stesse scelte." }),
      pal, tabs,
      el("div", { class: "cz-body" }, list),
      el("div", { class: "cz-foot" }, el("button", { class: "btn cz-reset", text: "Rimetti come all'inizio", onclick: async () => {
        if (!(await DeskAsk("Rimettere tutte le animazioni come erano all'inizio?", "Rimetti"))) return;
        await setCustom({ reset: true });
        const st = await api("/api/state"); S.rules = st.rules; S.custom = st.custom; S.activity_cfg = st.activity_cfg; render();
      } })));
    panel.querySelector(".cz-body").scrollTop = scroll;
  }

  function close() { if (root) { root.remove(); root = null; document.removeEventListener("keydown", onKey); } }
  function onKey(e) { if (e.key === "Escape") close(); }

  async function open(o) {
    opts = o || {};
    S = await api("/api/state");
    if (opts.tab && TABS.some(t => t[0] === opts.tab)) tab = opts.tab;
    const sp = await api("/api/sprites?set=" + encodeURIComponent(opts.sprites || "clawd"));
    sprites = sp.sprites || {};
    S.face_hint = (sp.meta || {}).face;
    close();
    root = el("div", { class: "cz", role: "dialog", "aria-modal": "true", "aria-label": "Scegli le animazioni" }, el("div", { class: "cz-panel" }));
    root.addEventListener("click", e => { if (e.target === root) close(); });
    document.body.append(root);
    document.addEventListener("keydown", onKey);
    render();
  }

  const css = `
.cz { position: fixed; inset: 0; background: rgba(0,0,0,.55); z-index: 50; display: grid; place-items: center; padding: 12px; }
.cz-panel { background: var(--card); color: var(--ink); border-radius: var(--radius); width: min(760px, 100%); max-height: calc(100vh - 24px); display: flex; flex-direction: column; gap: 10px; padding: 16px; box-shadow: 0 12px 40px rgba(0,0,0,.35); }
.cz-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; }
.cz-head h2 { margin: 0; font-size: 17px; }
.cz .sub { margin: 0; }
.cz-pal { display: grid; grid-template-columns: repeat(auto-fill, minmax(78px, 1fr)); gap: 6px; padding-bottom: 10px; border-bottom: 1px solid var(--line); max-height: 34vh; overflow: auto; }
/* the same cards as "Fagli fare qualcosa" */
.cz-card { position: relative; display: grid; justify-items: center; gap: 3px; border: 1px solid var(--line); background: var(--card); border-radius: 12px; padding: 7px 4px 6px; font-size: 12.5px; color: var(--ink); text-align: center; }
.cz-card.pick { cursor: grab; }
.cz-card.pick:hover { border-color: var(--accent); }
.cz-card.pick[aria-pressed="true"] { border-color: var(--accent); background: var(--soft); outline: 2px solid var(--accent); }
.cz-card.small { width: 82px; padding: 5px 4px 4px; font-size: 11.5px; }
/* long names wrap inside the card instead of spilling out ("Lente d'ingrandimento") */
.cz-card > span { display: block; max-width: 100%; line-height: 1.2; overflow-wrap: anywhere; hyphens: auto; }
.cz-lab { min-width: 0; } .cz-lab strong, .cz-lab small { overflow-wrap: anywhere; }
.cz-zone { min-width: 0; }
.cz-th { image-rendering: pixelated; filter: var(--mascot-filter, none); }
.cz-x { position: absolute; top: 0; right: 2px; border: 0; background: transparent; cursor: pointer; font-size: 16px; line-height: 1; color: var(--muted); padding: 0 2px; }
.cz-x:hover { color: var(--crit); }
.cz-tabs { display: flex; gap: 6px; flex-wrap: wrap; }
.cz-tabs button { border: 1px solid var(--line); background: var(--bg); border-radius: 999px; padding: 5px 14px; cursor: pointer; font-size: 14px; }
.cz-tabs button.on { background: var(--accent); color: var(--accent-ink); border-color: var(--accent); }
.cz-body { overflow: auto; min-height: 120px; }
.cz-list h3 { font-size: 13px; color: var(--muted); margin: 14px 0 6px; font-weight: 600; }
.cz-row { display: grid; grid-template-columns: minmax(150px, 1fr) 2fr; gap: 10px; align-items: center; padding: 6px 8px; border: 1px dashed transparent; border-radius: 10px; cursor: pointer; }
.cz-row:hover, .cz-row:focus-visible { border-color: var(--line); background: var(--bg); }
.cz-row.over { border-color: var(--accent); background: var(--soft); }
.cz-lab { display: grid; } .cz-lab strong { font-size: 14px; font-weight: 600; } .cz-lab small { color: var(--muted); font-size: 12px; }
.cz-zone { display: flex; flex-wrap: wrap; gap: 6px; min-height: 36px; align-items: center; }
.cz-none { color: var(--muted); font-size: 13px; font-style: italic; }
.cz-foot { display: flex; justify-content: flex-end; padding-top: 8px; border-top: 1px solid var(--line); }
.cz-reset { background: transparent; color: var(--ink); border: 1px solid var(--line); font-weight: 400; }
@media (max-width: 520px) { .cz-row { grid-template-columns: 1fr; } }`;
  document.head.append(Object.assign(document.createElement("style"), { textContent: css }));

  // the same little pictures for other pages (the legend): spr = the character's sprites, face = its face colours
  function thumbFor(spr, face, id, w, h) {
    const keepSp = sprites, keepS = S;
    sprites = spr || {}; S = Object.assign({}, S || {}, { face_hint: face });
    let c;
    if (id === "black" || id === "alert" || !id) {
      c = el("canvas", { width: String(w || 56), height: String(h || 42), "aria-hidden": "true", class: "cz-th" });
      const x = c.getContext("2d");
      if (id) { x.fillStyle = id === "black" ? "#000" : getComputedStyle(document.documentElement).getPropertyValue("--accent") || "#c8641e";
        x.beginPath(); x.roundRect(c.width * .12, c.height * .08, c.width * .76, c.height * .84, 6); x.fill();
        if (id === "alert") { x.fillStyle = "#fff"; x.font = "bold " + Math.round(c.height * .55) + "px Arial"; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText("!", c.width / 2, c.height / 2 + 1); } }
    } else c = thumb(id, w, h);
    sprites = keepSp; S = keepS;
    return c;
  }
  window.DeskCustomize = { open, thumb: thumbFor };
})();
