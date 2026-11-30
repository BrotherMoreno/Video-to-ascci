"""Servidor local (solo 127.0.0.1): sirve la interfaz web y la API del motor."""

import json
import mimetypes
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import cv2

from . import (__author__, __github__, __github_url__, __license_name__, __repo_url__,
               __version__)
from .engine import (CHARSETS, COLOR_MODES, IMAGE_EXT, PALETTES, Cancelled, Settings,
                     available_fonts, convert_image, convert_video, detect_gpu_encoder, is_image,
                     load_image)
from .player import Player

UI_DIR = Path(__file__).parent / "ui"
UPLOAD_DIR = Path(tempfile.gettempdir()) / "ascii-video-studio-uploads"
VIDEO_EXT = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v", ".wmv", ".flv", ".mpg", ".mpeg"} | IMAGE_EXT


def open_path(path):
    """Abre un archivo o carpeta con el programa predeterminado del sistema."""
    try:
        if sys.platform == "win32":
            os.startfile(path)  # noqa: S606
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
        return True
    except Exception:
        return False


class Dialogs:
    """Dialogos de archivo. El lanzador los reemplaza por los nativos de la ventana."""
    native = False

    def open_video(self):
        return None

    def save_video(self, default_name, folder, ext=".mp4"):
        return None


class AppState:
    def __init__(self):
        self.token = secrets.token_urlsafe(16)
        self.port = 0
        self.player = Player()
        self.dialogs = Dialogs()
        self.fonts = available_fonts()
        self.settings_raw = {}
        self.settings = Settings()
        self.video = None            # dict con info del video cargado
        self.video_is_upload = False
        self.last_ping = time.time()
        self.pinged = False
        self.quit_event = threading.Event()
        # conversion
        self.converting = False
        self.progress = 0.0
        self.eta = None
        self.speed = None
        self.message = "Abre un video para empezar."
        self.error = None
        self.out_path = None
        self.encoder = None
        self.cancel_flag = False
        self._was_paused = False
        self._gpu = "?"
        threading.Thread(target=self._probe_gpu, daemon=True).start()

    def _probe_gpu(self):
        try:
            self._gpu = detect_gpu_encoder() or "cpu"
        except Exception:
            self._gpu = "cpu"

    # ---------------------------------------------------------- ajustes
    def apply_settings(self, raw):
        raw = dict(raw)
        font = raw.pop("font", "Automatica")
        raw["font_path"] = self.fonts.get(font, "")
        raw["max_seconds"] = 5.0 if raw.pop("short", False) else 0.0
        self.settings_raw = raw
        self.settings = Settings.from_dict(raw)
        self.player.set_settings(self.settings)

    # ------------------------------------------------------------ video
    def load_video(self, path, is_upload=False):
        """Abre un video o una imagen."""
        path = str(path)
        if not os.path.isfile(path):
            raise ValueError("No se encontro el archivo.")
        name = os.path.basename(path)
        if is_upload:
            name = re.sub(r"^[0-9a-f]{8}_", "", name)      # quita el prefijo interno
        if is_image(path):
            try:
                img = load_image(path, self.settings.bg_color)
            except RuntimeError as e:
                raise ValueError(str(e))
            h, w = img.shape[:2]
            self.video = dict(path=path, name=name, kind="image", fps=0, total=1, w=w, h=h, duration=0)
            self.video_is_upload = is_upload
            self.out_path, self.error = None, None
            self.progress = 0.0
            self.message = "Imagen cargada. Ajusta las opciones viendo el resultado en vivo."
            self.player.set_settings(self.settings)
            self.player.load_image(img)
            return
        cap = cv2.VideoCapture(path)
        if not cap.isOpened():
            raise ValueError("No se pudo abrir ese archivo como video.")
        fps = cap.get(cv2.CAP_PROP_FPS) or 0
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        cap.release()
        self.video = dict(path=path, name=name, kind="video", fps=round(fps, 2),
                          total=total, w=w, h=h,
                          duration=round(total / fps, 1) if fps else 0)
        self.video_is_upload = is_upload
        self.out_path, self.error = None, None
        self.progress = 0.0
        self.message = "Video cargado. Ajusta las opciones viendo el resultado en vivo."
        self.player.set_settings(self.settings)
        self.player.load(path)

    # -------------------------------------------------------- conversion
    def _default_out(self):
        v = self.video
        stem = os.path.splitext(v["name"])[0]
        ext = ".png" if v.get("kind") == "image" else ".mp4"
        if self.video_is_upload:
            folder = Path.home() / "ASVI"
        else:
            folder = Path(v["path"]).parent
        folder.mkdir(parents=True, exist_ok=True)
        cand = folder / f"{stem}_ascii{ext}"
        n = 2
        while cand.exists():
            cand = folder / f"{stem}_ascii_{n}{ext}"
            n += 1
        return str(cand)

    def start_convert(self):
        if self.converting:
            raise ValueError("Ya hay una conversion en curso.")
        if not self.video:
            raise ValueError("Primero abre un video.")
        is_img = self.video.get("kind") == "image"
        ext = ".png" if is_img else ".mp4"
        if self.dialogs.native:
            default = f"{os.path.splitext(self.video['name'])[0]}_ascii{ext}"
            folder = "" if self.video_is_upload else str(Path(self.video["path"]).parent)
            out = self.dialogs.save_video(default, folder, ext)
            if not out:
                return False
        else:
            out = self._default_out()
        if not out.lower().endswith(ext):
            out += ext
        s, src = self.settings, self.video["path"]
        self.out_path, self.error, self.encoder = out, None, None
        self.converting, self.cancel_flag = True, False
        self.progress, self.eta, self.speed = 0.0, None, None
        self.message = "Convirtiendo..."
        self._was_paused = self.player.paused
        self.player.paused = True
        total = self.video["total"] or 0
        convert = convert_image if is_img else convert_video
        t0 = time.time()

        def prog(p):
            self.progress = p
            el = time.time() - t0
            if p > 0.02 and el > 0.5:
                self.eta = el * (1 - p) / p
                if total:
                    self.speed = p * total / el

        def work():
            try:
                _, enc = convert(src, out, s, progress=prog, cancel=lambda: self.cancel_flag)
                self.encoder = enc
                self.progress, self.eta = 1.0, 0
                what = "Imagen lista" if is_img else "Listo"
                self.message = f"{what} en {time.time() - t0:.1f} s" + ("" if is_img else f" ({'GPU: ' + enc if enc != 'libx264' else 'CPU'})") + "."
            except Cancelled:
                self.out_path = None
                self.message = "Conversion cancelada."
            except Exception as e:  # noqa: BLE001
                self.out_path = None
                self.error = str(e)
                self.message = "Error al convertir."
            finally:
                self.converting = False
                self.player.paused = self._was_paused

        threading.Thread(target=work, daemon=True).start()
        return True

    # ------------------------------------------------------------ estado
    def status(self):
        p = self.player
        return dict(
            version=__version__, author=__author__, github=__github__, github_url=__github_url__,
            repo_url=__repo_url__, license=__license_name__,
            native_dialogs=self.dialogs.native, gpu=self._gpu,
            video=self.video, playing=not p.paused, pos=p.pos, total=p.total or (self.video or {}).get("total", 0),
            grid=list(p.grid), res=list(p.res), frame_id=p.frame_id,
            converting=self.converting, progress=round(self.progress, 4), eta=self.eta,
            speed=self.speed, message=self.message, error=self.error or p.error,
            out_path=self.out_path if (not self.converting and self.progress >= 1 and not self.error) else None,
            settings=self.settings_raw,
        )

    def catalogs(self):
        return dict(charsets=CHARSETS, color_modes=COLOR_MODES, palettes=PALETTES,
                    fonts=list(self.fonts))


STATE = AppState()


# ----------------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    server_version = "ASVI"
    protocol_version = "HTTP/1.0"

    def log_message(self, *a):
        pass

    # ---- utilidades ----
    def _host_ok(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def _token_ok(self, query):
        t = self.headers.get("X-Token") or (query.get("t") or [""])[0]
        return secrets.compare_digest(t, STATE.token)

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0:
            return {}
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError:
            return {}

    # ---- GET ----
    def do_GET(self):
        if not self._host_ok():
            return self._json({"error": "host"}, 403)
        u = urlparse(self.path)
        q = parse_qs(u.query)

        if u.path in ("/", "/index.html"):
            html = (UI_DIR / "index.html").read_text(encoding="utf-8").replace("__TOKEN__", STATE.token)
            body = html.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return

        if u.path.startswith("/ui/"):
            f = (UI_DIR / u.path[4:]).resolve()
            if UI_DIR.resolve() in f.parents and f.is_file():
                data = f.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", mimetypes.guess_type(str(f))[0] or "application/octet-stream")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            return self._json({"error": "not found"}, 404)

        if not self._token_ok(q):
            return self._json({"error": "token"}, 403)

        if u.path == "/api/status":
            return self._json(STATE.status())
        if u.path == "/api/catalogs":
            return self._json(STATE.catalogs())
        if u.path == "/api/frame.jpg":
            _, jpg = STATE.player.wait_frame(-1, 0.1)
            if not jpg:
                return self._json({"error": "sin frame"}, 404)
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(jpg)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(jpg)
            return
        if u.path == "/stream":
            return self._stream()
        return self._json({"error": "not found"}, 404)

    def _stream(self):
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        last = -1
        try:
            while not STATE.quit_event.is_set():
                fid, jpg = STATE.player.wait_frame(last, 2.0)
                if jpg is None:
                    continue
                last = fid
                self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                 + str(len(jpg)).encode() + b"\r\n\r\n" + jpg + b"\r\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass

    # ---- POST ----
    def do_POST(self):
        if not self._host_ok():
            return self._json({"error": "host"}, 403)
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if not self._token_ok(q):
            return self._json({"error": "token"}, 403)
        try:
            return self._post(u.path, q)
        except ValueError as e:
            return self._json({"ok": False, "error": str(e)}, 400)
        except Exception as e:  # noqa: BLE001
            return self._json({"ok": False, "error": f"{type(e).__name__}: {e}"}, 500)

    def _post(self, path, q):
        S = STATE
        if path == "/api/upload":
            name = re.sub(r"[^\w.\- ]", "_", (q.get("name") or ["video.mp4"])[0])[:120] or "video.mp4"
            if os.path.splitext(name)[1].lower() not in VIDEO_EXT:
                raise ValueError("Ese tipo de archivo no es un video ni una imagen compatible.")
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0:
                raise ValueError("Archivo vacio.")
            UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
            dest = UPLOAD_DIR / f"{uuid.uuid4().hex[:8]}_{name}"
            left = n
            with open(dest, "wb") as f:
                while left > 0:
                    chunk = self.rfile.read(min(1 << 20, left))
                    if not chunk:
                        break
                    f.write(chunk)
                    left -= len(chunk)
            S.load_video(dest, is_upload=True)
            return self._json({"ok": True})

        data = self._read_json()
        if path == "/api/settings":
            S.apply_settings(data)
            return self._json({"ok": True})
        if path == "/api/open":
            p = str(data.get("path", ""))
            if os.path.splitext(p)[1].lower() not in VIDEO_EXT:
                raise ValueError("Ese tipo de archivo no es un video ni una imagen compatible.")
            S.load_video(p)
            return self._json({"ok": True})
        if path == "/api/dialog/open":
            p = S.dialogs.open_video()
            if p:
                S.load_video(p)
            return self._json({"ok": True, "picked": bool(p)})
        if path == "/api/play":
            S.player.paused = not bool(data.get("playing", True))
            return self._json({"ok": True})
        if path == "/api/seek":
            S.player.seek_req = int(data.get("frame", 0))
            return self._json({"ok": True})
        if path == "/api/convert":
            started = S.start_convert()
            return self._json({"ok": True, "started": bool(started)})
        if path == "/api/cancel":
            S.cancel_flag = True
            S.message = "Cancelando..."
            return self._json({"ok": True})
        if path == "/api/reveal":
            target = S.out_path
            if target and os.path.exists(target):
                what = os.path.dirname(target) if data.get("folder") else target
                return self._json({"ok": open_path(what)})
            return self._json({"ok": False})
        if path == "/api/ping":
            S.last_ping, S.pinged = time.time(), True
            return self._json({"ok": True})
        if path == "/api/quit":
            S.quit_event.set()
            return self._json({"ok": True})
        return self._json({"error": "not found"}, 404)


def start_server():
    """Arranca el servidor en un puerto libre. Devuelve (server, url)."""
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    srv.daemon_threads = True
    STATE.port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{STATE.port}/"


def cleanup():
    STATE.player.stop()
    shutil.rmtree(UPLOAD_DIR, ignore_errors=True)
