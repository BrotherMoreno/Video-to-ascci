"""Interfaz grafica (Tkinter) de ASCII Video Studio."""

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from . import __version__
from .engine import (CHARSETS, MODES, Cancelled, Settings, convert_video,
                     default_output_path, preview_frame)

BG = "#16161d"
PANEL = "#1f1f2b"
FG = "#e8e8f0"
MUTED = "#9a9ab0"
ACCENT = "#3ddc84"

VIDEO_TYPES = [
    ("Videos", "*.mp4 *.mov *.avi *.mkv *.webm *.m4v *.wmv *.flv"),
    ("Todos los archivos", "*.*"),
]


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
        self.geometry("1120x800")
        self.minsize(1000, 780)
        self.configure(bg=BG)

        self.video_path = None
        self.output_path = None
        self.worker = None
        self.cancel_flag = False
        self.events = queue.Queue()
        self._preview_job = None
        self._preview_img = None      # PIL (resultado crudo)
        self._preview_tk = None       # PhotoImage vivo (evita que lo recoja el GC)

        self._style()
        self._vars()
        self._build()
        self.after(100, self._poll)

    # ------------------------------------------------------------------ estilo
    def _style(self):
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure(".", background=BG, foreground=FG, fieldbackground=PANEL)
        st.configure("TFrame", background=BG)
        st.configure("Panel.TFrame", background=PANEL)
        st.configure("TLabel", background=PANEL, foreground=FG)
        st.configure("Muted.TLabel", background=PANEL, foreground=MUTED)
        st.configure("Title.TLabel", background=PANEL, foreground=ACCENT,
                     font=("Segoe UI", 15, "bold"))
        st.configure("TCheckbutton", background=PANEL, foreground=FG)
        st.configure("TRadiobutton", background=PANEL, foreground=FG)
        st.configure("TButton", padding=6)
        st.configure("Accent.TButton", background=ACCENT, foreground="#08140d",
                     font=("Segoe UI", 10, "bold"), padding=8)
        st.map("Accent.TButton", background=[("active", "#5fe89d"), ("disabled", "#3a4a40")])
        st.configure("TCombobox", fieldbackground=BG, background=PANEL, foreground=FG,
                     arrowcolor=FG)
        st.map("TCombobox",
               fieldbackground=[("readonly", BG)],
               foreground=[("readonly", FG)],
               selectbackground=[("readonly", BG)],
               selectforeground=[("readonly", FG)])
        self.option_add("*TCombobox*Listbox.background", PANEL)
        self.option_add("*TCombobox*Listbox.foreground", FG)
        self.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.option_add("*TCombobox*Listbox.selectForeground", "#08140d")
        st.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor=BG)
        st.configure("TScale", background=PANEL)

    def _vars(self):
        self.v_cols = tk.IntVar(value=120)
        self.v_font = tk.IntVar(value=12)
        self.v_contrast = tk.DoubleVar(value=1.3)
        self.v_boost = tk.DoubleVar(value=1.3)
        self.v_fps = tk.IntVar(value=0)
        self.v_charset = tk.StringVar(value="Clasico")
        self.v_mode = tk.StringVar(value="Color")
        self.v_bg = tk.StringVar(value="Negro")
        self.v_invert = tk.BooleanVar(value=False)
        self.v_audio = tk.BooleanVar(value=True)
        self.v_short = tk.BooleanVar(value=False)
        self.v_status = tk.StringVar(value="Abre un video para empezar.")
        self.v_file = tk.StringVar(value="Ningun video seleccionado")

    # ----------------------------------------------------------------- layout
    def _build(self):
        root = ttk.Frame(self)
        root.pack(fill="both", expand=True, padx=10, pady=10)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(0, weight=1)

        side = ttk.Frame(root, style="Panel.TFrame", padding=14)
        side.grid(row=0, column=0, sticky="ns", padx=(0, 10))
        ttk.Label(side, text="ASCII Video Studio", style="Title.TLabel").pack(anchor="w")
        ttk.Label(side, text="Convierte videos en arte ASCII con color",
                  style="Muted.TLabel").pack(anchor="w", pady=(0, 10))

        ttk.Button(side, text="Abrir video...", command=self.pick_video).pack(fill="x")
        ttk.Label(side, textvariable=self.v_file, style="Muted.TLabel",
                  wraplength=250).pack(anchor="w", pady=(4, 10))

        self._slider(side, "Ancho (caracteres)", self.v_cols, 40, 320, 2, "{:.0f}")
        self._slider(side, "Tamano de letra", self.v_font, 6, 24, 1, "{:.0f}")
        self._slider(side, "Contraste", self.v_contrast, 0.5, 2.5, 0.05, "{:.2f}")
        self._slider(side, "Intensidad del color", self.v_boost, 0.5, 2.5, 0.05, "{:.2f}")
        self._slider(side, "FPS (0 = original)", self.v_fps, 0, 60, 1, "{:.0f}")

        self._combo(side, "Caracteres", self.v_charset, list(CHARSETS))
        self._combo(side, "Modo de color", self.v_mode, list(MODES))

        row = ttk.Frame(side, style="Panel.TFrame")
        row.pack(fill="x", pady=(6, 0))
        ttk.Label(row, text="Fondo:").pack(side="left")
        for t in ("Negro", "Blanco"):
            ttk.Radiobutton(row, text=t, value=t, variable=self.v_bg,
                            command=self.schedule_preview).pack(side="left", padx=6)

        ttk.Checkbutton(side, text="Invertir brillo", variable=self.v_invert,
                        command=self.schedule_preview).pack(anchor="w", pady=(6, 0))
        ttk.Checkbutton(side, text="Conservar audio", variable=self.v_audio).pack(anchor="w")
        ttk.Checkbutton(side, text="Solo los primeros 5 segundos (prueba)",
                        variable=self.v_short).pack(anchor="w")

        self.btn_go = ttk.Button(side, text="Convertir a ASCII", style="Accent.TButton",
                                 command=self.start)
        self.btn_go.pack(fill="x", pady=(14, 4))
        self.btn_cancel = ttk.Button(side, text="Cancelar", command=self.cancel,
                                     state="disabled")
        self.btn_cancel.pack(fill="x")
        self.btn_open = ttk.Button(side, text="Abrir resultado", command=self.open_result,
                                   state="disabled")
        self.btn_open.pack(fill="x", pady=(4, 0))

        main = ttk.Frame(root, style="Panel.TFrame", padding=8)
        main.grid(row=0, column=1, sticky="nsew")
        main.rowconfigure(0, weight=1)
        main.columnconfigure(0, weight=1)
        self.canvas = tk.Canvas(main, bg="#000000", highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.canvas.bind("<Configure>", lambda e: self._draw_preview())
        self._canvas_text = self.canvas.create_text(
            10, 10, anchor="nw", fill=MUTED, font=("Segoe UI", 12),
            text="La vista previa aparecera aqui.")

        self.progress = ttk.Progressbar(main, maximum=100)
        self.progress.grid(row=1, column=0, sticky="ew", pady=(8, 2))
        ttk.Label(main, textvariable=self.v_status, style="Muted.TLabel").grid(
            row=2, column=0, sticky="w")

    def _slider(self, parent, label, var, lo, hi, step, fmt):
        box = ttk.Frame(parent, style="Panel.TFrame")
        box.pack(fill="x", pady=(4, 0))
        head = ttk.Frame(box, style="Panel.TFrame")
        head.pack(fill="x")
        ttk.Label(head, text=label).pack(side="left")
        val = ttk.Label(head, text=fmt.format(var.get()), style="Muted.TLabel")
        val.pack(side="right")

        def on_move(_=None):
            v = round(float(scale.get()) / step) * step
            if isinstance(var, tk.IntVar):
                var.set(int(round(v)))
            else:
                var.set(round(v, 2))
            val.config(text=fmt.format(var.get()))
            self.schedule_preview()

        scale = ttk.Scale(box, from_=lo, to=hi, orient="horizontal",
                          command=on_move)
        scale.set(var.get())
        scale.pack(fill="x")

    def _combo(self, parent, label, var, values):
        ttk.Label(parent, text=label).pack(anchor="w", pady=(6, 0))
        cb = ttk.Combobox(parent, textvariable=var, values=values, state="readonly")
        cb.pack(fill="x")
        cb.bind("<<ComboboxSelected>>", lambda e: self.schedule_preview())

    # --------------------------------------------------------------- ajustes
    def settings(self):
        return Settings(
            cols=int(self.v_cols.get()),
            charset=self.v_charset.get(),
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

    # ---------------------------------------------------------- vista previa
    def schedule_preview(self):
        if not self.video_path:
            return
        if self._preview_job:
            self.after_cancel(self._preview_job)
        self._preview_job = self.after(350, self.update_preview)

    def update_preview(self):
        self._preview_job = None
        if not self.video_path:
            return
        try:
            bgr = preview_frame(self.video_path, self.settings())
        except Exception as e:
            self.v_status.set(f"Vista previa: {e}")
            return
        self._preview_img = Image.fromarray(bgr[:, :, ::-1])
        self._draw_preview()

    def _draw_preview(self):
        if self._preview_img is None:
            return
        cw, ch = max(self.canvas.winfo_width(), 10), max(self.canvas.winfo_height(), 10)
        img = self._preview_img
        scale = min(cw / img.width, ch / img.height)
        size = (max(1, int(img.width * scale)), max(1, int(img.height * scale)))
        resample = Image.NEAREST if scale >= 1 else Image.LANCZOS
        self._preview_tk = ImageTk.PhotoImage(img.resize(size, resample))
        self.canvas.delete("all")
        self.canvas.create_image(cw // 2, ch // 2, image=self._preview_tk)

    # ----------------------------------------------------------------- acciones
    def pick_video(self):
        path = filedialog.askopenfilename(title="Elige un video", filetypes=VIDEO_TYPES)
        if not path:
            return
        self.video_path = path
        self.output_path = None
        self.btn_open.config(state="disabled")
        self.v_file.set(os.path.basename(path))
        self.v_status.set("Video cargado. Ajusta las opciones y pulsa Convertir.")
        self.progress["value"] = 0
        self.update_preview()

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

        self.worker = threading.Thread(target=work, daemon=True)
        self.worker.start()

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
        self.btn_go.config(state="normal")
        self.btn_cancel.config(state="disabled")
        self.btn_open.config(state="normal" if ok else "disabled")
        if ok:
            self.progress["value"] = 100
        self.v_status.set(msg)


def main():
    App().mainloop()
