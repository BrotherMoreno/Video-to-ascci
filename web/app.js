/* ASVI (Android / navegador) - interfaz. Desarrollado por Brother Pablo Moreno (@BrotherMoreno). */
(function () {
  "use strict";
  const A = window.ASVI;
  const $ = (s, r = document) => r.querySelector(s);
  const el = (tag, attrs = {}, ...kids) => {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === "class") e.className = v; else if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else e.setAttribute(k, v);
    }
    kids.flat().forEach((c) => e.append(c)); return e;
  };
  const AUTHOR = { name: "Brother Pablo Moreno", gh: "@BrotherMoreno", url: "https://github.com/BrotherMoreno", repo: "https://github.com/BrotherMoreno/Video-to-ascci", license: "CC BY-NC-ND 4.0", version: "3.0.0" };

  let S = { ...A.DEFAULTS };
  const registry = [];
  let media = null;          // {kind, el, w, h, name, url}
  let dirty = true, exporting = false, cancelFlag = false;
  let state = A.newState(), lastT = -1;
  const pv = $("#pv");

  /* ---------------- tema ---------------- */
  function setTheme(t) {
    document.documentElement.dataset.theme = t;
    $("#themeBtn").textContent = t === "dark" ? "Modo claro" : "Modo oscuro";
    try { localStorage.setItem("asviTheme", t); } catch (_) {}
  }
  (function () { let t = null; try { t = localStorage.getItem("asviTheme"); } catch (_) {}
    if (!t) t = matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark"; setTheme(t); })();
  $("#themeBtn").onclick = () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");

  /* ---------------- controles ---------------- */
  const touch = () => { dirty = true; state = A.newState(); };
  function slider(host, label, key, min, max, step, fmt = (v) => v) {
    const out = el("b"), inp = el("input", { type: "range", min, max, step, "aria-label": label });
    const sync = () => { inp.value = S[key]; out.textContent = fmt(+S[key]); inp.style.setProperty("--pct", ((S[key] - min) / (max - min)) * 100 + "%"); };
    inp.oninput = () => { S[key] = +inp.value; sync(); touch(); };
    host.append(el("div", { class: "row" }, el("div", { class: "lab" }, el("span", {}, label), out), inp));
    registry.push(sync); sync();
  }
  function check(host, label, key) {
    const inp = el("input", { type: "checkbox" });
    inp.onchange = () => { S[key] = inp.checked; touch(); };
    host.append(el("label", { class: "check" }, inp, label));
    registry.push(() => (inp.checked = !!S[key])); inp.checked = !!S[key];
  }
  function segmented(host, items, key, onchange) {
    host.innerHTML = "";
    items.forEach(([val, txt]) => {
      const b = el("button", { type: "button", "aria-pressed": S[key] === val }, txt);
      b.onclick = () => { S[key] = val; [...host.children].forEach((c) => c.setAttribute("aria-pressed", c === b)); touch(); onchange && onchange(); };
      host.append(b);
    });
  }
  const HEXRE = /^#[0-9a-fA-F]{6}$/;
  function colorPicker(host, key, presets, onchange) {
    const well = el("span"), pick = el("input", { type: "color", "aria-label": "Elegir color" });
    const hex = el("input", { type: "text", class: "mono", maxlength: 7, "aria-label": "Color en hexadecimal" });
    const sw = el("div", { class: "swatches" });
    const set = (v, user = true) => {
      S[key] = v.toLowerCase(); well.style.background = S[key]; pick.value = S[key]; hex.value = S[key];
      [...sw.children].forEach((b) => b.setAttribute("aria-pressed", b.dataset.c === S[key]));
      if (user) { touch(); onchange && onchange(); }
    };
    presets.forEach((c) => { const b = el("button", { class: "sw", type: "button", "data-c": c, "aria-label": "Color " + c, "aria-pressed": false }); b.style.background = c; b.onclick = () => set(c); sw.append(b); });
    pick.oninput = () => set(pick.value);
    hex.oninput = () => { let v = hex.value.trim(); if (v && v[0] !== "#") v = "#" + v; if (HEXRE.test(v)) set(v); };
    host.append(el("div", { class: "colorrow" }, el("label", { class: "well" }, well, pick), hex), sw);
    set(S[key], false); registry.push(() => set(S[key], false));
  }
  const COLORS = ["#ffffff", "#3ddc84", "#00e5ff", "#4f8cff", "#9b6bff", "#ff4fd8", "#ff5a5a", "#ffb000", "#ffe14d", "#ff8a3d", "#b6ff3d", "#9aa3b2"];
  const BGS = ["#000000", "#0b1020", "#111111", "#1b1b2f", "#00140a", "#ffffff", "#f5efe0", "#e8f0ff"];
  const SIZES = [[960, "540p"], [1280, "720p"], [1920, "1080p"]];

  function build() {
    const c = $("#secConv");
    slider(c, "Columnas (más = más detalle)", "cols", 40, 300, 2);
    const size = el("div", { class: "seg", role: "group", "aria-label": "Tamaño de salida" });
    segmented(size, SIZES.map(([v, t]) => [v, t]), "out_long");
    c.append(el("div", { class: "row" }, el("label", {}, "Tamaño de salida (lado largo)"), size));
    registry.push(() => [...size.children].forEach((b, i) => b.setAttribute("aria-pressed", SIZES[i][0] === S.out_long)));
    slider(c, "Umbral (oculta lo oscuro)", "threshold", 0, 100, 1, (v) => v + "%");
    slider(c, "Contraste", "contrast", 0.5, 2.5, 0.05, (v) => v.toFixed(2));
    slider(c, "Curva de tonos (menos = más letras densas)", "tone", 0.4, 1.6, 0.05, (v) => v.toFixed(2));
    slider(c, "Estabilidad de las letras", "stability", 0, 100, 5, (v) => (v === 0 ? "cambian siempre" : v + " %"));
    c.append(el("span", { class: "hint" }, "En 0 las letras centellean con cada cuadro. Más alto = más calmadas."));
    const cs = el("select", { "aria-label": "Conjunto de caracteres" }, ...Object.keys(A.CHARSETS).map((k) => el("option", { value: k }, k)));
    const ct = el("input", { type: "text", class: "mono", "aria-label": "Caracteres de oscuro a claro" });
    cs.onchange = () => { S.charset = cs.value; S.chars = A.CHARSETS[S.charset]; ct.value = S.chars; touch(); };
    ct.oninput = () => { S.chars = ct.value; touch(); };
    c.append(el("div", { class: "row" }, el("label", {}, "Caracteres (de oscuro a claro)"), cs, ct));
    registry.push(() => { cs.value = S.charset; ct.value = S.chars; }); cs.value = S.charset; ct.value = S.chars;
    check(c, "Invertir brillo", "invert");
    c.append(el("button", { class: "ghost wide", onclick: resetAll }, "Restablecer ajustes"));

    const col = $("#secColor");
    const seg = el("div", { class: "seg", role: "group", "aria-label": "Modo de color" });
    const body = el("div", { style: "display:grid;gap:14px" });
    const renderBody = () => {
      body.innerHTML = "";
      if (S.color_mode === "Original") {
        const h = el("div", { style: "display:grid;gap:14px" });
        slider(h, "Intensidad del color", "color_boost", 0.5, 2.5, 0.05, (v) => v.toFixed(2));
        slider(h, "Brillo del texto", "brightness", 0.5, 3, 0.05, (v) => v.toFixed(2));
        slider(h, "Blancos más brillantes", "white_lift", 0, 1, 0.05, (v) => Math.round(v * 100) + " %");
        body.append(h);
      } else if (S.color_mode === "Un color") {
        const h = el("div", { class: "row" }, el("label", {}, "Color de los caracteres")); colorPicker(h, "color1", COLORS); body.append(h);
      } else if (S.color_mode === "Degradado") {
        const bar = el("div", { class: "gradbar" }); const upd = () => (bar.style.background = `linear-gradient(to right, ${S.color1}, ${S.color2})`);
        const h1 = el("div", { class: "row" }, el("label", {}, "Zonas oscuras")); colorPicker(h1, "color1", COLORS, upd);
        const h2 = el("div", { class: "row" }, el("label", {}, "Zonas claras")); colorPicker(h2, "color2", COLORS, upd);
        body.append(h1, h2, bar); upd();
      } else {
        const grid = el("div", { class: "pal" });
        Object.entries(A.PALETTES).forEach(([name, stops]) => {
          const chip = el("i"); chip.style.background = `linear-gradient(to right, ${stops.join(",")})`;
          const b = el("button", { type: "button", "aria-pressed": S.palette === name }, chip, name);
          b.onclick = () => { S.palette = name; [...grid.children].forEach((x) => x.setAttribute("aria-pressed", x === b)); touch(); };
          grid.append(b);
        });
        body.append(grid);
      }
    };
    segmented(seg, A.COLOR_MODES.map((m) => [m, m]), "color_mode", renderBody);
    col.append(seg, body); renderBody();
    slider(col, "Niveles de color (menos = más estable)", "color_levels", 0, 64, 2, (v) => (v < 2 ? "todos" : v));
    slider(col, "Color de fondo de cada celda", "fill", 0, 1, 0.05, (v) => Math.round(v * 100) + "%");
    col.append(el("span", { class: "hint" }, "En 0 % solo se ven las letras sobre el fondo limpio."));
    const bgRow = el("div", { class: "row" }, el("label", {}, "Color de fondo")); colorPicker(bgRow, "bg_color", BGS); col.append(bgRow);
    A._renderBody = renderBody; A._modeSeg = seg;

    slider($("#secApp"), "Grosor de las letras (negrita desde 50 %)", "weight", 0, 1, 0.05, (v) => Math.round(v * 100) + "%");
  }
  function resetAll() {
    const keep = {}; S = { ...A.DEFAULTS, ...keep };
    [...A._modeSeg.children].forEach((b, i) => b.setAttribute("aria-pressed", A.COLOR_MODES[i] === S.color_mode));
    A._renderBody(); registry.forEach((f) => f()); touch();
  }

  /* ---------------- abrir archivo ---------------- */
  const openFile = () => $("#fileInput").click();
  $("#openBtn").onclick = $("#openBtn2").onclick = openFile;
  $("#fileInput").onchange = (e) => { const f = e.target.files[0]; e.target.value = ""; if (f) loadFile(f); };
  const fmtT = (s) => { s = Math.max(0, Math.round(s || 0)); return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0"); };
  function say(t, cls) { const m = $("#msg"); m.textContent = t || ""; m.className = "msg" + (cls ? " " + cls : ""); }

  async function loadFile(file) {
    try {
      if (media && media.url) URL.revokeObjectURL(media.url);
      if (media && media.kind === "video") { media.el.pause(); media.el.remove(); }
      const url = URL.createObjectURL(file);
      const isImg = file.type.startsWith("image/");
      if (isImg) {
        const img = new Image(); img.src = url; await img.decode();
        media = { kind: "image", el: img, w: img.naturalWidth, h: img.naturalHeight, name: file.name, url };
        $("#transport").hidden = true;
      } else {
        const v = document.createElement("video");
        v.muted = true; v.loop = true; v.playsInline = true; v.preload = "auto"; v.src = url;
        v.style.cssText = "position:fixed;width:1px;height:1px;opacity:0;pointer-events:none";
        document.body.append(v);
        await new Promise((ok, bad) => { v.onloadeddata = ok; v.onerror = () => bad(new Error("No se pudo abrir ese video en este dispositivo.")); });
        media = { kind: "video", el: v, w: v.videoWidth, h: v.videoHeight, name: file.name, url };
        $("#transport").hidden = false;
        try { await v.play(); } catch (_) {}
      }
      document.body.classList.toggle("is-image", media.kind === "image");
      $("#fileinfo").textContent = media.kind === "image" ? `${media.name} · ${media.w}×${media.h}` : `${media.name} · ${media.w}×${media.h} · ${fmtT(media.el.duration)}`;
      $("#goBtn").textContent = media.kind === "image" ? "Crear imagen ASCII" : "Crear video ASCII";
      $("#goBtn").disabled = false; $("#stage").classList.add("has"); touch(); say("Listo. Ajusta las opciones viendo el resultado.");
      setPlayIcon();
    } catch (e) { say(e.message || String(e), "err"); }
  }

  /* ---------------- vista previa ---------------- */
  function previewSettings() { return { ...S, out_long: Math.min(S.out_long, 960) }; }
  function drawPreview() {
    if (!media) return;
    const s = previewSettings(), P = A.prepare(s), G = A.geometry(media.w, media.h, s);
    A.render(pv, media.el, media.w, media.h, s, P, G, state);
    if (media.kind === "video") lastT = media.el.currentTime;
  }
  function tick() {
    if (media && !exporting) {
      if (media.kind === "video") {
        const v = media.el, playing = !v.paused && !v.ended;
        if (dirty || (playing && v.currentTime !== lastT)) { dirty = false; drawPreview(); }
        if (!seeking) { $("#seek").value = (v.currentTime / (v.duration || 1)) * 1000; setPct(); }
        $("#time").textContent = `${fmtT(v.currentTime)} / ${fmtT(v.duration)}`;
      } else if (dirty) { dirty = false; drawPreview(); }
    }
    requestAnimationFrame(tick);
  }
  const setPct = () => $("#seek").style.setProperty("--pct", $("#seek").value / 10 + "%");
  let seeking = false;
  $("#seek").addEventListener("pointerdown", () => (seeking = true));
  $("#seek").addEventListener("input", () => { if (media && media.kind === "video") { media.el.currentTime = ($("#seek").value / 1000) * media.el.duration; state = A.newState(); dirty = true; setPct(); } });
  $("#seek").addEventListener("pointerup", () => (seeking = false));
  const ICON_PAUSE = '<svg viewBox="0 0 24 24"><path d="M8 5v14M16 5v14"/></svg>', ICON_PLAY = '<svg viewBox="0 0 24 24"><path d="M7 4.5v15l12-7.5z"/></svg>';
  function setPlayIcon() { const p = $("#play"), playing = media && media.kind === "video" && !media.el.paused; p.innerHTML = playing ? ICON_PAUSE : ICON_PLAY; p.setAttribute("aria-label", playing ? "Pausa" : "Reproducir"); }
  $("#play").onclick = async () => { if (!media || media.kind !== "video") return; const v = media.el; if (v.paused) { try { await v.play(); } catch (_) {} } else v.pause(); setPlayIcon(); dirty = true; };

  /* ---------------- guardar / compartir ---------------- */
  function blobToBase64(blob) { return new Promise((ok, bad) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(",")[1]); r.onerror = bad; r.readAsDataURL(blob); }); }
  async function saveBlob(blob, name) {
    const cap = window.Capacitor;
    if (cap && cap.isNativePlatform && cap.isNativePlatform() && cap.Plugins && cap.Plugins.Filesystem && cap.Plugins.Share) {
      const { Filesystem, Share } = cap.Plugins;
      const data = await blobToBase64(blob);
      const res = await Filesystem.writeFile({ path: name, data, directory: "CACHE" });
      await Share.share({ title: "ASVI", text: "Hecho con ASVI", url: res.uri, dialogTitle: "Guardar o compartir" });
      return "compartido";
    }
    const a = el("a", { href: URL.createObjectURL(blob), download: name }); document.body.append(a); a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 4000); return "descargado";
  }
  const baseName = () => (media.name || "asvi").replace(/\.[^.]+$/, "");

  /* ---------------- exportar ---------------- */
  function setBusy(b) { $("#goBtn").disabled = b || !media; $("#cancelBtn").hidden = !(b && media && media.kind === "video"); $("#progBox").hidden = !b; }
  const progress = (p, txt) => { $("#progFill").style.width = Math.round(p * 100) + "%"; $("#progTxt").textContent = txt || Math.round(p * 100) + " %"; };

  async function exportImage() {
    const s = { ...S }, P = A.prepare(s), G = A.geometry(media.w, media.h, s), c = document.createElement("canvas");
    A.render(c, media.el, media.w, media.h, s, P, G, null);
    const blob = await new Promise((ok) => c.toBlob(ok, "image/png"));
    const how = await saveBlob(blob, baseName() + "_ascii.png");
    say(`Imagen lista (${G.width}×${G.height}) y ${how}.`, "ok");
  }

  async function exportVideo() {
    const v = media.el, s = { ...S }, P = A.prepare(s), G = A.geometry(media.w, media.h, s);
    const c = document.createElement("canvas"); c.width = G.width; c.height = G.height;
    const st = A.newState(); exporting = true; cancelFlag = false;
    const stream = c.captureStream(30); let audioNote = "";
    if (document.getElementById("keepAudio").checked) {
      try {
        if (!v._asviAudio) { const ctx = new (window.AudioContext || window.webkitAudioContext)(); v._asviAudio = { ctx, src: ctx.createMediaElementSource(v), dest: ctx.createMediaStreamDestination() }; v._asviAudio.src.connect(v._asviAudio.dest); }
        await v._asviAudio.ctx.resume();
        v._asviAudio.dest.stream.getAudioTracks().forEach((t) => stream.addTrack(t));
        v.muted = false;
      } catch (e) { audioNote = " (sin audio: este dispositivo no lo permitió)"; }
    }
    const mimes = ["video/mp4;codecs=avc1.42E01E,mp4a.40.2", "video/mp4", "video/webm;codecs=vp9,opus", "video/webm;codecs=vp8,opus", "video/webm"];
    const mime = mimes.find((m) => window.MediaRecorder && MediaRecorder.isTypeSupported(m)) || "";
    if (!mime) throw new Error("Este dispositivo no puede grabar video desde el navegador.");
    const rec = new MediaRecorder(stream, { mimeType: mime, videoBitsPerSecond: 8e6 }), chunks = [];
    rec.ondataavailable = (e) => e.data && e.data.size && chunks.push(e.data);
    const done = new Promise((ok) => (rec.onstop = ok));
    v.loop = false; v.pause(); v.currentTime = 0; await new Promise((r) => { v.onseeked = r; setTimeout(r, 500); });
    rec.start(500); const t0 = performance.now(); await v.play();
    let last = -1;
    await new Promise((end) => {
      const step = () => {
        if (cancelFlag || v.ended) return end();
        if (v.currentTime !== last) { last = v.currentTime; A.render(c, v, media.w, media.h, s, P, G, st); }
        const p = v.currentTime / (v.duration || 1); const el_ = (performance.now() - t0) / 1000;
        progress(Math.min(p, 1), `${Math.round(p * 100)} % · ${fmtT(v.currentTime)} / ${fmtT(v.duration)}`);
        requestAnimationFrame(step);
      };
      v.onended = () => end(); step();
    });
    v.pause(); rec.stop(); await done; v.loop = true; v.muted = true; exporting = false; v.currentTime = 0; v.play().catch(() => {}); dirty = true;
    if (cancelFlag) { say("Conversión cancelada."); return; }
    const type = rec.mimeType || mime, ext = type.includes("mp4") ? ".mp4" : ".webm";
    const blob = new Blob(chunks, { type }), how = await saveBlob(blob, baseName() + "_ascii" + ext);
    say(`Video listo (${G.width}×${G.height}, ${ext.slice(1)}) y ${how}.${audioNote}`, "ok");
  }

  $("#goBtn").onclick = async () => {
    if (!media) return; setBusy(true); progress(0, "Preparando…"); say("");
    try { if (media.kind === "image") await exportImage(); else await exportVideo(); }
    catch (e) { exporting = false; say(e.message || String(e), "err"); }
    setBusy(false); setPlayIcon();
  };
  $("#cancelBtn").onclick = () => { cancelFlag = true; say("Cancelando…"); };

  /* ---------------- arranque ---------------- */
  build();
  const cr = $("#credit"); const a = (h, t) => el("a", { href: h, target: "_blank", rel: "noopener noreferrer" }, t);
  cr.append("Desarrollado por ", a(AUTHOR.url, AUTHOR.name), ` (${AUTHOR.gh}) · `, a(AUTHOR.repo, "código en GitHub"), ` · ${AUTHOR.license}: uso no comercial, con crédito y sin obras derivadas · v${AUTHOR.version}`);
  setPlayIcon(); requestAnimationFrame(tick);
  window.__asvi = { get S() { return S; }, set(k, v) { S[k] = v; touch(); }, get media() { return media; } };   // para pruebas
})();
