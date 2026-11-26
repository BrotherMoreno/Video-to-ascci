"""Motor de conversion: video -> video ASCII (con color y audio)."""

import os
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

try:
    import imageio_ffmpeg
    FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG = "ffmpeg"

# Conjuntos de caracteres ordenados de MAS OSCURO a MAS CLARO
CHARSETS = {
    "Clasico": " .:-=+*#%@",
    "Detallado": " .'`^\",:;Il!i><~+_-?][}{1)(|/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$",
    "Bloques": " ░▒▓█",
    "Binario": " 01",
    "Minimo": " .oO@",
}

# Modo de color -> color fijo (None = usa el color real del video)
MODES = {
    "Color": None,
    "Escala de grises": (255, 255, 255),
    "Verde Matrix": (60, 255, 90),
    "Ambar retro": (255, 176, 0),
    "Cian neon": (0, 240, 255),
    "Azul suave": (96, 150, 255),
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


class Cancelled(Exception):
    """El usuario cancelo la conversion."""


@dataclass
class Settings:
    cols: int = 140
    charset: str = "Clasico"
    chars: str = ""            # si tiene 2+ caracteres, reemplaza al conjunto elegido
    threshold: int = 0         # 0-100: por debajo de este brillo se deja vacio
    font_path: str = ""        # "" = fuente automatica
    gap_h: int = 0             # espacio extra horizontal por celda (px)
    gap_v: int = 0             # espacio extra vertical por celda (px)
    mode: str = "Color"
    bg_white: bool = False
    font_size: int = 12
    contrast: float = 1.3
    color_boost: float = 1.3
    invert: bool = False
    max_seconds: float = 0.0   # 0 = video completo
    fps: float = 0.0           # 0 = igual al original
    keep_audio: bool = True


def available_fonts():
    """Fuentes monoespaciadas encontradas en el sistema: {nombre: ruta}."""
    fonts = {"Automatica": ""}
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            name = os.path.splitext(os.path.basename(path))[0]
            fonts.setdefault(name, path)
    return fonts


def chars_of(s):
    """Conjunto de caracteres efectivo (personalizado o el elegido)."""
    return s.chars if len(s.chars) >= 2 else CHARSETS[s.charset]


def load_font(size, font_path=""):
    candidates = ([font_path] if font_path else []) + FONT_CANDIDATES
    for path in candidates:
        if path and os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


@lru_cache(maxsize=8)
def build_atlas(chars, font_size, font_path="", gap_h=0, gap_v=0):
    """Dibuja cada caracter una sola vez. Devuelve (mascaras, ancho, alto)."""
    font = load_font(font_size, font_path)
    ascent, descent = font.getmetrics()
    gw = max(2, int(round(font.getlength("M"))))
    gh = max(2, ascent + descent)
    gap_h, gap_v = max(0, int(gap_h)), max(0, int(gap_v))
    cw = gw + gap_h
    ch = gh + gap_v
    cw += cw % 2          # celdas pares: lo exige yuv420p
    ch += ch % 2
    masks = np.zeros((len(chars), ch, cw), dtype=np.float32)
    for i, c in enumerate(chars):
        img = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(img).text((gap_h // 2, gap_v // 2), c, fill=255, font=font)
        masks[i] = np.asarray(img, dtype=np.float32) / 255.0
    return masks, cw, ch


def grid_size(w, h, cols, cw, ch):
    cols = int(cols)
    rows = max(1, int(round(h / w * cols * cw / ch)))
    return cols, rows


def render_frame(frame_bgr, cols, rows, atlas, s: Settings):
    """Convierte un frame BGR a una imagen BGR hecha de caracteres."""
    masks, cw, ch = atlas
    n = masks.shape[0]
    mode_color = MODES[s.mode]

    small = cv2.resize(frame_bgr, (cols, rows), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    gray = np.clip((gray - 0.5) * s.contrast + 0.5, 0.0, 1.0)
    if s.invert:
        gray = 1.0 - gray

    density = (1.0 - gray) if s.bg_white else gray
    idx = np.clip((density * (n - 1)).round().astype(np.int32), 0, n - 1)
    if s.threshold > 0:
        idx = np.where(density < s.threshold / 100.0, 0, idx)

    if mode_color is None:
        fg = small.astype(np.float32)[:, :, ::-1]
        if s.color_boost != 1.0:
            hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV).astype(np.float32)
            hsv[..., 1] = np.clip(hsv[..., 1] * s.color_boost, 0, 255)
            hsv[..., 2] = np.clip(hsv[..., 2] * (1.0 + (s.color_boost - 1.0) * 0.4), 0, 255)
            fg = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB).astype(np.float32)
        if not s.bg_white:
            peak = fg.max(axis=2, keepdims=True)
            fg = np.where(peak > 1, fg * (255.0 / np.maximum(peak, 1)), fg)
            fg = fg * (0.35 + 0.65 * gray[..., None])
    else:
        base = np.array(mode_color, dtype=np.float32)
        if s.bg_white:
            base = base * 0.55
        fg = np.broadcast_to(base, (rows, cols, 3)).copy()
        if not s.bg_white:
            fg = fg * (0.30 + 0.70 * gray[..., None])

    bg = np.full(3, 255.0 if s.bg_white else 0.0, dtype=np.float32)
    glyph = masks[idx][..., None]
    cell = bg + (fg[:, :, None, None, :] - bg) * glyph
    out = cell.transpose(0, 2, 1, 3, 4).reshape(rows * ch, cols * cw, 3)
    return out.clip(0, 255).astype(np.uint8)[:, :, ::-1]


def preview_frame(video_path, s: Settings, at_fraction=0.3):
    """Renderiza UN frame del video (para la vista previa). Devuelve BGR."""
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
    atlas = build_atlas(chars_of(s), s.font_size, s.font_path, s.gap_h, s.gap_v)
    cols, rows = grid_size(w, h, s.cols, atlas[1], atlas[2])
    return render_frame(frame, cols, rows, atlas, s)


def convert_video(input_path, output_path, s: Settings, progress=None, cancel=None):
    """Convierte el video completo. `progress(p)` recibe 0..1; `cancel()` -> bool."""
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

    atlas = build_atlas(chars_of(s), s.font_size, s.font_path, s.gap_h, s.gap_v)
    _, cw, ch = atlas
    cols, rows = grid_size(w, h, s.cols, cw, ch)
    out_w, out_h = cols * cw, rows * ch

    max_frames = int(s.max_seconds * src_fps) if s.max_seconds and s.max_seconds > 0 else 0
    if max_frames and total:
        total = min(total, max_frames)

    cmd = [
        FFMPEG, "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{out_w}x{out_h}", "-r", f"{out_fps:.4f}", "-i", "-",
    ]
    if s.keep_audio:
        cmd += ["-i", input_path]
        if s.max_seconds and s.max_seconds > 0:
            cmd += ["-t", f"{s.max_seconds}"]
        cmd += ["-map", "0:v:0", "-map", "1:a:0?", "-c:a", "aac", "-b:a", "160k"]
    cmd += [
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-shortest", output_path,
    ]

    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE,
                            creationflags=flags)

    read_i, written, next_take = 0, 0, 0.0
    cancelled = False
    try:
        while True:
            if cancel and cancel():
                cancelled = True
                break
            ok, frame = cap.read()
            if not ok or (max_frames and read_i >= max_frames):
                break
            if read_i >= next_take:
                img = render_frame(frame, cols, rows, atlas, s)
                proc.stdin.write(img.tobytes())
                written += 1
                next_take += step
                if progress and total:
                    progress(min(read_i / total, 0.99))
            read_i += 1
    except BrokenPipeError:
        pass
    finally:
        cap.release()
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


def default_output_path(input_path):
    base = os.path.splitext(os.path.basename(input_path))[0]
    folder = os.path.dirname(input_path) or tempfile.gettempdir()
    return os.path.join(folder, f"{base}_ascii.mp4")
