"""Interfaz grafica (Tkinter) de ASCII Video Studio, con vista previa en vivo."""

import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import cv2
from PIL import Image, ImageTk

from . import __author__, __github__, __license_name__, __version__
from .engine import (CHARSETS, MODES, Cancelled, Settings, available_fonts,
                     build_atlas, chars_of, convert_video, default_output_path,
                     grid_size, render_frame)

THEMES = {
    "dark": dict(bg="#101015", panel="#1a1a23", field="#101015", fg="#e9e9f2",
                 muted="#8d8da3", border="#2b2b3a", accent="#6aa0ff",
                 accent_fg="#07101f", accent_hover="#8bb7ff", canvas="#0b0b10"),
    "light": dict(bg="#f3f4f7", panel="#ffffff", field="#ffffff", fg="#1b1d24",
                  muted="#6c7080", border="#e1e3ea", accent="#5b8def",
                  accent_fg="#ffffff", accent_hover="#7aa3f5", canvas="#fafbfc"),
}

VIDEO_TYPES = [
    ("Videos", "*.mp4 *.mov *.avi *.mkv *.webm *.m4v *.wmv *.flv"),
    ("Todos los archivos", "*.*"),
]

DEFAULTS = dict(cols=120, threshold=0, font=12, gap_h=0, gap_v=0,
                contrast=1.3, boost=1.3, fps=0)


def open_path(path):
    """Abre un archivo con el programa predeterminado del sistema."""
    try:
        if sys.platform == "win32":
            os.startfile(path)  # noqa: S606
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception as e:
        messagebox.showerror("No se pudo abrir", str(e))


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"ASCII Video Studio {__version__}")
        self.geometry("1280x820")
        self.minsize(1100, 700)

        # --- estado ---
        self.video_path = None
        self.output_path = None
        self.events = queue.Queue()
        self.cancel_flag = False
        self.converting = False
        self.fonts = available_fonts()

        # --- estado del reproductor (hilo) ---
        self._gen = 0
        self._paused = False
        self._was_paused = False
        self._seek_req = None
        self._dirty = False
        self._latest = None
        self._cv_wh = (800, 500)
        self._player_error = None
        self._dragging = False
        self._photo = None
        self._snap = Settings()

        self._cards = []
        self._sliders = []
        self.style = ttk.Style(self)
        self.style.theme_use("clam")
        self.theme_name = "dark"

        self._vars()
        self._build()
        self._apply_theme("dark")
        self._changed()

        self.protocol("WM_DELETE_WINDOW", self._close)
        self.bind("<space>", lambda e: self.toggle_play()
                  if not isinstance(self.focus_get(), (ttk.Entry, ttk.Combobox)) else None)
        self.after(15, self._tick)
        self.after(100, self._poll)

    # ------------------------------------------------------------ variables
    def _vars(self):
        d = DEFAULTS
        self.v_cols = tk.IntVar(value=d["cols"])
        self.v_threshold = tk.IntVar(value=d["threshold"])
        self.v_font = tk.IntVar(value=d["font"])
        self.v_gap_h = tk.IntVar(value=d["gap_h"])
        self.v_gap_v = tk.IntVar(value=d["gap_v"])
        self.v_contrast = tk.DoubleVar(value=d["contrast"])
        self.v_boost = tk.DoubleVar(value=d["boost"])
        self.v_fps = tk.IntVar(value=d["fps"])
        self.v_charset = tk.StringVar(value="Clasico")
        self.v_chars = tk.StringVar(value=CHARSETS["Clasico"])
        self.v_mode = tk.StringVar(value="Color")
        self.v_bg = tk.StringVar(value="Negro")
        self.v_fontname = tk.StringVar(value="Automatica")
        self.v_invert = tk.BooleanVar(value=False)
        self.v_audio = tk.BooleanVar(value=True)
        self.v_short = tk.BooleanVar(value=False)
        self.v_status = tk.StringVar(value="Abre un video para empezar.")
        self.v_file = tk.StringVar(value="Ningun video seleccionado")
        self.v_play = tk.StringVar(value="Pausa")
        self.v_theme_btn = tk.StringVar(value="Modo claro")
        self.v_frames = tk.StringVar(value="-")
        self.v_grid = tk.StringVar(value="-")
        self.v_res = tk.StringVar(value="-")

    # --------------------------------------------------------------- layout
    def _build(self):
        root = ttk.Frame(self, style="Page.TFrame")
        root.pack(fill="both", expand=True, padx=10, pady=10)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(0, weight=1)

        # ===== barra lateral con scroll =====
        side_wrap = ttk.Frame(root, style="Page.TFrame")
        side_wrap.grid(row=0, column=0, sticky="ns", padx=(0, 10))
        self.side_canvas = tk.Canvas(side_wrap, width=300, highlightthickness=0, bd=0)
        sb = ttk.Scrollbar(side_wrap, orient="vertical", command=self.side_canvas.yview)
        self.side_canvas.configure(yscrollcommand=sb.set)
        self.side_canvas.pack(side="left", fill="y")
        sb.pack(side="left", fill="y")
        side = ttk.Frame(self.side_canvas, style="Page.TFrame")
        win = self.side_canvas.create_window((0, 0), window=side, anchor="nw")
        side.bind("<Configure>", lambda e: self.side_canvas.configure(
            scrollregion=self.side_canvas.bbox("all")))
        self.side_canvas.bind("<Configure>", lambda e: self.side_canvas.itemconfigure(win, width=e.width))
        for w in (self.side_canvas, side):
            w.bind("<Enter>", self._bind_wheel)
            w.bind("<Leave>", self._unbind_wheel)

        # --- FUENTE ---
        body = self._card(side, "Fuente")
        ttk.Button(body, text="Abrir video...", command=self.pick_video).pack(fill="x")
        ttk.Label(body, textvariable=self.v_file, style="Muted.TLabel",
                  wraplength=250).pack(anchor="w", pady=(4, 6))
        ttk.Checkbutton(body, text="Conservar audio", variable=self.v_audio).pack(anchor="w")
        ttk.Checkbutton(body, text="Solo los primeros 5 s (prueba)",
                        variable=self.v_short).pack(anchor="w")
        self.btn_go = ttk.Button(body, text="Generar video ASCII completo",
                                 style="Accent.TButton", command=self.start)
        self.btn_go.pack(fill="x", pady=(10, 4))
        row = ttk.Frame(body)
        row.pack(fill="x")
        self.btn_cancel = ttk.Button(row, text="Cancelar", command=self.cancel, state="disabled")
        self.btn_cancel.pack(side="left", fill="x", expand=True, padx=(0, 3))
        self.btn_open = ttk.Button(row, text="Abrir resultado", command=self.open_result,
                                   state="disabled")
        self.btn_open.pack(side="left", fill="x", expand=True, padx=(3, 0))

        # --- CONVERSION ---
        body = self._card(side, "Conversion")
        self._slider(body, "Columnas", self.v_cols, 40, 320, 2, "{:.0f}", DEFAULTS["cols"])
        self._slider(body, "Umbral", self.v_threshold, 0, 100, 1, "{:.0f}", DEFAULTS["threshold"])
        self._slider(body, "Contraste", self.v_contrast, 0.5, 2.5, 0.05, "{:.2f}", DEFAULTS["contrast"])
        self._slider(body, "Intensidad del color", self.v_boost, 0.5, 2.5, 0.05, "{:.2f}", DEFAULTS["boost"])
        self._slider(body, "FPS de salida (0 = original)", self.v_fps, 0, 60, 1, "{:.0f}", DEFAULTS["fps"],
                     live=False)

        ttk.Label(body, text="CONJUNTO DE CARACTERES", style="Cap.TLabel").pack(anchor="w", pady=(8, 2))
        cb = ttk.Combobox(body, textvariable=self.v_charset, values=list(CHARSETS),
                          state="readonly")
        cb.pack(fill="x")
        cb.bind("<<ComboboxSelected>>", self._on_charset)
        ent = ttk.Entry(body, textvariable=self.v_chars, font=("Consolas", 9))
        ent.pack(fill="x", pady=(4, 0))
        self.v_chars.trace_add("write", lambda *a: self._changed())
        ttk.Label(body, text="De oscuro a claro. Puedes escribir el tuyo.",
                  style="Muted.TLabel").pack(anchor="w")

        row = ttk.Frame(body)
        row.pack(fill="x", pady=(6, 0))
        ttk.Button(row, text="Invertir", command=self.toggle_invert).pack(
            side="left", fill="x", expand=True, padx=(0, 3))
        ttk.Button(row, text="Restablecer", command=self.reset).pack(
            side="left", fill="x", expand=True, padx=(3, 0))

        ttk.Label(body, text="MODO DE COLOR", style="Cap.TLabel").pack(anchor="w", pady=(8, 2))
        cb2 = ttk.Combobox(body, textvariable=self.v_mode, values=list(MODES), state="readonly")
        cb2.pack(fill="x")
        cb2.bind("<<ComboboxSelected>>", lambda e: self._changed())

        row = ttk.Frame(body)
        row.pack(fill="x", pady=(8, 0))
        ttk.Label(row, text="Fondo:").pack(side="left")
        for t in ("Negro", "Blanco"):
            ttk.Radiobutton(row, text=t, value=t, variable=self.v_bg,
                            command=self._changed).pack(side="left", padx=6)

        # --- APARIENCIA ---
        body = self._card(side, "Apariencia")
        ttk.Label(body, text="FUENTE", style="Cap.TLabel").pack(anchor="w", pady=(0, 2))
        cb3 = ttk.Combobox(body, textvariable=self.v_fontname, values=list(self.fonts),
                           state="readonly")
        cb3.pack(fill="x")
        cb3.bind("<<ComboboxSelected>>", lambda e: self._changed())
        self._slider(body, "Tamano de letra", self.v_font, 6, 24, 1, "{:.0f}", DEFAULTS["font"])
        self._slider(body, "Espacio vertical (px)", self.v_gap_v, 0, 8, 1, "{:.0f}", DEFAULTS["gap_v"])
        self._slider(body, "Espacio horizontal (px)", self.v_gap_h, 0, 8, 1, "{:.0f}", DEFAULTS["gap_h"])

        self.credit = ttk.Label(side, text=f"Por {__author__} ({__github__})\n"
                                           f"{__license_name__} - Solo uso no comercial",
                                style="PageMuted.TLabel", justify="left")
        self.credit.pack(anchor="w", pady=(2, 6))

        # ===== zona de vista previa =====
        main = tk.Frame(root, bd=0, highlightthickness=1)
        self._cards.append(main)
        main.grid(row=0, column=1, sticky="nsew")
        main.rowconfigure(1, weight=1)
        main.columnconfigure(0, weight=1)

        head = ttk.Frame(main, padding=(14, 10))
        head.grid(row=0, column=0, sticky="ew")
        ttk.Label(head, text="Vista previa", style="Title.TLabel").pack(side="left")
        ttk.Button(head, textvariable=self.v_theme_btn, command=self.toggle_theme).pack(side="right")
        self.btn_play = ttk.Button(head, textvariable=self.v_play, command=self.toggle_play)
        self.btn_play.pack(side="right", padx=(0, 8))

        self.canvas = tk.Canvas(main, highlightthickness=0, bd=0)
        self.canvas.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 6))
        self.canvas.bind("<Configure>", self._on_canvas_resize)
        self._hint = self.canvas.create_text(
            10, 10, anchor="center", font=("Segoe UI", 12),
            text="Abre un video para verlo en ASCII en tiempo real.")

        self.seek = ttk.Scale(main, from_=0, to=100, orient="horizontal")
        self.seek.grid(row=2, column=0, sticky="ew", padx=14)
        self.seek.bind("<ButtonPress-1>", lambda e: setattr(self, "_dragging", True))
        self.seek.bind("<ButtonRelease-1>", self._seek_release)

        stats = ttk.Frame(main, padding=(14, 8, 14, 4))
        stats.grid(row=3, column=0, sticky="ew")
        for i in range(3):
            stats.columnconfigure(i, weight=1)
        for i, (cap, var) in enumerate((("FRAMES", self.v_frames), ("GRID", self.v_grid),
                                        ("RESOLUCION", self.v_res))):
            ttk.Label(stats, text=cap, style="Cap.TLabel").grid(row=0, column=i)
            ttk.Label(stats, textvariable=var).grid(row=1, column=i)

        self.progress = ttk.Progressbar(main, maximum=100)
        self.progress.grid(row=4, column=0, sticky="ew", padx=14, pady=(6, 2))
        ttk.Label(main, textvariable=self.v_status, style="Muted.TLabel").grid(
            row=5, column=0, sticky="w", padx=14, pady=(0, 10))

    def _card(self, parent, title):
        f = tk.Frame(parent, bd=0, highlightthickness=1)
        self._cards.append(f)
        f.pack(fill="x", pady=(0, 10))
        ttk.Label(f, text=title.upper(), style="Head.TLabel").pack(anchor="w", padx=12, pady=(10, 6))
        body = ttk.Frame(f, padding=(12, 0, 12, 12))
        body.pack(fill="x")
        return body

    def _slider(self, parent, label, var, lo, hi, step, fmt, default, live=True):
        box = ttk.Frame(parent)
        box.pack(fill="x", pady=(4, 0))
        head = ttk.Frame(box)
        head.pack(fill="x")
        ttk.Label(head, text=label.upper(), style="Cap.TLabel").pack(side="left")
        val = ttk.Label(head, text=fmt.format(var.get()), style="Muted.TLabel")
        val.pack(side="right")
        scale = ttk.Scale(box, from_=lo, to=hi, orient="horizontal")

        def on_move(_=None):
            v = round(float(scale.get()) / step) * step
            v = int(round(v)) if isinstance(var, tk.IntVar) else round(v, 2)
            if v != var.get():
                var.set(v)
            val.config(text=fmt.format(var.get()))
            if live:
                self._changed()

        scale.configure(command=on_move)
        scale.set(var.get())
        scale.pack(fill="x")
        self._sliders.append((var, scale, default))

    # ---------------------------------------------------------------- tema
    def _apply_theme(self, name):
        t = THEMES[name]
        self.theme_name = name
        self.t = t
        self.v_theme_btn.set("Modo claro" if name == "dark" else "Modo oscuro")
        st = self.style
        self.configure(bg=t["bg"])
        st.configure(".", background=t["panel"], foreground=t["fg"], fieldbackground=t["field"],
                     bordercolor=t["border"], lightcolor=t["border"], darkcolor=t["border"],
                     troughcolor=t["border"], arrowcolor=t["fg"], insertcolor=t["fg"],
                     focuscolor=t["panel"])
        st.configure("TFrame", background=t["panel"])
        st.configure("Page.TFrame", background=t["bg"])
        st.configure("TLabel", background=t["panel"], foreground=t["fg"])
        st.configure("Muted.TLabel", background=t["panel"], foreground=t["muted"])
        st.configure("PageMuted.TLabel", background=t["bg"], foreground=t["muted"])
        st.configure("Cap.TLabel", background=t["panel"], foreground=t["muted"],
                     font=("Segoe UI", 8))
        st.configure("Head.TLabel", background=t["panel"], foreground=t["fg"],
                     font=("Segoe UI", 9, "bold"))
        st.configure("Title.TLabel", background=t["panel"], foreground=t["fg"],
                     font=("Segoe UI", 13))
        st.configure("TButton", background=t["panel"], foreground=t["fg"], padding=6,
                     bordercolor=t["border"])
        st.map("TButton", background=[("active", t["border"]), ("disabled", t["panel"])],
               foreground=[("disabled", t["muted"])])
        st.configure("Accent.TButton", background=t["accent"], foreground=t["accent_fg"],
                     font=("Segoe UI", 9, "bold"), padding=8, bordercolor=t["accent"])
        st.map("Accent.TButton",
               background=[("active", t["accent_hover"]), ("disabled", t["border"])],
               foreground=[("disabled", t["muted"])])
        st.configure("TCheckbutton", background=t["panel"], foreground=t["fg"],
                     indicatorbackground=t["field"], indicatorforeground=t["accent"])
        st.map("TCheckbutton", background=[("active", t["panel"])])
        st.configure("TRadiobutton", background=t["panel"], foreground=t["fg"],
                     indicatorbackground=t["field"], indicatorforeground=t["accent"])
        st.map("TRadiobutton", background=[("active", t["panel"])])
        st.configure("TCombobox", fieldbackground=t["field"], background=t["panel"],
                     foreground=t["fg"], arrowcolor=t["fg"])
        st.map("TCombobox", fieldbackground=[("readonly", t["field"])],
               foreground=[("readonly", t["fg"])],
               selectbackground=[("readonly", t["field"])],
               selectforeground=[("readonly", t["fg"])])
        st.configure("TEntry", fieldbackground=t["field"], foreground=t["fg"])
        st.configure("Horizontal.TScale", background=t["accent"], troughcolor=t["border"])
        st.configure("Horizontal.TProgressbar", background=t["accent"], troughcolor=t["border"])
        st.configure("Vertical.TScrollbar", background=t["border"], troughcolor=t["bg"],
                     arrowcolor=t["fg"])
        self.option_add("*TCombobox*Listbox.background", t["panel"])
        self.option_add("*TCombobox*Listbox.foreground", t["fg"])
        self.option_add("*TCombobox*Listbox.selectBackground", t["accent"])
        self.option_add("*TCombobox*Listbox.selectForeground", t["accent_fg"])

        for f in self._cards:
            f.configure(bg=t["panel"], highlightbackground=t["border"],
                        highlightcolor=t["border"])
        self.side_canvas.configure(bg=t["bg"])
        self.canvas.configure(bg=t["canvas"])
        self.canvas.itemconfigure(self._hint, fill=t["muted"])

    def toggle_theme(self):
        self._apply_theme("light" if self.theme_name == "dark" else "dark")
        self._changed()

    # ------------------------------------------------------ rueda del mouse
    def _bind_wheel(self, _):
        self.bind_all("<MouseWheel>", self._on_wheel)
        self.bind_all("<Button-4>", lambda e: self.side_canvas.yview_scroll(-2, "units"))
        self.bind_all("<Button-5>", lambda e: self.side_canvas.yview_scroll(2, "units"))

    def _unbind_wheel(self, _):
        self.unbind_all("<MouseWheel>")
        self.unbind_all("<Button-4>")
        self.unbind_all("<Button-5>")

    def _on_wheel(self, e):
        self.side_canvas.yview_scroll(int(-e.delta / 120) * 2, "units")

    # -------------------------------------------------------------- ajustes
    def settings(self):
        return Settings(
            cols=int(self.v_cols.get()),
            charset=self.v_charset.get(),
            chars=self.v_chars.get(),
            threshold=int(self.v_threshold.get()),
            font_path=self.fonts.get(self.v_fontname.get(), ""),
            gap_h=int(self.v_gap_h.get()),
            gap_v=int(self.v_gap_v.get()),
            mode=self.v_mode.get(),
            bg_white=(self.v_bg.get() == "Blanco"),
            font_size=int(self.v_font.get()),
            contrast=float(self.v_contrast.get()),
            color_boost=float(self.v_boost.get()),
            invert=bool(self.v_invert.get()),
            max_seconds=5.0 if self.v_short.get() else 0.0,
            fps=float(self.v_fps.get()),
            keep_audio=bool(self.v_audio.get()),
        )

    def _changed(self):
        """Cualquier ajuste: el reproductor usa la nueva configuracion enseguida."""
        self._snap = self.settings()
        self._dirty = True

    def _on_charset(self, _=None):
        self.v_chars.set(CHARSETS[self.v_charset.get()])

    def toggle_invert(self):
        self.v_invert.set(not self.v_invert.get())
        self._changed()

    def reset(self):
        for var, scale, default in self._sliders:
            scale.set(default)
            var.set(default)
        self.v_charset.set("Clasico")
        self.v_chars.set(CHARSETS["Clasico"])
        self.v_mode.set("Color")
        self.v_bg.set("Negro")
        self.v_fontname.set("Automatica")
        self.v_invert.set(False)
        self._changed()

    # ------------------------------------------------------------ reproductor
    def _on_canvas_resize(self, e):
        self._cv_wh = (max(e.width, 50), max(e.height, 50))
        self.canvas.coords(self._hint, e.width // 2, e.height // 2)
        self._dirty = True

    def toggle_play(self):
        if not self.video_path or self.converting:
            return
        self._paused = not self._paused
        self.v_play.set("Reproducir" if self._paused else "Pausa")

    def _seek_release(self, _):
        self._dragging = False
        if self.video_path:
            self._seek_req = int(float(self.seek.get()))

    def _start_player(self):
        self._gen += 1
        self._paused = False
        self.v_play.set("Pausa")
        self._player_error = None
        self._player_thread = threading.Thread(
            target=self._player, args=(self.video_path, self._gen), daemon=True)
        self._player_thread.start()

    def _player(self, path, gen):
        cap = cv2.VideoCapture(path)
        if not cap.isOpened():
            self._player_error = "No se pudo abrir el video."
            return
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        if fps < 1 or fps > 240:
            fps = 30.0
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        interval = 1.0 / fps
        pos, frame = 0, None
        next_t = time.perf_counter()
        first = True

        def publish():
            s = self._snap
            atlas = build_atlas(chars_of(s), s.font_size, s.font_path, s.gap_h, s.gap_v)
            _, cw, ch = atlas
            cols, rows = grid_size(w, h, s.cols, cw, ch)
            img = render_frame(frame, cols, rows, atlas, s)
            cvw, cvh = self._cv_wh
            scale = min(cvw / img.shape[1], cvh / img.shape[0])
            nw = max(1, int(img.shape[1] * scale))
            nh = max(1, int(img.shape[0] * scale))
            interp = cv2.INTER_NEAREST if scale >= 1 else cv2.INTER_AREA
            disp = cv2.resize(img, (nw, nh), interpolation=interp)
            self._latest = (Image.fromarray(disp[:, :, ::-1]), pos, total,
                            (cols, rows), (cols * cw, rows * ch))

        try:
            while gen == self._gen:
                if self._seek_req is not None:
                    tgt = max(0, min(self._seek_req, max(total - 1, 0)))
                    self._seek_req = None
                    cap.set(cv2.CAP_PROP_POS_FRAMES, tgt)
                    ok, f = cap.read()
                    if ok:
                        frame, pos = f, tgt + 1
                        publish()
                    next_t = time.perf_counter()
                    continue

                if self._paused:
                    if (self._dirty or first) and frame is not None:
                        self._dirty = False
                        first = False
                        publish()
                    time.sleep(0.03)
                    next_t = time.perf_counter()
                    continue

                ok, f = cap.read()
                if not ok:                       # fin: vuelve al inicio (bucle)
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    pos = 0
                    next_t = time.perf_counter()
                    continue
                frame, pos = f, pos + 1
                self._dirty = False
                first = False
                publish()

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

    def _tick(self):
        item = self._latest
        if item is not None:
            self._latest = None
            pil, pos, total, grid, res = item
            self._photo = ImageTk.PhotoImage(pil)
            cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
            self.canvas.delete("img")
            self.canvas.itemconfigure(self._hint, state="hidden")
            self.canvas.create_image(cw // 2, ch // 2, image=self._photo, tags="img")
            self.v_frames.set(f"{pos} / {total}" if total else str(pos))
            self.v_grid.set(f"{grid[0]} x {grid[1]}")
            self.v_res.set(f"{res[0]} x {res[1]} px")
            if total:
                self.seek.configure(to=max(total - 1, 1))
                if not self._dragging:
                    self.seek.set(pos)
        if self._player_error:
            self.v_status.set(self._player_error)
            self._player_error = None
        self.after(15, self._tick)

    # ------------------------------------------------------------- acciones
    def pick_video(self):
        path = filedialog.askopenfilename(title="Elige un video", filetypes=VIDEO_TYPES)
        if not path:
            return
        self.video_path = path
        self.output_path = None
        self.btn_open.config(state="disabled")
        self.v_file.set(os.path.basename(path))
        self.v_status.set("Video cargado. Ajusta las opciones viendo el resultado en vivo.")
        self.progress["value"] = 0
        self._changed()
        self._start_player()

    def start(self):
        if not self.video_path:
            messagebox.showinfo("Falta el video", "Primero abre un video.")
            return
        out = filedialog.asksaveasfilename(
            title="Guardar video ASCII como", defaultextension=".mp4",
            initialfile=os.path.basename(default_output_path(self.video_path)),
            initialdir=os.path.dirname(self.video_path),
            filetypes=[("Video MP4", "*.mp4")])
        if not out:
            return
        self.output_path = out
        self.cancel_flag = False
        self.converting = True
        self._was_paused = self._paused
        self._paused = True                 # libera CPU para la conversion
        self.v_play.set("Reproducir")
        self.btn_go.config(state="disabled")
        self.btn_cancel.config(state="normal")
        self.btn_open.config(state="disabled")
        self.progress["value"] = 0
        self.v_status.set("Convirtiendo...")
        s = self.settings()
        src = self.video_path

        def work():
            try:
                convert_video(src, out, s,
                              progress=lambda p: self.events.put(("progress", p)),
                              cancel=lambda: self.cancel_flag)
                self.events.put(("done", out))
            except Cancelled:
                self.events.put(("cancelled", None))
            except Exception as e:
                self.events.put(("error", str(e)))

        threading.Thread(target=work, daemon=True).start()

    def cancel(self):
        self.cancel_flag = True
        self.v_status.set("Cancelando...")

    def open_result(self):
        if self.output_path and os.path.exists(self.output_path):
            open_path(self.output_path)

    def _poll(self):
        try:
            while True:
                kind, data = self.events.get_nowait()
                if kind == "progress":
                    self.progress["value"] = data * 100
                    self.v_status.set(f"Convirtiendo... {data * 100:.0f}%")
                elif kind == "done":
                    self._finish("Listo: " + data, ok=True)
                elif kind == "cancelled":
                    self._finish("Conversion cancelada.")
                elif kind == "error":
                    self._finish("Error.")
                    messagebox.showerror("Error al convertir", data)
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def _finish(self, msg, ok=False):
        self.converting = False
        self._paused = self._was_paused
        self.v_play.set("Reproducir" if self._paused else "Pausa")
        self.btn_go.config(state="normal")
        self.btn_cancel.config(state="disabled")
        self.btn_open.config(state="normal" if ok else "disabled")
        if ok:
            self.progress["value"] = 100
        self.v_status.set(msg)

    def _close(self):
        self._gen += 1                       # pide al reproductor que termine
        th = getattr(self, "_player_thread", None)
        if th is not None:
            th.join(timeout=2.0)             # evita cerrar con el hilo usando OpenCV
        self._photo = None
        self._latest = None
        self.destroy()


def main():
    App().mainloop()
