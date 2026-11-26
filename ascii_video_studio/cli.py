"""Uso por terminal (opcional): python -m ascii_video_studio entrada.mp4 salida.mp4"""

import argparse
import sys
import time

from .engine import CHARSETS, MODES, Settings, convert_video, default_output_path


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ascii_video_studio",
                                 description="Convierte videos a video ASCII con color.")
    ap.add_argument("entrada")
    ap.add_argument("salida", nargs="?")
    ap.add_argument("--cols", type=int, default=140)
    ap.add_argument("--charset", choices=list(CHARSETS), default="Clasico")
    ap.add_argument("--modo", choices=list(MODES), default="Color")
    ap.add_argument("--umbral", type=int, default=0, help="0-100: brillo minimo para dibujar")
    ap.add_argument("--caracteres", default="", help="Conjunto propio, de oscuro a claro")
    ap.add_argument("--fondo", choices=["negro", "blanco"], default="negro")
    ap.add_argument("--fuente", type=int, default=12)
    ap.add_argument("--contraste", type=float, default=1.3)
    ap.add_argument("--color", type=float, default=1.3)
    ap.add_argument("--fps", type=float, default=0)
    ap.add_argument("--segundos", type=float, default=0)
    ap.add_argument("--invertir", action="store_true")
    ap.add_argument("--sin-audio", action="store_true")
    a = ap.parse_args(argv)

    s = Settings(cols=a.cols, charset=a.charset, chars=a.caracteres, threshold=a.umbral,
                 mode=a.modo,
                 bg_white=(a.fondo == "blanco"), font_size=a.fuente,
                 contrast=a.contraste, color_boost=a.color, invert=a.invertir,
                 max_seconds=a.segundos, fps=a.fps, keep_audio=not a.sin_audio)
    out = a.salida or default_output_path(a.entrada)
    t0 = time.time()

    def prog(p):
        sys.stdout.write(f"\rProgreso: {p * 100:5.1f}%")
        sys.stdout.flush()

    convert_video(a.entrada, out, s, progress=prog)
    print(f"\nListo: {out} ({time.time() - t0:.1f} s)")


if __name__ == "__main__":
    main()
