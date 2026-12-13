/* Desk Buddy mascot importer. Loaded on demand by theme.js (Tema → Crea mascotte).
 *
 * Drop in one or more animated GIFs and say which animation each one is for. The app converts
 * them with deskbuddy/gif_anim.py into the firmware's own animation format (a stage of 55x37
 * cells of 4 px, at most 16 colours with index 0 = transparent, durations in ms) and the
 * preview here is exactly what the board will show. The finished .dba / .h files can be
 * downloaded, and a saved mascot keeps its .dba for the board.
 *
 *   MascotMaker.open(dialogEl, { onSaved(res), onCancel() })
 */
(function () {
  "use strict";
  var STAGE_W = 55, STAGE_H = 37, CELL = 4;

  function el(tag, attrs) {
    var e = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === "class") e.className = attrs[k]; else if (k === "text") e.textContent = attrs[k];
      else if (k.slice(0, 2) === "on") e.addEventListener(k.slice(2), attrs[k]); else e.setAttribute(k, attrs[k]);
    });
    for (var i = 2; i < arguments.length; i++) if (arguments[i] != null) e.append(arguments[i]);
    return e;
  }
  function toast(m) { var t = document.getElementById("toast"); if (!t) return; t.textContent = m; t.classList.add("on"); setTimeout(function () { t.classList.remove("on"); }, 3000); }
  function kb(b) { return (b / 1024).toFixed(b < 10240 ? 1 : 0) + " KB"; }
  function api(path, body) {
    return fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then(function (r) { return r.json(); });
  }

  // which animation(s) a GIF fills in
  var SLOTS = [
    ["walking", "Cammina", ["walking"]], ["crab_walking", "Cammina di lato", ["crab_walking"]], ["waving", "Saluta", ["waving"]],
    ["jumping", "Salta", ["jumping"]], ["jumping_happy", "Salta felice", ["jumping_happy"]], ["pointing", "Indica", ["pointing"]],
    ["dancing", "Balla", ["dancing"]], ["laptop", "Lavora al portatile", ["laptop"]], ["cloud", "Nuvola", ["cloud"]],
    ["magnifier", "Lente", ["magnifier"]], ["racing_car", "Corsa (veicolo)", ["racing_car"]], ["trumpet", "Musica (strumento)", ["trumpet"]],
    ["basketball", "Basket", ["basketball"]], ["skateboard", "Skateboard", ["skateboard"]], ["soccer", "Calcio", ["soccer"]],
    ["sailing", "Barca", ["sailing"]], ["lurking", "Sbircia", ["lurking"]], ["sleep", "Dorme", ["sleep"]], ["face", "Faccia", ["face"]]];
  // i personaggi che hanno tutte le scene: uno fa quelle che la mascotte non ha
  var BASES = [["clawd", "🦀 Clawd"], ["robot", "🤖 Robot"], ["cats", "🐱 Gatto"], ["dogs", "🐶 Cagnolino"], ["penguins", "🐧 Pinguino"], ["pandas", "🐼 Panda"], ["chiaretta", "👧 Chiaretta"]];

  function open(dlg, opts) {
    opts = opts || {};
    var rows = [], timer = null, t0 = performance.now();
    var name = el("input", { type: "text", maxlength: "24", placeholder: "Come si chiama?", "aria-label": "Nome" });
    var emoji = el("input", { type: "text", maxlength: "4", value: "🐾", "aria-label": "Emoji", style: "text-align:center" });
    var list = el("div", { style: "display:grid;gap:12px" });
    var notice = el("div", { style: "display:none;border:1px solid var(--warn,#a86a12);border-radius:12px;padding:10px 12px;font-size:13px" });
    var info = el("div", { class: "dt-cap", style: "font-size:13px;color:var(--muted);min-height:18px" });
    var mock = el("canvas", { width: "120", height: "160", "aria-label": "Anteprima sulla scheda 240 per 320", style: "width:120px;height:160px;border-radius:8px;border:1px solid var(--line);background:#000;image-rendering:pixelated;flex:none" });
    var file = el("input", { type: "file", accept: "image/gif,image/webp,image/png", multiple: "multiple", style: "display:none" });
    var drop = el("label", { style: "display:grid;gap:4px;place-items:center;text-align:center;border:2px dashed var(--line);border-radius:var(--radius);padding:18px;cursor:pointer;color:var(--muted)" },
      el("span", { text: "🖼️", style: "font-size:28px" }), el("span", { text: "Trascina qui una GIF animata, o tocca per sceglierla" }), file);

    var base = el("select", { "aria-label": "Personaggio base per le scene che mancano" });
    base.appendChild(el("option", { value: "", text: "Scegli…" }));
    BASES.forEach(function (b) { base.appendChild(el("option", { value: b[0], text: b[1] })); });
    base.addEventListener("change", function () { render(); });
    var baseHint = el("strong", { style: "font-size:13px" });
    var baseRow = el("label", { class: "dt-f", style: "display:none;gap:4px" }, baseHint,
      el("span", { text: "Le fa questo personaggio, così com'è (colori compresi). Aggiungi altre GIF per sostituirle.", style: "font-size:12px;color:var(--muted)" }), base);

    function nextSlot() { var u = {}; rows.forEach(function (r) { u[r.slot] = 1; }); for (var i = 0; i < SLOTS.length; i++) if (!u[SLOTS[i][0]]) return SLOTS[i][0]; return "walking"; }

    function addFiles(files) {
      Array.prototype.forEach.call(files, function (f) {
        if (!/^image\//.test(f.type) && !/\.(gif|webp|png)$/i.test(f.name)) { toast("«" + f.name + "» non è una GIF"); return; }
        if (f.size > 8 * 1024 * 1024) { toast("«" + f.name + "» è troppo grande (max 8 MB)"); return; }
        var fr = new FileReader();
        fr.onload = function () {
          var row = { file: f.name, data: fr.result, slot: nextSlot(), p: { width: 32, colors: 16, background: "auto", speed: 100 }, res: null, img: null, busy: true, err: "" };
          rows.push(row);
          if (!name.value) name.value = f.name.replace(/\.[a-z0-9]+$/i, "").slice(0, 24);
          render(); convert(row);
        };
        fr.readAsDataURL(f);
      });
    }
    var pending = new WeakMap();
    function convert(row, delay) {
      clearTimeout(pending.get(row));
      pending.set(row, setTimeout(function () {
        row.busy = true; row.err = ""; render();
        api("/api/gif/convert", { gif: row.data, name: row.file.replace(/\.[a-z0-9]+$/i, ""), width: row.p.width, colors: row.p.colors, background: row.p.background, speed: row.p.speed })
          .then(function (r) {
            row.busy = false;
            if (!r.ok) { row.res = null; row.err = r.error || "Non riesco a convertire"; if (r.need_pillow) showPillow(); render(); return; }
            row.res = r; row.img = new Image(); row.img.onload = function () { render(); }; row.img.src = r.strip;
          }).catch(function () { row.busy = false; row.err = "L'app non risponde: è ancora aperta?"; render(); });
      }, delay || 0));
    }
    function showPillow() {
      notice.style.display = "block"; notice.replaceChildren(el("strong", { text: "Serve Pillow per le GIF. " }),
        "Apri un terminale e scrivi: ", el("code", { text: "python -m pip install --user pillow" }), ", poi riavvia Desk Buddy.");
    }
    file.addEventListener("change", function () { addFiles(file.files); file.value = ""; });
    ["dragover", "dragenter"].forEach(function (ev) { drop.addEventListener(ev, function (e) { e.preventDefault(); drop.style.borderColor = "var(--accent)"; }); });
    ["dragleave", "drop"].forEach(function (ev) { drop.addEventListener(ev, function () { drop.style.borderColor = ""; }); });
    drop.addEventListener("drop", function (e) { e.preventDefault(); if (e.dataTransfer && e.dataTransfer.files) addFiles(e.dataTransfer.files); });

    var thumbs = [];
    function render() {
      list.replaceChildren(); thumbs = [];
      rows.forEach(function (r, i) {
        var res = r.res, th = el("canvas", { "aria-hidden": "true", width: String(res ? res.w * CELL : 64), height: String(res ? res.h * CELL : 64), style: "max-width:110px;max-height:74px;image-rendering:pixelated;background:var(--stage);border-radius:8px;flex:none" });
        if (res) thumbs.push({ cv: th, r: r });
        var sel = el("select", { "aria-label": "Animazione per " + r.file });
        SLOTS.forEach(function (s) { var o = el("option", { value: s[0], text: s[1] }); if (s[0] === r.slot) o.selected = true; sel.appendChild(o); });
        sel.addEventListener("change", function () { rows.forEach(function (x, j) { if (j !== i && x.slot === sel.value) x.slot = r.slot; }); r.slot = sel.value; render(); });
        var stats = r.busy ? "Converto…" : r.err ? r.err : res.w + "×" + res.h + " celle = " + res.w * CELL + "×" + res.h * CELL + " px · " + res.frames + " fotogrammi · " + res.colors + " colori · " + kb(res.dba_bytes) + (res.notes.length ? " · " + res.notes[0] : "") + (res.over ? " · TROPPO PESANTE (max " + kb(res.limits.anim_bytes) + "): riduci la dimensione" : "");
        list.appendChild(el("div", { style: "display:grid;gap:6px" },
          el("div", { class: "dt-row", style: "flex-wrap:nowrap;align-items:flex-start" }, th,
            el("div", { style: "flex:1;min-width:0;display:grid;gap:4px" }, el("div", { text: r.file, style: "font-size:13px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" }), sel,
              el("div", { style: "font-size:12px;color:" + (r.err || (res && res.over) ? "var(--crit,#b83a2e)" : "var(--muted)"), text: stats })),
            el("button", { class: "dt-btn", "aria-label": "Togli " + r.file, text: "✕", style: "padding:4px 10px", onclick: function () { rows.splice(i, 1); render(); } }))));
      });
      // finché la mascotte non ha tutte le scene, quelle che mancano le fa un personaggio base, così com'è (stessi colori)
      var covered = {}; rows.forEach(function (r) { covered[r.slot] = 1; });
      var missing = SLOTS.filter(function (s) { return !covered[s[0]]; }).length;
      baseRow.style.display = rows.length && missing ? "grid" : "none";
      baseHint.textContent = missing === 1 ? "Manca 1 scena: chi la fa?" : "Mancano " + missing + " scene su " + SLOTS.length + ": chi le fa?";
      var ready = rows.filter(function (r) { return r.res; }), total = 0, seen = {};
      ready.forEach(function (r) { if (!seen[r.slot]) { seen[r.slot] = 1; total += r.res.dba_bytes * 1; } });
      var tooBig = ready.some(function (r) { return r.res.over; }), LIM = (ready[0] && ready[0].res.limits) || { mascot_bytes: 200 * 1024, anim_bytes: 24 * 1024, anim_ms: 4000 }, bad = total > LIM.mascot_bytes;
      info.textContent = !rows.length ? "Una GIF per scena. Ognuna: al massimo " + kb(LIM.anim_bytes) + " e " + LIM.anim_ms / 1000 + " secondi, 55×37 celle (220×148 px), 16 colori. In tutto " + kb(LIM.mascot_bytes) + " per mascotte."
        : "Peso sulla scheda: " + kb(total) + " su " + kb(LIM.mascot_bytes) + (bad ? " — troppo: togli una GIF." : tooBig ? " — una GIF è troppo pesante." : ".");
      ready.blocked = bad || tooBig || (missing > 0 && !base.value);
      save.disabled = !ready.length || ready.blocked; save.style.opacity = save.disabled ? ".5" : "1";
      drawMock();
    }

    var mctx = mock.getContext("2d");
    function frameOf(r, now) { var res = r.res; return Math.floor((now - t0) / 1000 * res.fps) % res.frames; }
    function drawMock() {   // the board screen at half size; the stage (55x37 cells) is dashed
      var now = performance.now(), px = CELL / 2;
      mctx.imageSmoothingEnabled = false;
      mctx.fillStyle = "#000"; mctx.fillRect(0, 0, 120, 160);
      mctx.fillStyle = "#1f1f1e"; mctx.fillRect(5, 5, 110, 22); mctx.fillRect(5, 31, 110, 22);
      mctx.fillStyle = "#d97757"; mctx.fillRect(9, 20, 28, 4); mctx.fillRect(9, 46, 56, 4);
      mctx.strokeStyle = "rgba(255,255,255,.25)"; mctx.setLineDash([3, 3]); mctx.strokeRect(5.5, 58.5, STAGE_W * px, STAGE_H * px);
      var r = rows.filter(function (x) { return x.res && x.img && x.img.complete; })[0]; if (!r) return;
      var res = r.res, k = frameOf(r, now), fw = res.w * CELL, fh = res.h * CELL;
      mctx.drawImage(r.img, k * fw, 0, fw, fh, 5 + res.ox * px, 58 + res.oy * px, fw / 2, fh / 2);
    }
    timer = setInterval(function () {
      if (!document.body.contains(mock)) { clearInterval(timer); return; }
      var now = performance.now();
      thumbs.forEach(function (t) {
        var r = t.r, res = r.res; if (!res || !r.img || !r.img.complete) return;
        var fw = res.w * CELL, fh = res.h * CELL, ctx = t.cv.getContext("2d"), k = frameOf(r, now);
        ctx.clearRect(0, 0, fw, fh); ctx.drawImage(r.img, k * fw, 0, fw, fh, 0, 0, fw, fh);
      });
      drawMock();
    }, 60);

    var save = el("button", { class: "dt-btn p", text: "Salva", onclick: function () {
      var nm = name.value.trim();
      if (!nm) { name.focus(); toast("Dai un nome alla mascotte"); return; }
      var strips = {};
      rows.filter(function (r) { return r.res; }).forEach(function (r) {
        var slot = SLOTS.filter(function (s) { return s[0] === r.slot; })[0];
        slot[2].forEach(function (a) { strips[a] = { png: r.res.strip, frames: r.res.frames, fps: r.res.fps, dba: r.res.dba }; });
      });
      if (!strips.walking) { var any = rows.filter(function (r) { return r.res; })[0].res; strips.walking = { png: any.strip, frames: any.frames, fps: any.fps, dba: any.dba }; }   // the fallback must exist
      var em = emoji.value.trim() || "🐾";
      var meta = { name: nm, emoji: em,
        say: { waving: "Ciao!", dancing: "Ballo", jumping_happy: "Evviva!", walking: "Passeggiata", laptop: "Al lavoro", sleep: "Zzz…", lurking: "Cucù!", face: nm + "?" },
        icons: { waving: "👋", dancing: "🎶", jumping_happy: "🎉", walking: "🐾", laptop: "💻", sleep: "💤", lurking: "🙈", face: em } };
      save.disabled = true;
      api("/api/mascot/save", { id: "", meta: meta, strips: strips, fill: base.value || "clawd" })
        .then(function (r) { save.disabled = false; if (!r.ok) { toast(r.error || "Non riesco a salvare"); return; } clearInterval(timer); toast("Mascotte «" + nm + "» salvata"); if (opts.onSaved) opts.onSaved(r); })
        .catch(function () { save.disabled = false; toast("L'app non risponde: è ancora aperta?"); });
    } });
    save.disabled = true; save.style.opacity = ".5";

    dlg.replaceChildren(el("div", { class: "dt-in" },
      el("h2", { text: "Crea una mascotte da una GIF" }),
      el("div", { style: "display:grid;grid-template-columns:1fr 70px;gap:10px" }, el("label", { class: "dt-f" }, "Nome", name), el("label", { class: "dt-f" }, "Emoji", emoji)),
      drop, notice, list, baseRow,
      el("div", { class: "dt-row", style: "align-items:flex-start;flex-wrap:nowrap" }, mock,
        el("div", { style: "display:grid;gap:6px;flex:1;min-width:0" }, el("strong", { text: "Sulla scheda (240×320)", style: "font-size:13px" }), info)),
      el("div", { class: "dt-row" }, save, el("button", { class: "dt-btn", text: "Annulla", onclick: function () { clearInterval(timer); if (opts.onCancel) opts.onCancel(); } }))));
    render();
  }

  window.MascotMaker = { open: open };
})();
