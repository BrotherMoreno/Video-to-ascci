"""Lanzador: abre la interfaz web en una ventana nativa ligera (pywebview).

Si pywebview o WebView2 no estan disponibles, abre el navegador predeterminado.
"""

import json
import sys
import threading
import time
import urllib.request
import webbrowser

from . import __version__
from .server import STATE, Dialogs, cleanup, start_server

VIDEO_TYPES = ("Videos e imagenes (*.mp4;*.mov;*.avi;*.mkv;*.webm;*.m4v;*.wmv;*.flv;*.png;*.jpg;*.jpeg;*.webp;*.bmp;*.gif)",
               "Todos los archivos (*.*)")


def _first(res):
    if not res:
        return None
    if isinstance(res, (list, tuple)):
        return str(res[0]) if res else None
    return str(res)


def _make_dialogs(webview, window):
    FD = getattr(webview, "FileDialog", None)
    OPEN = FD.OPEN if FD else webview.OPEN_DIALOG
    SAVE = FD.SAVE if FD else webview.SAVE_DIALOG

    class WebviewDialogs(Dialogs):
        native = True

        def open_video(self):
            return _first(window.create_file_dialog(OPEN, allow_multiple=False, file_types=VIDEO_TYPES))

        def save_video(self, default_name, folder, ext=".mp4"):
            kind = "Imagen PNG (*.png)" if ext == ".png" else "Video MP4 (*.mp4)"
            return _first(window.create_file_dialog(
                SAVE, directory=folder or "", save_filename=default_name, file_types=(kind,)))

    return WebviewDialogs()


def run_gui():
    srv, url = start_server()
    try:
        import webview
    except Exception:
        webview = None

    if webview is not None:
        loaded = threading.Event()
        try:
            window = webview.create_window(
                f"ASVI {__version__}", url, width=1320, height=860,
                min_size=(980, 640), background_color="#12141c")
            STATE.dialogs = _make_dialogs(webview, window)
            window.events.loaded += lambda: loaded.set()
            webview.start(gui="edgechromium" if sys.platform == "win32" else None)
            if loaded.is_set():
                cleanup()
                return 0
        except Exception:
            pass
        STATE.dialogs = Dialogs()          # sin ventana nativa: modo navegador

    # ---- alternativa: navegador predeterminado ----
    webbrowser.open(url)
    print(f"ASVI en {url}  (cierra la pestana o pulsa Ctrl+C para salir)")
    try:
        while not STATE.quit_event.is_set():
            time.sleep(0.5)
            if STATE.pinged and time.time() - STATE.last_ping > 20:
                break
    except KeyboardInterrupt:
        pass
    cleanup()
    return 0


def selftest(out_path):
    """Comprueba que el servidor y la interfaz funcionan (sirve para el .exe en CI)."""
    result = {"ok": False, "version": __version__}
    try:
        srv, url = start_server()
        html = urllib.request.urlopen(url, timeout=10).read().decode()
        result["ui_served"] = "ASVI" in html and STATE.token in html
        req = urllib.request.Request(url + "api/status", headers={"X-Token": STATE.token})
        status = json.loads(urllib.request.urlopen(req, timeout=10).read())
        result["status_ok"] = status.get("version") == __version__
        try:
            bad = urllib.request.Request(url + "api/status")
            urllib.request.urlopen(bad, timeout=10)
            result["token_enforced"] = False
        except Exception:
            result["token_enforced"] = True
        try:
            import webview  # noqa: F401
            result["webview_import"] = True
        except Exception as e:  # noqa: BLE001
            result["webview_import"] = f"{type(e).__name__}: {e}"
        result["ok"] = bool(result["ui_served"] and result["status_ok"] and result["token_enforced"])
        srv.shutdown()
    except Exception as e:  # noqa: BLE001
        result["error"] = f"{type(e).__name__}: {e}"
    if out_path:
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2)
    else:
        print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "--selftest":
        return selftest(argv[1] if len(argv) > 1 else None)
    if argv and not argv[0].startswith("-"):
        from .cli import main as cli_main
        cli_main(argv)
        return 0
    return run_gui()
