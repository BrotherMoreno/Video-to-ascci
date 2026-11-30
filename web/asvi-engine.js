/* ASVI - motor ASCII en JavaScript (version Android / navegador).
 * Desarrollado por Brother Pablo Moreno (@BrotherMoreno). CC BY-NC-ND 4.0.
 * Mismo criterio que el motor de escritorio: nivel = max(luma, 0.85*V), curva de tonos,
 * estabilidad de letras, paletas, niveles de color y relleno de celda.
 */
(function (root) {
  "use strict";

  const CHARSETS = {
    Clasico: " .:-=+*#%@",
    Completo: " .'`^\",:;Il!i><~+_-?][}{1)(|\\/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$",
    Detallado: " .:-=+*#%@8WM&B$",
    Letras: " .coxzvunrjftlCLJUYXZOQ0mwqpdbkhaMW",
    Numeros: " 1ilt7vcz2eo3JY5FSL49G6O08B",
    Simbolos: " .,:;!|/+=*?#%&@$",
    Bloques: " ░▒▓█",
    Binario: " 01",
    Minimo: " .oO@",
  };
  const COLOR_MODES = ["Original", "Un color", "Degradado", "Paleta"];
  const PALETTES = {
    Fuego: ["#2b0000", "#c1121f", "#ff7b00", "#ffd60a", "#fffbe6"],
    Oceano: ["#001d3d", "#0077b6", "#00b4d8", "#90e0ef", "#ffffff"],
    Neon: ["#12002b", "#7b2ff7", "#f107a3", "#00f5d4", "#eafffb"],
    Atardecer: ["#240046", "#9d0208", "#f48c06", "#ffd166", "#fff1d0"],
    Hielo: ["#0b132b", "#3a506b", "#5bc0be", "#cdeffd", "#ffffff"],
    Arcoiris: ["#ff0040", "#ff9900", "#ffee00", "#00d26a", "#00a2ff", "#8a2be2"],
    Bosque: ["#0b2e13", "#1b7f3b", "#7bd389", "#e9ffd9"],
    Matrix: ["#001a05", "#00a63a", "#6bff8f", "#eafff0"],
    Sepia: ["#1a0f08", "#6f4e37", "#c9a27e", "#fff3e0"],
    Gris: ["#000000", "#ffffff"],
    Cereza: ["#1a0010", "#8e0b4a", "#ff4d8d", "#ffd1e3"],
    Cobre: ["#1b0f0a", "#7a3e1d", "#d98b4a", "#ffe2b8"],
  };

  const DEFAULTS = {
    cols: 120, out_long: 1280, charset: "Clasico", chars: CHARSETS.Clasico,
    threshold: 0, contrast: 1.3, tone: 0.7, stability: 25, invert: false,
    color_mode: "Original", color1: "#3ddc84", color2: "#ff4fd8", palette: "Fuego",
    color_boost: 1.3, white_lift: 0.5, color_levels: 0, brightness: 1.8,
    fill: 0, bg_color: "#000000", weight: 0.7,
  };

  const FONT_STACK = 'Consolas, "Cascadia Mono", "DejaVu Sans Mono", "Roboto Mono", "Droid Sans Mono", monospace';
  const HEX = Array.from({ length: 256 }, (_, i) => i.toString(16).padStart(2, "0"));
  const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);

  function hexToRgb(h) {
    h = String(h || "#000000").replace("#", "");
    if (h.length === 3) h = h.split("").map((c) => c + c).join("");
    const n = parseInt(h, 16);
    if (!/^[0-9a-fA-F]{6}$/.test(h)) return [0, 0, 0];
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }

  function gradientLut(stops) {
    const rgb = stops.map(hexToRgb), lut = new Uint8Array(256 * 3);
    for (let i = 0; i < 256; i++) {
      const t = (i / 255) * (rgb.length - 1), k = Math.min(rgb.length - 2, Math.floor(t)), f = t - k;
      for (let c = 0; c < 3; c++) lut[i * 3 + c] = Math.round(rgb[k][c] * (1 - f) + rgb[k + 1][c] * f);
    }
    return lut;
  }

  const measureCtx = (() => {
    const c = typeof OffscreenCanvas !== "undefined" ? new OffscreenCanvas(8, 8) : document.createElement("canvas");
    return c.getContext("2d");
  })();

  /** Calcula tamanos (columnas, filas, celda) para una fuente de sw x sh. */
  function geometry(sw, sh, s) {
    let cols = s.cols;
    let outW = s.out_long;
    if (sh > sw) { cols = Math.max(20, Math.round(cols * sw / sh)); outW = Math.round(s.out_long * sw / sh); }
    const bold = s.weight >= 0.5 ? "bold " : "";
    let font = Math.max(5, Math.round(outW / cols / 0.6));
    measureCtx.font = `${bold}${font}px ${FONT_STACK}`;
    let cw = Math.max(2, Math.round(measureCtx.measureText("M").width));
    cols = Math.max(8, Math.round(outW / cw));
    const ch = Math.max(2, Math.round(font * 1.2));
    const rows = Math.max(1, Math.round(sh / sw * cols * cw / ch));
    return { cols, rows, cw, ch, font, bold, width: cols * cw, height: rows * ch };
  }

  /** Tablas que dependen solo de los ajustes. */
  function prepare(s) {
    const chars = Array.from(s.chars && s.chars.length >= 2 ? s.chars : CHARSETS[s.charset] || CHARSETS.Clasico);
    const n = chars.length;
    const bg = hexToRgb(s.bg_color);
    const bgLight = 0.299 * bg[0] + 0.587 * bg[1] + 0.114 * bg[2] > 140;
    const lutGray = new Uint8Array(256), lutIdx = new Uint8Array(256);
    for (let i = 0; i < 256; i++) {
      let g = Math.pow(i / 255, s.tone);
      g = clamp((g - 0.5) * s.contrast + 0.5, 0, 1);
      if (s.invert) g = 1 - g;
      lutGray[i] = Math.round(g * 255);
      const dens = bgLight ? 1 - g : g;
      let k = clamp(Math.round(dens * (n - 1)), 0, n - 1);
      if (s.threshold > 0 && dens < s.threshold / 100) k = 0;
      lutIdx[i] = k;
    }
    let palette = null;
    if (s.color_mode === "Degradado") palette = gradientLut([s.color1, s.color2]);
    else if (s.color_mode === "Paleta") palette = gradientLut(PALETTES[s.palette] || PALETTES.Fuego);
    return { s, chars, n, bg, bgLight, lutGray, lutIdx, palette, solid: hexToRgb(s.color1),
             bgStr: "#" + HEX[bg[0]] + HEX[bg[1]] + HEX[bg[2]], thr: Math.round(s.stability * 0.6) };
  }

  function newState() { return { prevLevel: null, prevIdx: null }; }

  function cellColor(P, r, g, b, lvlFinal, out) {
    const s = P.s;
    if (s.color_mode === "Degradado" || s.color_mode === "Paleta") {
      let l = lvlFinal; if (!P.bgLight) l = Math.round(l * 0.8 + 51);
      out[0] = P.palette[l * 3]; out[1] = P.palette[l * 3 + 1]; out[2] = P.palette[l * 3 + 2];
    } else if (s.color_mode === "Un color") {
      const k = P.bgLight ? 1 : 0.7 + 0.3 * (lvlFinal / 255);
      out[0] = P.solid[0] * k; out[1] = P.solid[1] * k; out[2] = P.solid[2] * k;
    } else {
      if (s.white_lift > 0) {
        const mn = Math.min(r, g, b), mx = Math.max(r, g, b);
        const w = Math.pow(clamp((mn - 128) / 127, 0, 1), 2) * (1 - (mx - mn) / 255) * s.white_lift;
        r += (255 - r) * w; g += (255 - g) * w; b += (255 - b) * w;
      }
      if (s.color_boost !== 1) {                       // saturacion alrededor del gris
        const y = 0.299 * r + 0.587 * g + 0.114 * b;
        r = clamp(y + (r - y) * s.color_boost, 0, 255);
        g = clamp(y + (g - y) * s.color_boost, 0, 255);
        b = clamp(y + (b - y) * s.color_boost, 0, 255);
      }
      const gain = P.bgLight ? 1 : s.brightness;
      r *= gain; g *= gain; b *= gain;
      const peak = Math.max(r, g, b);
      if (peak > 255) { const f = 255 / peak; r *= f; g *= f; b *= f; }
      out[0] = r; out[1] = g; out[2] = b;
    }
    if (s.color_levels >= 2) {
      const q = s.color_levels - 1;
      for (let c = 0; c < 3; c++) out[c] = Math.round(Math.round(out[c] * q / 255) * 255 / q);
    }
    out[0] = clamp(Math.round(out[0]), 0, 255); out[1] = clamp(Math.round(out[1]), 0, 255); out[2] = clamp(Math.round(out[2]), 0, 255);
  }

  const _small = typeof OffscreenCanvas !== "undefined" ? new OffscreenCanvas(2, 2) : document.createElement("canvas");
  const _sctx = _small.getContext("2d", { willReadFrequently: true });

  /** Dibuja `source` (img/video/canvas) como ASCII en `canvas`. `state` guarda la estabilidad. */
  function render(canvas, source, sw, sh, s, P, G, state) {
    if (canvas.width !== G.width || canvas.height !== G.height) { canvas.width = G.width; canvas.height = G.height; }
    const ctx = canvas.getContext("2d", { alpha: false });
    _small.width = G.cols; _small.height = G.rows;
    _sctx.imageSmoothingEnabled = true; _sctx.imageSmoothingQuality = "high";
    _sctx.fillStyle = P.bgStr; _sctx.fillRect(0, 0, G.cols, G.rows);
    _sctx.drawImage(source, 0, 0, sw, sh, 0, 0, G.cols, G.rows);
    const data = _sctx.getImageData(0, 0, G.cols, G.rows).data;
    const n = G.cols * G.rows;

    const level = new Uint8Array(n), idx = new Uint8Array(n);
    for (let i = 0; i < n; i++) {
      const r = data[i * 4], g = data[i * 4 + 1], b = data[i * 4 + 2];
      const luma = (r * 299 + g * 587 + b * 114) / 1000 | 0;
      const v = (Math.max(r, g, b) * 217) >> 8;
      const lv = luma > v ? luma : v;
      level[i] = lv; idx[i] = P.lutIdx[lv];
    }
    if (P.thr > 0 && state) {                          // estabilidad de letras
      if (!state.prevLevel || state.prevLevel.length !== n) { state.prevLevel = level.slice(); state.prevIdx = idx.slice(); }
      else for (let i = 0; i < n; i++) {
        if (Math.abs(level[i] - state.prevLevel[i]) <= P.thr) idx[i] = state.prevIdx[i];
        else { state.prevLevel[i] = level[i]; state.prevIdx[i] = idx[i]; }
      }
    }

    ctx.fillStyle = P.bgStr; ctx.fillRect(0, 0, G.width, G.height);
    ctx.font = `${G.bold}${G.font}px ${FONT_STACK}`;
    ctx.textBaseline = "top";
    const col = [0, 0, 0], fill = s.fill, styleCache = new Map();
    let last = "";
    for (let row = 0; row < G.rows; row++) {
      for (let c = 0; c < G.cols; c++) {
        const i = row * G.cols + c;
        cellColor(P, data[i * 4], data[i * 4 + 1], data[i * 4 + 2], P.lutGray[level[i]], col);
        if (fill > 0.001) {
          const bgc = "#" + HEX[Math.round(col[0] * fill + P.bg[0] * (1 - fill))] + HEX[Math.round(col[1] * fill + P.bg[1] * (1 - fill))] + HEX[Math.round(col[2] * fill + P.bg[2] * (1 - fill))];
          ctx.fillStyle = bgc; ctx.fillRect(c * G.cw, row * G.ch, G.cw, G.ch); last = "";
        }
        const k = idx[i];
        if (k === 0) continue;
        const key = (col[0] << 16) | (col[1] << 8) | col[2];
        let st = styleCache.get(key);
        if (!st) { st = "#" + HEX[col[0]] + HEX[col[1]] + HEX[col[2]]; styleCache.set(key, st); }
        if (st !== last) { ctx.fillStyle = st; last = st; }
        ctx.fillText(P.chars[k], c * G.cw, row * G.ch);
      }
    }
    return state;
  }

  root.ASVI = { CHARSETS, COLOR_MODES, PALETTES, DEFAULTS, FONT_STACK, geometry, prepare, render, newState, hexToRgb };
})(typeof window !== "undefined" ? window : globalThis);
