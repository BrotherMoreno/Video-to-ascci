"""Motor de conversion: video -> video ASCII (con color, audio y encode rapido).

Optimizaciones principales respecto a la v1:
  * Todo el render de pixeles se hace en uint8 con OpenCV (sin arrays float32 5-D).
  * Frames renderizados en paralelo (hilos) y escritos en orden.
  * Frames identicos consecutivos se reutilizan sin volver a renderizar.
  * Los frames se mandan a ffmpeg ya en YUV420 (la mitad de bytes, sin swscale).
  * Encoder por GPU (NVENC / QuickSync / AMF / VideoToolbox) si esta disponible.
  * Los frames que se descartan por bajar FPS no se decodifican por completo.
"""

import collections
import os
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, fields, replace
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

try:
    import imageio_ffmpeg
    FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG = "ffmpeg"

# --------------------------------------------------------------------------
# Catalogos
# --------------------------------------------------------------------------

# Conjuntos de caracteres ordenados de MAS OSCURO a MAS CLARO
CHARSETS = {
    "Clasico": " .:-=+*#%@",
    "Completo": " .'`^\",:;Il!i><~+_-?][}{1)(|\\/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$",
    "Detallado": " .:-=+*#%@8WM&B$",
    "Letras": " .coxzvunrjftlCLJUYXZOQ0mwqpdbkhaMW",
    "Numeros": " 1ilt7vcz2eo3JY5FSL49G6O08B",
    "Simbolos": " .,:;!|/+=*?#%&@$",
    "Bloques": " ░▒▓█",
    "Binario": " 01",
    "Minimo": " .oO@",
}

COLOR_MODES = ["Original", "Un color", "Degradado", "Paleta"]

# Paletas: lista de colores de oscuro (poco brillo) a claro (mucho brillo)
PALETTES = {
    "Fuego": ["#2b0000", "#c1121f", "#ff7b00", "#ffd60a", "#fffbe6"],
    "Oceano": ["#001d3d", "#0077b6", "#00b4d8", "#90e0ef", "#ffffff"],
    "Neon": ["#12002b", "#7b2ff7", "#f107a3", "#00f5d4", "#eafffb"],
    "Atardecer": ["#240046", "#9d0208", "#f48c06", "#ffd166", "#fff1d0"],
    "Hielo": ["#0b132b", "#3a506b", "#5bc0be", "#cdeffd", "#ffffff"],
    "Arcoiris": ["#ff0040", "#ff9900", "#ffee00", "#00d26a", "#00a2ff", "#8a2be2"],
    "Bosque": ["#0b2e13", "#1b7f3b", "#7bd389", "#e9ffd9"],
    "Matrix": ["#001a05", "#00a63a", "#6bff8f", "#eafff0"],
    "Sepia": ["#1a0f08", "#6f4e37", "#c9a27e", "#fff3e0"],
    "Gris": ["#000000", "#ffffff"],
    "Cereza": ["#1a0010", "#8e0b4a", "#ff4d8d", "#ffd1e3"],
    "Cobre": ["#1b0f0a", "#7a3e1d", "#d98b4a", "#ffe2b8"],
}

FONT_CANDIDATES = [
    "C:/Windows/Fonts/consola.ttf",
    "C:/Windows/Fonts/lucon.ttf",
    "C:/Windows/Fonts/cour.ttf",
    "/System/Library/Fonts/Menlo.ttc",
    "/System/Library/Fonts/Monaco.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
]

QUALITY = {
    # nombre: (preset x264, crf)
    "rapido": ("ultrafast", 26),
    "equilibrado": ("veryfast", 22),
    "calidad": ("medium", 18),
}


class Cancelled(Exception):
    """El usuario cancelo la conversion."""


# --------------------------------------------------------------------------
# Ajustes
# --------------------------------------------------------------------------

def hex_to_rgb(h, default=(0, 0, 0)):
    try:
        h = str(h).strip().lstrip("#")
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except Exception:
        return default


@dataclass(frozen=True)
class Settings:
    # --- conversion ---
    cols: int = 200
    charset: str = "Clasico"
    chars: str = ""            # si tiene 2+ caracteres, reemplaza al conjunto elegido
    threshold: int = 0         # 0-100: por debajo de este brillo se deja vacio
    contrast: float = 1.3
    tone: float = 0.7              # curva de tonos: <1 aclara los tonos medios (mas letras densas)
    stability: int = 25            # 0-100: cuanto "se quedan quietas" las letras entre cuadros
    invert: bool = False
    # --- color ---
    color_mode: str = "Original"   # Original | Un color | Degradado | Paleta
    color1: str = "#3ddc84"
    color2: str = "#ff4fd8"
    palette: str = "Fuego"
    color_boost: float = 1.3       # intensidad del color (solo modo Original)
    white_lift: float = 0.5        # los blancos y grises claros se acercan al blanco puro
    color_levels: int = 0          # 0 = todos los colores; 2-64 = reduce los colores (menos parpadeo)
    brightness: float = 1.8        # brillo del texto (compensa que las letras no rellenan la celda)
    smooth_color: bool = True      # suaviza el color entre celdas (menos "pixelado")
    fill: float = 0.0              # color de fondo de cada celda, plano y nitido (0 = solo letras)
    bg_color: str = "#000000"
    # --- apariencia ---
    font_size: int = 12
    font_path: str = ""
    weight: float = 0.7        # 0 = letras finas, 1 = letras gruesas
    out_width: int = 1920      # lado largo del video en px (0 = segun tamano de letra)
    gap_h: int = 0
    gap_v: int = 0
    # --- salida ---
    max_seconds: float = 0.0   # 0 = video completo
    fps: float = 0.0           # 0 = igual al original
    keep_audio: bool = True
    quality: str = "equilibrado"
    use_gpu: bool = True
    workers: int = 0           # 0 = automatico

    @staticmethod
    def from_dict(d):
        """Crea Settings desde un dict (p. ej. JSON de la interfaz), validando."""
        base = Settings()
        out = {}
        for f in fields(Settings):
            if f.name not in d:
                continue
            v, default = d[f.name], getattr(base, f.name)
            try:
                if isinstance(default, bool):
                    v = bool(v)
                elif isinstance(default, int):
                    v = int(round(float(v)))
                elif isinstance(default, float):
                    v = float(v)
                else:
                    v = str(v)
            except (TypeError, ValueError):
                continue
            out[f.name] = v
        s = replace(base, **out)
        return replace(
            s,
            cols=min(max(s.cols, 20), 600),
            threshold=min(max(s.threshold, 0), 100),
            contrast=min(max(s.contrast, 0.3), 3.0),
            color_boost=min(max(s.color_boost, 0.3), 3.0),
            brightness=min(max(s.brightness, 0.5), 4.0),
            tone=min(max(s.tone, 0.3), 2.0),
            stability=min(max(s.stability, 0), 100),
            white_lift=min(max(s.white_lift, 0.0), 1.0),
            color_levels=0 if s.color_levels < 2 else min(s.color_levels, 64),
            weight=min(max(s.weight, 0.0), 1.0),
            fill=min(max(s.fill, 0.0), 1.0),
            out_width=0 if s.out_width <= 0 else min(max(s.out_width, 480), 3840),
            font_size=min(max(s.font_size, 5), 40),
            gap_h=min(max(s.gap_h, 0), 16),
            gap_v=min(max(s.gap_v, 0), 16),
            fps=min(max(s.fps, 0.0), 120.0),
            max_seconds=max(s.max_seconds, 0.0),
            charset=s.charset if s.charset in CHARSETS else "Clasico",
            color_mode=s.color_mode if s.color_mode in COLOR_MODES else "Original",
            palette=s.palette if s.palette in PALETTES else "Fuego",
            quality=s.quality if s.quality in QUALITY else "equilibrado",
        )


def fit_settings(s, w, h):
    """En videos verticales, `cols` y `out_width` se refieren al lado largo (alto)."""
    if h > w and w > 0:
        r = w / h
        return replace(s, cols=max(20, int(round(s.cols * r))),
                       out_width=int(round(s.out_width * r)) if s.out_width > 0 else 0)
    return s


def chars_of(s):
    """Conjunto de caracteres efectivo (personalizado o el elegido)."""
    return s.chars if len(s.chars) >= 2 else CHARSETS[s.charset]


# --------------------------------------------------------------------------
# Fuentes y atlas de glifos
# --------------------------------------------------------------------------

def available_fonts():
    """Fuentes monoespaciadas encontradas en el sistema: {nombre: ruta}."""
    fonts = {"Automatica": ""}
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            name = os.path.splitext(os.path.basename(path))[0]
            fonts.setdefault(name, path)
    return fonts


def load_font(size, font_path=""):
    candidates = ([font_path] if font_path else []) + FONT_CANDIDATES
    for path in candidates:
        if path and os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def font_size_for_width(cols, out_width, font_path="", gap_h=0):
    """Tamano de letra para que cols columnas ocupen ~out_width pixeles."""
    best, best_err = 12, 1e9
    for fs in range(5, 61):
        gw = int(round(load_font(fs, font_path).getlength("M"))) + int(gap_h)
        gw += gw % 2
        err = abs(gw * cols - out_width)
        if err < best_err:
            best, best_err = fs, err
    return best


def effective_font_size(s):
    if s.out_width > 0:
        return font_size_for_width(s.cols, s.out_width, s.font_path, s.gap_h)
    return s.font_size


@lru_cache(maxsize=8)
def build_atlas(chars, font_size, font_path="", gap_h=0, gap_v=0, weight=0.5):
    """Dibuja cada caracter una sola vez. Devuelve (mascaras uint8, ancho, alto)."""
    font = load_font(font_size, font_path)
    ascent, descent = font.getmetrics()
    gw = max(2, int(round(font.getlength("M"))))
    gh = max(2, ascent + descent)
    gap_h, gap_v = max(0, int(gap_h)), max(0, int(gap_v))
    cw = gw + gap_h
    ch = gh + gap_v
    cw += cw % 2          # celdas pares: lo exige yuv420p
    ch += ch % 2
    masks = np.zeros((len(chars), ch, cw), dtype=np.uint8)
    for i, c in enumerate(chars):
        img = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(img).text((gap_h // 2, gap_v // 2), c, fill=255, font=font)
        masks[i] = np.asarray(img, dtype=np.uint8)
    gamma = 1.0 - 0.6 * float(weight)          # <1 engrosa los bordes suavizados
    if abs(gamma - 1.0) > 1e-3:
        lut = (255.0 * (np.arange(256) / 255.0) ** gamma).round().astype(np.uint8)
        masks = lut[masks]
    return masks, cw, ch


def grid_size(w, h, cols, cw, ch):
    cols = int(cols)
    rows = max(1, int(round(h / w * cols * cw / ch)))
    return cols, rows


# --------------------------------------------------------------------------
# Preparacion (tablas precalculadas segun los ajustes)
# --------------------------------------------------------------------------

def _gradient_lut(stops_hex):
    """Tabla 256x3 (BGR, uint8) interpolando los colores de la lista."""
    rgb = np.array([hex_to_rgb(h) for h in stops_hex], dtype=np.float32)
    xs = np.linspace(0, 255, len(rgb))
    grid = np.arange(256, dtype=np.float32)
    lut = np.stack([np.interp(grid, xs, rgb[:, c]) for c in range(3)], axis=1)
    return lut[:, ::-1].round().clip(0, 255).astype(np.uint8)   # RGB -> BGR


class Prepared:
    """Todo lo que depende solo de los ajustes (se calcula una vez)."""

    def __init__(self, s: Settings):
        self.s = s
        self.chars = chars_of(s)
        self.font_size = effective_font_size(s)
        self.atlas = build_atlas(self.chars, self.font_size, s.font_path, s.gap_h, s.gap_v, s.weight)
        self.masks, self.cw, self.ch = self.atlas
        self.cols = max(8, int(round(s.out_width / self.cw))) if s.out_width > 0 else s.cols
        n = len(self.chars)

        bg = hex_to_rgb(s.bg_color)
        self.bg_bgr = (bg[2], bg[1], bg[0])
        self.bg_light = (0.299 * bg[0] + 0.587 * bg[1] + 0.114 * bg[2]) > 140
        self.bg_black = (sum(bg) == 0)
        k = 1.0 - s.fill
        self.bgmix = (round(self.bg_bgr[0] * k), round(self.bg_bgr[1] * k), round(self.bg_bgr[2] * k), 0)

        x = (np.arange(256, dtype=np.float32) / 255.0) ** s.tone     # curva de tonos
        g = np.clip((x - 0.5) * s.contrast + 0.5, 0.0, 1.0)
        if s.invert:
            g = 1.0 - g
        self.lut_gray = (g * 255).round().astype(np.uint8)            # brillo final 0..255

        dens = (1.0 - g) if self.bg_light else g                       # "tinta" 0..1
        idx = np.clip((dens * (n - 1)).round(), 0, n - 1)
        if s.threshold > 0:
            idx = np.where(dens < s.threshold / 100.0, 0, idx)
        self.lut_idx = idx.astype(np.uint8)       # indexado por el brillo ORIGINAL 0..255

        self.palette_lut = None
        if s.color_mode == "Degradado":
            self.palette_lut = _gradient_lut([s.color1, s.color2])
        elif s.color_mode == "Paleta":
            self.palette_lut = _gradient_lut(PALETTES[s.palette])
        self.solid_bgr = np.array(hex_to_rgb(s.color1)[::-1], dtype=np.float32)


@lru_cache(maxsize=4)
def prepare(s: Settings) -> Prepared:
    return Prepared(s)


# --------------------------------------------------------------------------
# Render de un frame
# --------------------------------------------------------------------------

def make_small(frame_bgr, cols, rows):
    return cv2.resize(frame_bgr, (cols, rows), interpolation=cv2.INTER_AREA)


def _scale_keep_hue(f, gain):
    """Multiplica por `gain` y, si algun canal pasa de 255, reduce todo junto (conserva el tono)."""
    f = f * gain
    peak = f.max(axis=2, keepdims=True)
    return f * np.minimum(1.0, 255.0 / np.maximum(peak, 1.0))


def _posterize(fg, levels):
    q = levels - 1
    return (((fg.astype(np.uint16) * q + 127) // 255 * 255 + q // 2) // q).clip(0, 255).astype(np.uint8)


def _cell_colors(small, level, p: Prepared):
    """Color de cada celda (con reduccion de niveles opcional)."""
    fg = _cell_colors_raw(small, level, p)
    return _posterize(fg, p.s.color_levels) if p.s.color_levels >= 2 else fg


def _cell_colors_raw(small, level, p: Prepared):
    """Color BGR (uint8) de cada celda, segun el modo de color. `level` = brillo 0..255."""
    s = p.s
    g01 = level.astype(np.float32) / 255.0
    if s.color_mode in ("Degradado", "Paleta"):
        if not p.bg_light:                       # evita que las zonas oscuras queden invisibles
            level = (level.astype(np.float32) * 0.8 + 51).astype(np.uint8)
        return p.palette_lut[level]
    if s.color_mode == "Un color":
        base = p.solid_bgr
        if p.bg_light:
            fg = np.broadcast_to(base, small.shape).copy()
        else:
            fg = base[None, None, :] * (0.7 + 0.3 * g01[..., None])
        return fg.clip(0, 255).astype(np.uint8)
    # Original: colores reales, mas saturados y con brillo compensado
    fg = small
    if s.white_lift > 0:
        f = fg.astype(np.float32)
        spread = f.max(axis=2) - f.min(axis=2)
        white = np.clip((f.min(axis=2) - 128.0) / 127.0, 0.0, 1.0) ** 2 * (1.0 - spread / 255.0)
        fg = (f + (255.0 - f) * white[..., None] * s.white_lift).clip(0, 255).astype(np.uint8)
    if s.color_boost != 1.0:
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[..., 1] = np.clip(hsv[..., 1] * s.color_boost, 0, 255)
        fg = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)
    f = _scale_keep_hue(fg.astype(np.float32), s.brightness if not p.bg_light else 1.0)
    return f.clip(0, 255).astype(np.uint8)


def analyze(small, p: Prepared):
    """(brillo por celda, indice de letra por celda)."""
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    vmax = np.max(small, axis=2)                            # un rojo puro no debe verse "oscuro"
    gray = cv2.max(gray, (vmax.astype(np.uint16) * 217 >> 8).astype(np.uint8))
    return gray, p.lut_idx[gray]


class Stabilizer:
    """Evita que las letras parpadeen: una celda solo cambia de letra si su brillo cambio de verdad."""

    def __init__(self, strength):
        self.thr = int(round(strength * 0.6))        # 0-100 -> 0-60 niveles de brillo
        self.prev_level = None
        self.prev_idx = None

    def reset(self):
        self.prev_level = self.prev_idx = None

    def apply(self, level, idx):
        if self.thr <= 0:
            return idx
        if self.prev_level is None or self.prev_level.shape != level.shape:
            self.prev_level, self.prev_idx = level.copy(), idx.copy()
            return idx
        moved = cv2.absdiff(level, self.prev_level) > self.thr
        self.prev_idx = np.where(moved, idx, self.prev_idx)
        self.prev_level = np.where(moved, level, self.prev_level)
        return self.prev_idx


def render_small(small, p: Prepared, analysis=None):
    """Imagen BGR final a partir del frame ya reducido a cols x rows."""
    rows, cols = small.shape[:2]
    cw, ch = p.cw, p.ch

    gray, idx = analysis if analysis is not None else analyze(small, p)
    glyph = np.take(p.masks, idx, axis=0)                   # (R, C, ch, cw) uint8
    alpha = np.ascontiguousarray(glyph.transpose(0, 2, 1, 3)).reshape(rows * ch, cols * cw)

    fg = _cell_colors(small, p.lut_gray[gray], p)
    interp = cv2.INTER_LINEAR if p.s.smooth_color else cv2.INTER_NEAREST
    fg_up = cv2.resize(fg, (cols * cw, rows * ch), interpolation=interp)

    a3 = cv2.merge((alpha, alpha, alpha))
    out = cv2.multiply(fg_up, a3, scale=1.0 / 255.0)
    inv3 = cv2.bitwise_not(a3)
    fill = p.s.fill
    if fill > 0.001:
        # fondo de cada celda: color plano (sin interpolar), mezclado con el color de fondo
        base = cv2.resize(fg, (cols * cw, rows * ch), interpolation=cv2.INTER_NEAREST)
        cellbg = cv2.convertScaleAbs(base, alpha=fill)
        if not p.bg_black:
            cellbg = cv2.add(cellbg, p.bgmix)
        out = cv2.add(out, cv2.multiply(cellbg, inv3, scale=1.0 / 255.0))
    elif not p.bg_black:
        out = cv2.add(out, cv2.multiply(inv3, p.bg_bgr + (0,), scale=1.0 / 255.0))
    return out


def render_frame(frame_bgr, cols, rows, atlas, s: Settings):
    """Convierte un frame BGR completo (usa la preparacion cacheada)."""
    p = prepare(s)
    return render_small(make_small(frame_bgr, cols, rows), p)


def to_i420(bgr):
    """BGR -> YUV420 planar para mandar directo a ffmpeg."""
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2YUV_I420)


# --------------------------------------------------------------------------
# Video: lectura rapida de un frame (vista previa)
# --------------------------------------------------------------------------

def preview_frame(video_path, s: Settings, at_fraction=0.3):
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError("No se pudo abrir el video.")
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    if total > 1:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(total * at_fraction))
    ok, frame = cap.read()
    cap.release()
    if not ok:
        raise RuntimeError("No se pudo leer un frame del video.")
    h, w = frame.shape[:2]
    s = fit_settings(s, w, h)
    p = prepare(s)
    cols, rows = grid_size(w, h, p.cols, p.cw, p.ch)
    return render_small(make_small(frame, cols, rows), p)


# --------------------------------------------------------------------------
# Encoders (CPU y GPU)
# --------------------------------------------------------------------------

_HW_CANDIDATES = ["h264_nvenc", "h264_qsv", "h264_amf", "h264_videotoolbox"]
_hw_cache = {"done": False, "found": None}
_hw_lock = threading.Lock()


def _no_window():
    return subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


def _hw_args(name, quality):
    q = {"rapido": 30, "equilibrado": 24, "calidad": 19}[quality]
    if name == "h264_nvenc":
        return ["-c:v", name, "-preset", "p3" if quality == "rapido" else "p5",
                "-rc", "vbr", "-cq", str(q), "-b:v", "0"]
    if name == "h264_qsv":
        return ["-c:v", name, "-preset", "veryfast", "-global_quality", str(q)]
    if name == "h264_amf":
        return ["-c:v", name, "-quality", "speed" if quality == "rapido" else "balanced",
                "-rc", "cqp", "-qp_i", str(q), "-qp_p", str(q + 2)]
    if name == "h264_videotoolbox":
        return ["-c:v", name, "-b:v", {"rapido": "6M", "equilibrado": "10M", "calidad": "16M"}[quality]]
    raise ValueError(name)


def detect_gpu_encoder():
    """Devuelve el nombre del primer encoder de GPU que REALMENTE funcione, o None."""
    with _hw_lock:
        if _hw_cache["done"]:
            return _hw_cache["found"]
        found = None
        try:
            listing = subprocess.run([FFMPEG, "-hide_banner", "-encoders"], capture_output=True,
                                     text=True, timeout=20, creationflags=_no_window()).stdout
        except Exception:
            listing = ""
        for name in _HW_CANDIDATES:
            if name not in listing:
                continue
            try:
                r = subprocess.run(
                    [FFMPEG, "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=320x240:d=0.3",
                     *_hw_args(name, "rapido"), "-pix_fmt", "yuv420p", "-f", "null", "-"],
                    capture_output=True, timeout=25, creationflags=_no_window())
                if r.returncode == 0:
                    found = name
                    break
            except Exception:
                continue
        _hw_cache.update(done=True, found=found)
        return found


def _encoder_args(s: Settings, use_hw):
    if use_hw:
        return _hw_args(use_hw, s.quality) + ["-pix_fmt", "yuv420p"]
    preset, crf = QUALITY[s.quality]
    return ["-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p"]


# --------------------------------------------------------------------------
# Conversion completa
# --------------------------------------------------------------------------

def _run_conversion(input_path, output_path, s, hw, progress, cancel):
    cap = cv2.VideoCapture(input_path)
    if not cap.isOpened():
        raise RuntimeError("No se pudo abrir el video. Prueba con mp4, mov, avi o mkv.")

    src_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if w <= 0 or h <= 0:
        raise RuntimeError("El video no tiene dimensiones validas.")

    out_fps = float(s.fps) if s.fps and s.fps > 0 else src_fps
    step = max(1.0, src_fps / out_fps) if out_fps < src_fps else 1.0
    out_fps = src_fps / step

    s = fit_settings(s, w, h)
    p = prepare(s)
    cols, rows = grid_size(w, h, p.cols, p.cw, p.ch)
    out_w, out_h = cols * p.cw, rows * p.ch

    max_frames = int(s.max_seconds * src_fps) if s.max_seconds and s.max_seconds > 0 else 0
    if max_frames and total:
        total = min(total, max_frames)

    cmd = [FFMPEG, "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "yuv420p", "-color_range", "tv",
           "-s", f"{out_w}x{out_h}", "-r", f"{out_fps:.4f}", "-i", "-"]
    if s.keep_audio:
        cmd += ["-i", input_path]
        if s.max_seconds and s.max_seconds > 0:
            cmd += ["-t", f"{s.max_seconds}"]
        cmd += ["-map", "0:v:0", "-map", "1:a:0?", "-c:a", "aac", "-b:a", "160k"]
    cmd += _encoder_args(s, hw)
    cmd += ["-colorspace", "smpte170m", "-color_primaries", "smpte170m",
            "-color_trc", "smpte170m", "-color_range", "tv",
            "-movflags", "+faststart", "-shortest", output_path]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE,
                            creationflags=_no_window())

    workers = s.workers if s.workers > 0 else max(1, min(8, (os.cpu_count() or 2)))
    pool = ThreadPoolExecutor(max_workers=workers)
    pending = collections.deque()
    window = workers * 2 + 2

    def render_job(inputs):
        small, analysis = inputs
        return to_i420(render_small(small, p, analysis)).tobytes()

    def write_one():
        data = pending.popleft().result()
        proc.stdin.write(data)

    read_i, written, next_take = 0, 0, 0.0
    prev_small, prev_future = None, None
    stab = Stabilizer(s.stability)
    cancelled = False
    try:
        while True:
            if cancel and cancel():
                cancelled = True
                break
            if max_frames and read_i >= max_frames:
                break
            if read_i >= next_take:
                ok, frame = cap.read()
                if not ok:
                    break
                small = make_small(frame, cols, rows)
                if prev_small is not None and np.array_equal(small, prev_small):
                    fut = prev_future                      # frame identico: reutiliza
                else:
                    gray, idx = analyze(small, p)
                    fut = pool.submit(render_job, (small, (gray, stab.apply(gray, idx))))
                    prev_small, prev_future = small, fut
                pending.append(fut)
                written += 1
                next_take += step
                while len(pending) >= window:
                    write_one()
                if progress and total:
                    progress(min(read_i / total, 0.99))
            else:
                if not cap.grab():                         # frame descartado: no se decodifica
                    break
            read_i += 1
        if not cancelled:
            while pending:
                write_one()
    except BrokenPipeError:
        pass
    finally:
        cap.release()
        pool.shutdown(wait=False, cancel_futures=True)
        try:
            proc.stdin.close()
        except Exception:
            pass
        err = proc.stderr.read().decode(errors="ignore")
        proc.wait()

    if cancelled:
        try:
            os.remove(output_path)
        except OSError:
            pass
        raise Cancelled()
    if proc.returncode != 0 or not os.path.exists(output_path):
        raise RuntimeError(f"ffmpeg fallo: {err[-500:]}")
    if written == 0:
        raise RuntimeError("No se pudo leer ningun frame del video.")
    if progress:
        progress(1.0)
    return output_path


def convert_video(input_path, output_path, s: Settings, progress=None, cancel=None):
    """Convierte el video completo. `progress(p)` recibe 0..1; `cancel()` -> bool.

    Devuelve (ruta, encoder_usado). Si el encoder por GPU falla, reintenta con CPU.
    """
    hw = detect_gpu_encoder() if s.use_gpu else None
    if hw:
        try:
            _run_conversion(input_path, output_path, s, hw, progress, cancel)
            return output_path, hw
        except Cancelled:
            raise
        except Exception:
            try:
                os.remove(output_path)
            except OSError:
                pass
    _run_conversion(input_path, output_path, s, None, progress, cancel)
    return output_path, "libx264"


IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".gif"}


def is_image(path):
    return os.path.splitext(str(path))[1].lower() in IMAGE_EXT


def load_image(path, bg_color="#000000"):
    """Lee una imagen (acepta rutas con tildes) y la devuelve como BGR uint8."""
    img = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_UNCHANGED)
    if img is None:                                   # formatos que OpenCV no abre (gif, webp raros)
        try:
            pil = Image.open(str(path)).convert("RGBA")
            img = cv2.cvtColor(np.asarray(pil), cv2.COLOR_RGBA2BGRA)
        except Exception as e:  # noqa: BLE001
            raise RuntimeError("No se pudo abrir la imagen.") from e
    if img.dtype != np.uint8:
        img = (img.astype(np.float32) * (255.0 / (65535.0 if img.dtype == np.uint16 else 1.0))).clip(0, 255).astype(np.uint8)
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    elif img.shape[2] == 4:                           # transparencia: se funde con el color de fondo
        rgb = hex_to_rgb(bg_color)
        bg = np.array(rgb[::-1], dtype=np.float32)
        a = img[..., 3:4].astype(np.float32) / 255.0
        img = (img[..., :3].astype(np.float32) * a + bg * (1.0 - a)).clip(0, 255).astype(np.uint8)
    return img


def convert_image(input_path, output_path, s: Settings, progress=None, cancel=None):
    """Convierte una imagen a una imagen ASCII (PNG). Devuelve (ruta, 'imagen')."""
    img = load_image(input_path, s.bg_color)
    h, w = img.shape[:2]
    s = fit_settings(s, w, h)
    p = prepare(s)
    cols, rows = grid_size(w, h, p.cols, p.cw, p.ch)
    if progress:
        progress(0.3)
    out = render_small(make_small(img, cols, rows), p)
    ok, buf = cv2.imencode(".png", out)
    if not ok:
        raise RuntimeError("No se pudo guardar la imagen.")
    buf.tofile(str(output_path))
    if progress:
        progress(1.0)
    return output_path, "imagen"


def default_output_path(input_path):
    base = os.path.splitext(os.path.basename(input_path))[0]
    folder = os.path.dirname(input_path) or tempfile.gettempdir()
    ext = ".png" if is_image(input_path) else ".mp4"
    return os.path.join(folder, f"{base}_ascii{ext}")
