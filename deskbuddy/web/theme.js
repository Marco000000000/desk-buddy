/* Desk Buddy themes: built-in ones, a creator, and the picker dialog. Shared by both pages.
 *
 * A theme is plain data: 4 colours (sfondo, scheda, testo, accento) from which every other
 * colour is derived, plus mascot (robot|cats), mascot hue, corner radius, font and a
 * decoration. Custom themes live in localStorage and can be shared as a text code.
 *
 *   DeskTheme.current()          -> the active theme object
 *   DeskTheme.onChange(fn)       -> fn(theme) after every change (also fires once on load)
 *   DeskTheme.mount(buttonEl)    -> clicking the button opens the picker
 */
(function () {
  "use strict";
  var KEY_ID = "deskbuddy-theme", KEY_LIST = "deskbuddy-themes";
  // One typeface everywhere, the same as the board's (Free Sans, a Helvetica twin): Arial on Windows. The old theme
  // choices stay readable in saved themes but all show this font.
  var BOARD_FONT = '"Helvetica Neue",Helvetica,Arial,"Nimbus Sans","FreeSans",sans-serif';
  var FONTS = { system: ["Sistema", BOARD_FONT], round: ["Tondo", BOARD_FONT], mono: ["Monospazio", BOARD_FONT], serif: ["Con grazie", BOARD_FONT] };
  var DECOS = {
    none: ["Nessuna", null],
    hearts: ["Cuori e zampette", ["💗", "🐾", "💖", "🐟"]],
    stars: ["Stelle", ["✨", "⭐", "🌙", "💫"]],
    bubbles: ["Bolle", ["🫧", "🫧", "🐠", "💧"]],
    leaves: ["Foglie", ["🍃", "🌿", "🍀", "🍃"]],
    bones: ["Ossicini e palline", ["🦴", "🐾", "🎾", "🦴"]],
    snow: ["Neve", ["❄️", "🧊", "❄️", "⛄"]],
    spooky: ["Brividi", ["👻", "🕸️", "🎃", "✨"]],
    bamboo: ["Bambù", ["🎋", "🍃", "🎋", "🐼"]]
  };
  var MASCOTS = [["clawd", "Clawd", "🦀"], ["robot", "Robot", "🤖"], ["cats", "Gatto", "🐱"], ["dogs", "Cagnolino", "🐶"], ["penguins", "Pinguino", "🐧"], ["pandas", "Panda", "🐼"], ["chiaretta", "Chiaretta", "👧"]]
    .map(function (m) { return { id: m[0], name: m[1], emoji: m[2] }; });
  var ROBOT_DEVICE = { bg: "000000", cards: "1f1f1e", text: "faf9f5", text2: "b0aea5", accent: "d97757", green: "788c5d", amber: "d97757", red: "c0392b", track: "2a2a28", mascot: "d97757", eyes: "141413" };
  var CATS_DEVICE = { bg: "2a1a24", cards: "3d2634", text: "fff0f6", text2: "e0b3c8", accent: "ff8fb3", green: "9bd8a8", amber: "ffc27a", red: "ff6b81", track: "4d3243", mascot: "ffb27a", eyes: "3a2430" };

  var BUILTIN = [
    { id: "clawd", name: "Clawd", emoji: "🦀", sprites: "clawd", hue: 0, radius: 14, font: "system", deco: "none",
      colors: { bg: "#141413", card: "#1f1f1e", ink: "#faf9f5", accent: "#d97757" }, device: ROBOT_DEVICE },
    { id: "robot", name: "Robot", emoji: "🤖", sprites: "robot", hue: 0, radius: 16, font: "system", deco: "none",
      colors: { bg: "#eef1f4", card: "#ffffff", ink: "#1d232a", accent: "#c8641e" }, stage: "#1a1f24", device: ROBOT_DEVICE,
      dark: { bg: "#12161a", card: "#1c2228", ink: "#e8ecef", accent: "#e8843f", stage: "#0c0f12" } },
    { id: "cats", name: "Gatti", emoji: "🐱", sprites: "cats", hue: 0, radius: 22, font: "round", deco: "hearts",
      colors: { bg: "#fff0f5", card: "#ffffff", ink: "#5a3a4a", accent: "#ff7aa8" }, stage: "#ffe3ee", board: "#ffb3cd", device: CATS_DEVICE },
    { id: "dogs", name: "Cagnolino", emoji: "🐶", sprites: "dogs", hue: 0, radius: 22, font: "round", deco: "bones",
      colors: { bg: "#fff4e0", card: "#ffffff", ink: "#4a3320", accent: "#d9822b" } },
    { id: "penguins", name: "Pinguino", emoji: "🐧", sprites: "penguins", hue: 0, radius: 20, font: "system", deco: "snow",
      colors: { bg: "#e6f3ff", card: "#ffffff", ink: "#17324d", accent: "#2b8fd6" } },
    { id: "chiaretta", name: "Chiaretta", emoji: "👧", sprites: "chiaretta", hue: 0, radius: 18, font: "system", deco: "none",
      colors: { bg: "#18161a", card: "#232027", ink: "#f4eef0", accent: "#f29a1f" } },   // dark, with the orange of her photo
    { id: "pandas", name: "Panda", emoji: "🐼", sprites: "pandas", hue: 0, radius: 18, font: "round", deco: "bamboo",
      colors: { bg: "#f3f3ee", card: "#ffffff", ink: "#22242a", accent: "#2f8f5b" } }
  ];

  // ---------- a question in the app's own style (the browser's confirm() shows "127.0.0.1:47321 dice…") ----------
  var ASK_CSS = ".dk-ask{border:0;border-radius:16px;background:var(--card,#fff);color:var(--ink,#1d1f22);font-family:var(--font,Arial,sans-serif);" +
    "padding:20px 20px 16px;width:min(380px,90vw);box-shadow:0 20px 60px rgba(0,0,0,.4)}.dk-ask::backdrop{background:rgba(0,0,0,.5)}" +
    ".dk-ask p{margin:0 0 18px;font-size:15.5px;line-height:1.45}.dk-ask-row{display:flex;justify-content:flex-end;gap:8px}" +
    ".dk-b{font:inherit;font-size:14px;border:1px solid var(--line,#ccc);background:transparent;color:var(--ink,#1d1f22);border-radius:999px;padding:8px 16px;cursor:pointer}" +
    ".dk-b.dk-p{background:var(--accent,#c8641e);color:var(--accent-ink,#fff);border-color:var(--accent,#c8641e);font-weight:700}";
  function ask(text, okText) {
    if (!document.getElementById("dk-ask-css")) {
      var st = document.createElement("style"); st.id = "dk-ask-css"; st.textContent = ASK_CSS; document.head.appendChild(st);
    }
    return new Promise(function (resolve) {
      var dl = document.createElement("dialog"); dl.className = "dk-ask";
      var p = document.createElement("p"); p.textContent = text;
      var row = document.createElement("div"); row.className = "dk-ask-row";
      var no = document.createElement("button"); no.className = "dk-b"; no.textContent = "Annulla";
      var yes = document.createElement("button"); yes.className = "dk-b dk-p"; yes.textContent = okText || "Sì";
      row.append(no, yes); dl.append(p, row); document.body.appendChild(dl);
      var done = false;
      function end(v) { if (done) return; done = true; try { dl.close(); } catch (e) { /* closed */ } dl.remove(); resolve(v); }
      no.onclick = function () { end(false); };
      yes.onclick = function () { end(true); };
      dl.addEventListener("cancel", function (e) { e.preventDefault(); end(false); });
      dl.showModal(); yes.focus();
    });
  }
  window.DeskAsk = ask;
  // no browser menu on right click (Indietro, Ricarica, Ispeziona…): it is an app, not a web page. Fields keep theirs (copy, paste).
  document.addEventListener("contextmenu", function (e) { if (!(e.target.closest && e.target.closest("input, textarea, pre"))) e.preventDefault(); });

  // ---------- colour maths ----------
  function rgb(c) { c = c.replace("#", ""); return [parseInt(c.substr(0, 2), 16), parseInt(c.substr(2, 2), 16), parseInt(c.substr(4, 2), 16)]; }
  function hex(a) { return "#" + a.map(function (v) { v = Math.max(0, Math.min(255, Math.round(v))); return (v < 16 ? "0" : "") + v.toString(16); }).join(""); }
  function mix(a, b, t) { var x = rgb(a), y = rgb(b); return hex([0, 1, 2].map(function (i) { return x[i] * t + y[i] * (1 - t); })); }   // t = share of a
  function lum(c) { var x = rgb(c); return (0.299 * x[0] + 0.587 * x[1] + 0.114 * x[2]) / 255; }
  function ok6(c) { return typeof c === "string" && /^#[0-9a-f]{6}$/i.test(c); }
  function bare(c) { return c.replace("#", "").toLowerCase(); }

  // ---------- storage ----------
  function loadCustom() { try { var a = JSON.parse(localStorage.getItem(KEY_LIST) || "[]"); return Array.isArray(a) ? a.map(sanitize).filter(Boolean) : []; } catch (e) { return []; } }
  function saveCustom(list) { try { localStorage.setItem(KEY_LIST, JSON.stringify(list)); } catch (e) { /* private mode */ } }
  function sanitize(t) {
    if (!t || typeof t !== "object") return null;
    var base = BUILTIN[0], c = t.colors || {}, out = {
      id: typeof t.id === "string" ? t.id : "c-" + Date.now().toString(36),
      name: String(t.name || "Il mio tema").slice(0, 24), emoji: String(t.emoji || "🎨").slice(0, 4),
      sprites: /^[a-z0-9_-]{1,32}$/.test(String(t.sprites || "")) ? t.sprites : "robot",
      hue: ((Math.round(+t.hue || 0) % 360) + 360) % 360,
      radius: Math.max(0, Math.min(28, Math.round(isFinite(+t.radius) ? +t.radius : 16))),
      font: FONTS[t.font] ? t.font : "system", deco: DECOS[t.deco] !== undefined ? t.deco : "none", custom: true,
      colors: {}
    };
    ["bg", "card", "ink", "accent"].forEach(function (k) { out.colors[k] = ok6(c[k]) ? c[k].toLowerCase() : base.colors[k]; });
    return out;
  }
  function all() { return BUILTIN.concat(loadCustom()); }
  function find(id) { var l = all(); for (var i = 0; i < l.length; i++) if (l[i].id === id) return l[i]; return null; }

  // ---------- applying ----------
  var darkMQ = window.matchMedia ? matchMedia("(prefers-color-scheme: dark)") : { matches: false };
  function colorsFor(t) {
    var c = Object.assign({}, t.colors);
    if (t.stage) c.stage = t.stage;
    if (t.dark && darkMQ.matches) c = Object.assign(c, t.dark);
    return c;
  }
  function derive(t) {
    var c = colorsFor(t), dark = lum(c.bg) < 0.4, v = {};
    var stage = c.stage || (dark ? mix(c.bg, "#000000", 0.6) : mix(c.accent, c.card, 0.16));
    v["--bg"] = c.bg; v["--card"] = v["--win"] = v["--panel"] = c.card; v["--ink"] = c.ink;
    v["--muted"] = mix(c.ink, c.card, 0.68); v["--line"] = mix(c.ink, c.card, 0.14);
    v["--track"] = mix(c.ink, c.card, 0.09); v["--field"] = mix(c.ink, c.card, 0.04);
    v["--accent"] = c.accent; v["--accent-ink"] = lum(c.accent) > 0.55 ? "#1a1f24" : "#ffffff";
    v["--soft"] = v["--accent-soft"] = mix(c.accent, c.card, dark ? 0.22 : 0.16);
    v["--ok"] = dark ? "#5cc58a" : "#237a4b"; v["--warn"] = dark ? "#e0b050" : "#a86a12"; v["--crit"] = dark ? "#ef7b6e" : "#b83a2e";
    v["--src-hook"] = dark ? "#6aa5e8" : "#2563a8"; v["--src-usage"] = dark ? "#b28ae0" : "#7a4bb0";
    v["--src-timer"] = v["--muted"]; v["--src-device"] = dark ? "#5cc58a" : "#237a4b";
    v["--stage"] = stage; v["--board"] = t.board || (t.id === "robot" ? "#e3b52c" : mix(c.accent, c.card, 0.8));
    v["--radius"] = t.radius + "px";
    v["--font"] = v["--font-body"] = FONTS[t.font][1];
    v["--shadow"] = t.radius >= 20 ? "0 6px 18px " + "rgba(" + rgb(c.accent).join(",") + ",.16)" : dark ? "none" : "0 1px 2px rgba(0,0,0,.05)";
    v["--mascot-filter"] = t.hue ? "hue-rotate(" + t.hue + "deg)" : "none";
    return { vars: v, dark: dark, colors: c };
  }
  function devicePalette(t) {
    if (t.device) return t.device;
    var d = derive(t), c = d.colors, a = c.accent;
    if (d.dark) return { bg: bare(c.bg), cards: bare(c.card), text: bare(c.ink), text2: bare(d.vars["--muted"]), accent: bare(a), green: "788c5d", amber: bare(a), red: "c0392b", track: bare(d.vars["--track"]), mascot: bare(a), eyes: bare(c.bg) };
    return { bg: bare(mix(a, "#000000", 0.14)), cards: bare(mix(a, "#000000", 0.24)), text: "faf9f5", text2: "d8d2c8", accent: bare(a), green: "788c5d", amber: bare(a), red: "c0392b", track: bare(mix(a, "#000000", 0.32)), mascot: bare(a), eyes: "141413" };
  }
  function paint(t) {
    var d = derive(t), root = document.documentElement;
    Object.keys(d.vars).forEach(function (k) { root.style.setProperty(k, d.vars[k]); });
    root.style.colorScheme = d.dark ? "dark" : "light";
    root.dataset.mascot = t.sprites;
    root.removeAttribute("data-theme");
    decorate(t);
  }
  function decorate(t) {
    if (!document.body) { document.addEventListener("DOMContentLoaded", function () { decorate(t); }, { once: true }); return; }
    var box = document.getElementById("dt-deco");
    if (!box) { box = document.createElement("div"); box.id = "dt-deco"; box.setAttribute("aria-hidden", "true"); document.body.prepend(box); }
    box.textContent = "";
    var set = DECOS[t.deco] && DECOS[t.deco][1];
    if (!set) return;
    for (var i = 0; i < 10; i++) {
      var s = document.createElement("span");
      s.textContent = set[i % set.length];
      s.style.left = (i * 10 + Math.random() * 6) + "%"; s.style.animationDelay = (-Math.random() * 12) + "s"; s.style.animationDuration = (10 + Math.random() * 8) + "s";
      box.appendChild(s);
    }
  }

  var cur = null, listeners = [];
  function previewFire(t) { listeners.forEach(function (f) { try { f(t); } catch (e) { /* ignore */ } }); }
  function refreshMascots(done) {   // adds your own mascot folders to the list
    fetch("/api/mascots").then(function (r) { return r.json(); }).then(function (r) {
      if (Array.isArray(r.mascots) && r.mascots.length) { MASCOTS = r.mascots; if (done) done(); }
    }).catch(function () { /* app closed: keep the built-in list */ });
  }
  function fire() { listeners.forEach(function (f) { try { f(cur); } catch (e) { /* page code error must not break theming */ } }); }
  function apply(id, fromUser, transient) {
    var t = find(id) || BUILTIN[0];
    // also the same theme saved again with another mascot or other colours: the app (and the board) must hear about it
    var changed = !cur || cur.id !== t.id || cur.sprites !== t.sprites || JSON.stringify(devicePalette(cur)) !== JSON.stringify(devicePalette(t));
    cur = t; paint(t);
    if (!transient) { try { localStorage.setItem(KEY_ID, t.id); } catch (e) { /* private mode */ } }
    if (fromUser && changed && !transient) {   // the board gets matching colours
      try { fetch("/api/look", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ palette: devicePalette(t), ch: t.sprites }) }); } catch (e) { /* app closed */ }
    }
    fire();
    return t;
  }
  if (darkMQ.addEventListener) darkMQ.addEventListener("change", function () { if (cur) paint(cur); });

  // ---------- styles for the picker ----------
  var css = document.createElement("style");
  css.textContent =
    "#dt-deco{position:fixed;inset:0;pointer-events:none;overflow:hidden;z-index:0}" +
    "#dt-deco span{position:absolute;bottom:-30px;font-size:20px;opacity:.5;animation:dt-up 12s linear infinite}" +
    "@keyframes dt-up{to{transform:translateY(-110vh) rotate(20deg);opacity:0}}" +
    "@media (prefers-reduced-motion:reduce){#dt-deco{display:none}}" +
    ".wrap,.page{position:relative;z-index:1}" +
    "#dt-dialog{border:1px solid var(--line);border-radius:calc(var(--radius) + 4px);background:var(--card);color:var(--ink);font-family:var(--font);padding:0;width:min(560px,94vw);max-height:90vh;box-shadow:0 20px 60px rgba(0,0,0,.35)}" +
    "#dt-dialog::backdrop{background:rgba(0,0,0,.45)}#dt-dialog,#dt-dialog *{box-sizing:border-box}#dt-dialog{overflow-x:hidden}" +
    ".dt-in{padding:20px;display:grid;gap:14px}" +
    ".dt-in h2{margin:0;font-size:20px}.dt-in p{margin:0;color:var(--muted);font-size:14px}" +
    ".dt-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:10px}" +
    ".dt-tile{position:relative;border:2px solid var(--line);background:var(--bg);border-radius:var(--radius);padding:8px;cursor:pointer;text-align:center;font:inherit;color:inherit;display:grid;gap:6px}" +
    ".dt-tile:hover{border-color:var(--accent)}.dt-tile[aria-pressed=true]{border-color:var(--accent);box-shadow:0 0 0 2px var(--accent)}" +
    ".dt-sw{height:46px;border-radius:calc(var(--radius) / 1.6);position:relative;overflow:hidden;border:1px solid rgba(128,128,128,.3)}" +
    ".dt-sw i{position:absolute;left:8px;right:8px;bottom:6px;height:16px;border-radius:5px}.dt-sw b{position:absolute;left:12px;top:7px;width:14px;height:14px;border-radius:50%}" +
    ".dt-tools{position:absolute;top:2px;right:2px;display:flex;gap:2px}" +
    ".dt-tools button{border:0;background:rgba(0,0,0,.5);color:#fff;border-radius:999px;width:22px;height:22px;cursor:pointer;font-size:11px;line-height:1}" +
    ".dt-new{border-style:dashed;align-content:center;min-height:88px;color:var(--muted)}" +
    ".dt-row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}" +
    ".dt-f{display:grid;gap:4px;font-size:13px;color:var(--muted)}" +
    ".dt-f input[type=text],.dt-f select,.dt-f textarea{font:inherit;color:var(--ink);background:var(--field);border:1px solid var(--line);border-radius:10px;padding:7px 10px;width:100%}" +
    ".dt-f input[type=color]{width:100%;height:36px;border:1px solid var(--line);border-radius:10px;padding:2px;background:var(--field);cursor:pointer}" +
    ".dt-f input[type=range]{accent-color:var(--accent);width:100%}" +
    ".dt-cols{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}@media(max-width:420px){.dt-cols{grid-template-columns:repeat(2,1fr)}}" +
    ".dt-two{display:grid;grid-template-columns:1fr 1fr;gap:10px}" +
    ".dt-btn{border:1px solid var(--line);background:var(--bg);color:var(--ink);font:inherit;border-radius:999px;padding:7px 16px;cursor:pointer}" +
    ".dt-btn.p{background:var(--accent);color:var(--accent-ink);border-color:var(--accent);font-weight:600}" +
    ".dt-seg{display:inline-flex;background:var(--track);border-radius:999px;padding:3px;gap:2px}" +
    ".dt-seg button{border:0;background:transparent;font:inherit;color:var(--muted);padding:5px 14px;border-radius:999px;cursor:pointer}" +
    ".dt-seg button[aria-pressed=true]{background:var(--card);color:var(--ink);font-weight:600;box-shadow:0 1px 3px rgba(0,0,0,.2)}" +
    "#dt-dialog :focus-visible{outline:3px solid var(--accent);outline-offset:2px}";
  document.head.appendChild(css);

  // ---------- picker + creator ----------
  function el(tag, attrs) {
    var e = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === "class") e.className = attrs[k]; else if (k === "text") e.textContent = attrs[k];
      else if (k.slice(0, 2) === "on") e.addEventListener(k.slice(2), attrs[k]); else e.setAttribute(k, attrs[k]);
    });
    for (var i = 2; i < arguments.length; i++) if (arguments[i] != null) e.append(arguments[i]);
    return e;
  }
  function toast(m) { var t = document.getElementById("toast"); if (!t) return; t.textContent = m; t.classList.add("on"); setTimeout(function () { t.classList.remove("on"); }, 2400); }
  function encode(t) { var o = Object.assign({}, t); delete o.id; delete o.custom; return "deskbuddy-theme:" + btoa(unescape(encodeURIComponent(JSON.stringify(o)))); }
  function decode(s) {
    s = String(s || "").trim().replace(/^deskbuddy-theme:/, "");
    try { var t = sanitize(JSON.parse(decodeURIComponent(escape(atob(s))))); if (t) { t.id = "c-" + Date.now().toString(36); } return t; } catch (e) { return null; }
  }

  var dlg;
  function open() {
    if (!dlg) { dlg = el("dialog", { id: "dt-dialog", "aria-label": "Tema" }); document.body.appendChild(dlg); dlg.addEventListener("close", function () { if (cur) { paint(cur); fire(); } }); }
    showGrid(); if (!dlg.open) dlg.showModal();
    refreshMascots(function () { if (dlg.open && dlg.querySelector(".dt-grid")) showGrid(); });   // knows if Clawd is already there
  }
  function showGrid() {
    var grid = el("div", { class: "dt-grid" });
    all().forEach(function (t) {
      var c = colorsFor(t);
      var tile = el("button", { class: "dt-tile", "aria-pressed": String(cur && cur.id === t.id), onclick: function () { apply(t.id, true); showGrid(); } },
        el("span", { class: "dt-sw", style: "background:" + c.bg }, el("i", { style: "background:" + c.card }), el("b", { style: "background:" + c.accent })),
        el("span", { text: t.emoji + " " + t.name }));
      var box = el("div", { style: "position:relative" }, tile);
      if (t.custom) {
        box.append(el("span", { class: "dt-tools" },
          el("button", { "aria-label": "Modifica " + t.name, text: "✎", onclick: function () { showEditor(t); } }),
          el("button", { "aria-label": "Elimina " + t.name, text: "✕", onclick: function () {
            ask("Eliminare il tema «" + t.name + "»?", "Elimina").then(function (ok) {
              if (!ok) return;
              saveCustom(loadCustom().filter(function (x) { return x.id !== t.id; }));
              if (cur && cur.id === t.id) apply("robot", true); else showGrid();
            });
          } })));
      }
      grid.appendChild(box);
    });
    grid.appendChild(el("button", { class: "dt-tile dt-new", onclick: function () { showEditor(null); } }, el("span", { text: "＋" }), el("span", { text: "Crea il tuo" })));
    dlg.replaceChildren(el("div", { class: "dt-in" },
      el("h2", { text: "Scegli il tema" }), el("p", { text: "Cambia colori, mascotte e carattere di tutta l'app. Anche la scheda riceve i colori." }), grid,
      el("div", { class: "dt-row", style: "justify-content:flex-end" }, el("button", { class: "dt-btn", text: "Chiudi", onclick: function () { dlg.close(); } }))));
  }
  function showEditor(src) {
    var editing = src && src.custom ? src.id : null;
    var base = src || cur;
    var d = { id: editing || "c-" + Date.now().toString(36), name: editing ? base.name : "Il mio tema", emoji: base.emoji, sprites: base.sprites, hue: base.hue,
      radius: base.radius, font: base.font, deco: base.deco, custom: true, colors: Object.assign({}, colorsFor(base)) };
    delete d.colors.stage;
    function live() { paint(d); }
    function field(label, input) { return el("label", { class: "dt-f" }, label, input); }
    function color(k, label) { var i = el("input", { type: "color", value: d.colors[k] }); i.addEventListener("input", function () { d.colors[k] = i.value; live(); }); return field(label, i); }
    var name = el("input", { type: "text", maxlength: "24", value: d.name }); name.addEventListener("input", function () { d.name = name.value; });
    var hue = el("input", { type: "range", min: "0", max: "359", value: String(d.hue), "aria-label": "Tinta della mascotte" }); hue.addEventListener("input", function () { d.hue = +hue.value; live(); });
    var rad = el("input", { type: "range", min: "0", max: "28", value: String(d.radius), "aria-label": "Arrotondamento" }); rad.addEventListener("input", function () { d.radius = +rad.value; live(); });
    var font = el("select", {}); Object.keys(FONTS).forEach(function (k) { var o = el("option", { value: k, text: FONTS[k][0] }); if (k === d.font) o.selected = true; font.appendChild(o); });
    font.addEventListener("change", function () { d.font = font.value; live(); });
    var deco = el("select", {}); Object.keys(DECOS).forEach(function (k) { var o = el("option", { value: k, text: DECOS[k][0] }); if (k === d.deco) o.selected = true; deco.appendChild(o); });
    deco.addEventListener("change", function () { d.deco = deco.value; live(); });
    var mas = el("select", { "aria-label": "Mascotte" });
    function fillMascots() {
      mas.replaceChildren();
      MASCOTS.forEach(function (m) { var o = el("option", { value: m.id, text: m.emoji + " " + m.name }); if (m.id === d.sprites) o.selected = true; mas.appendChild(o); });
    }
    fillMascots(); refreshMascots(fillMascots);
    mas.addEventListener("change", function () {
      d.sprites = mas.value; var m = MASCOTS.filter(function (x) { return x.id === d.sprites; })[0]; d.emoji = m ? m.emoji : "🎨";
      live(); previewFire(d);   // the mascot on the page changes while you choose
    });
    var code = el("textarea", { rows: "2", placeholder: "Incolla qui il codice di un tema", "aria-label": "Codice del tema" });
    function selected() { return MASCOTS.filter(function (x) { return x.id === d.sprites; })[0]; }
    var mrow = el("div", { class: "dt-row" });
    function paintMrow() {
      mrow.replaceChildren(el("button", { class: "dt-btn", text: "＋ Mascotte da GIF", onclick: openMaker }));
      var m = selected();
      if (m && m.user) {
        mrow.append(el("button", { class: "dt-btn", text: "Elimina «" + m.name + "»", onclick: function () {
            ask("Eliminare la mascotte «" + m.name + "»?", "Elimina").then(function (ok) {
              if (!ok) return;
              fetch("/api/mascot/delete", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: m.id }) })
                .then(function (r) { return r.json(); }).then(function () { d.sprites = "robot"; d.emoji = "🤖"; refreshMascots(function () { showEditor(d); }); });
            });
          } }));
      }
    }
    mas.addEventListener("change", paintMrow);
    function openMaker() {
      loadScript("/mascot_maker.js", function () {
        MascotMaker.open(dlg, {
          onSaved: function (res) { d.sprites = res.id; d.emoji = res.emoji || d.emoji; refreshMascots(function () { showEditor(d); }); },
          onCancel: function () { showEditor(d); } });
      });
    }
    paintMrow();
    var extra = el("details", {}, el("summary", { text: "Più opzioni", style: "cursor:pointer;color:var(--muted)" }),
      el("div", { class: "dt-two", style: "margin-top:10px" }, field("Tinta della mascotte", hue), field("Arrotondamento", rad)));
    var share = el("details", {}, el("summary", { text: "Condividi o importa", style: "cursor:pointer;color:var(--muted)" }),
      el("div", { class: "dt-f", style: "margin-top:10px" },
        el("div", { class: "dt-row" }, el("button", { class: "dt-btn", text: "Copia il codice di questo tema", onclick: function () {
          var c = encode(sanitize(d)); (navigator.clipboard ? navigator.clipboard.writeText(c) : Promise.reject()).then(function () { toast("Codice copiato: mandalo a chi vuoi"); }, function () { code.value = c; code.select(); toast("Copia a mano il testo qui sotto"); });
        } })),
        "Hai ricevuto un codice?", code,
        el("div", { class: "dt-row" }, el("button", { class: "dt-btn", text: "Importa", onclick: function () {
          var t = decode(code.value); if (!t) { toast("Codice non valido"); return; }
          var list = loadCustom(); list.push(t); saveCustom(list); apply(t.id, true); showGrid(); toast("Tema «" + t.name + "» importato");
        } }))));
    dlg.replaceChildren(el("div", { class: "dt-in" },
      el("h2", { text: editing ? "Modifica il tema" : "Crea il tuo tema" }),
      field("Nome", name),
      field("Mascotte", mas), mrow,
      el("div", { class: "dt-cols" }, color("bg", "Sfondo"), color("card", "Schede"), color("ink", "Testo"), color("accent", "Accento")),
      extra, share,
      el("div", { class: "dt-row" },
        el("button", { class: "dt-btn p", text: "Salva", onclick: function () {
          var t = sanitize(d); t.id = d.id;
          var list = loadCustom().filter(function (x) { return x.id !== t.id; }); list.push(t); saveCustom(list);
          apply(t.id, true); showGrid();
        } }),
        el("button", { class: "dt-btn", text: "Annulla", onclick: function () { paint(cur); fire(); showGrid(); } }))));
    live(); previewFire(d);
  }
  var loaded = {};
  function loadScript(src, cb) {
    if (loaded[src] === true) { cb(); return; }
    if (loaded[src]) { loaded[src].push(cb); return; }
    loaded[src] = [cb];
    var sc = document.createElement("script"); sc.src = src;
    sc.onload = function () { var q = loaded[src]; loaded[src] = true; q.forEach(function (f) { f(); }); };
    sc.onerror = function () { loaded[src] = null; toast("Non riesco a caricare il creatore"); };
    document.head.appendChild(sc);
  }

  // ---------- start ----------
  var q = null;
  try { q = new URLSearchParams(location.search).get("theme"); } catch (e) { /* ignore */ }
  var saved = null;
  try { saved = localStorage.getItem(KEY_ID); } catch (e) { /* ignore */ }
  var startId = q === "cats" || q === "robot" || (q && find(q)) ? q : saved;
  cur = find(startId) || BUILTIN[0];
  try {   // /?mascot=clawd shows that mascot with the current theme (handy for previews)
    var qm = new URLSearchParams(location.search).get("mascot");
    if (qm && /^[a-z0-9_-]{1,32}$/.test(qm)) cur = Object.assign({}, cur, { sprites: qm });
  } catch (e) { /* ignore */ }
  paint(cur);

  window.DeskTheme = {
    current: function () { return cur; },
    list: all,
    apply: function (id) { return apply(id, true); },
    // show a theme without saving it nor touching the board (the random-characters mode), and go back to the saved one
    palette: function (id) { return devicePalette(find(id) || BUILTIN[0]); },
    show: function (id) { return apply(id, false, true); },
    restore: function () { var id = null; try { id = localStorage.getItem(KEY_ID); } catch (e) { /* ignore */ } return apply(id || BUILTIN[0].id, false, true); },
    onChange: function (fn) { listeners.push(fn); try { fn(cur); } catch (e) { /* ignore */ } },
    mount: function (btn) { btn.addEventListener("click", open); },
    open: open
  };
})();
