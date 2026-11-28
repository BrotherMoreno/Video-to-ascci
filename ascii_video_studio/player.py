"""Reproductor de vista previa: lee el video, lo convierte a ASCII y publica JPEGs."""

import threading
import time

import cv2

from .engine import Settings, grid_size, make_small, prepare, render_small


class Player:
    def __init__(self):
        self._lock = threading.Lock()
        self._cond = threading.Condition()
        self._gen = 0
        self.settings = Settings()
        self.paused = False
        self.seek_req = None
        self.dirty = False
        self.view_w = 1000            # ancho maximo de la imagen enviada al navegador
        # estado publicado
        self.frame_id = 0
        self.jpeg = None
        self.pos = 0
        self.total = 0
        self.grid = (0, 0)
        self.res = (0, 0)
        self.error = None

    # ---- control ----
    def load(self, path):
        self._gen += 1
        gen = self._gen
        self.paused = False
        self.seek_req = None
        self.error = None
        self.pos = self.total = 0
        self.jpeg = None
        threading.Thread(target=self._run, args=(path, gen), daemon=True).start()

    def stop(self):
        self._gen += 1
        with self._cond:
            self._cond.notify_all()

    def set_settings(self, s: Settings):
        self.settings = s
        self.dirty = True

    def wait_frame(self, last_id, timeout=1.5):
        with self._cond:
            if self.frame_id == last_id:
                self._cond.wait(timeout)
            return self.frame_id, self.jpeg

    # ---- hilo ----
    def _publish(self, small, w, h, pos, total):
        s = self.settings
        p = prepare(s)
        cols, rows = grid_size(w, h, s.cols, p.cw, p.ch)
        if small.shape[1] != cols or small.shape[0] != rows:
            return False
        img = render_small(small, p)
        ih, iw = img.shape[:2]
        if iw > self.view_w:
            sc = self.view_w / iw
            img = cv2.resize(img, (self.view_w, max(1, int(ih * sc))), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 82])
        if not ok:
            return False
        with self._cond:
            self.jpeg = buf.tobytes()
            self.pos, self.total = pos, total
            self.grid = (cols, rows)
            self.res = (cols * p.cw, rows * p.ch)
            self.frame_id += 1
            self._cond.notify_all()
        return True

    def _run(self, path, gen):
        cap = cv2.VideoCapture(path)
        if not cap.isOpened():
            self.error = "No se pudo abrir el video."
            return
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        if fps < 1 or fps > 240:
            fps = 30.0
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        interval = 1.0 / fps
        pos, frame, first = 0, None, True
        next_t = time.perf_counter()

        def grid_for(s):
            p = prepare(s)
            return grid_size(w, h, s.cols, p.cw, p.ch)

        def publish_frame():
            s = self.settings
            cols, rows = grid_for(s)
            return self._publish(make_small(frame, cols, rows), w, h, pos, total)

        try:
            while gen == self._gen:
                if self.seek_req is not None:
                    tgt = max(0, min(self.seek_req, max(total - 1, 0)))
                    self.seek_req = None
                    cap.set(cv2.CAP_PROP_POS_FRAMES, tgt)
                    ok, f = cap.read()
                    if ok:
                        frame, pos = f, tgt + 1
                        publish_frame()
                    next_t = time.perf_counter()
                    continue

                if self.paused:
                    if (self.dirty or first) and frame is not None:
                        self.dirty = False
                        first = False
                        publish_frame()
                    time.sleep(0.03)
                    next_t = time.perf_counter()
                    continue

                ok, f = cap.read()
                if not ok:                       # fin: vuelve al inicio
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    pos = 0
                    next_t = time.perf_counter()
                    continue
                frame, pos = f, pos + 1
                self.dirty = False
                first = False
                publish_frame()

                next_t += interval
                lag = time.perf_counter() - next_t
                if lag > interval:               # va atrasado: salta frames
                    skip = min(int(lag / interval), 12)
                    for _ in range(skip):
                        cap.grab()
                        pos += 1
                    next_t += skip * interval
                    if time.perf_counter() - next_t > 1.0:
                        next_t = time.perf_counter()
                else:
                    wait = next_t - time.perf_counter()
                    if wait > 0:
                        time.sleep(wait)
        finally:
            cap.release()
