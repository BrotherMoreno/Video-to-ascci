"""Uso por terminal: python run.py entrada.mp4 salida.mp4 --cols 160 --modo paleta --paleta Fuego"""

import argparse
import sys
import time

from .engine import (CHARSETS, PALETTES, QUALITY, Settings, convert_image, convert_video,
                     default_output_path, is_image)

MODOS = {"original": "Original", "color": "Un color", "degradado": "Degradado", "paleta": "Paleta"}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ASVI",
                                 description="Convierte videos a video ASCII con color.")
    ap.add_argument("entrada")
    ap.add_argument("salida", nargs="?")
    ap.add_argument("--cols", type=int, default=200, help="columnas (detalle)")
    ap.add_argument("--charset", choices=list(CHARSETS), default="Clasico")
    ap.add_argument("--caracteres", default="", help="conjunto propio, de oscuro a claro")
    ap.add_argument("--umbral", type=int, default=0, help="0-100: brillo minimo para dibujar")
    ap.add_argument("--contraste", type=float, default=1.3)
    ap.add_argument("--modo", choices=list(MODOS), default="original")
    ap.add_argument("--color1", default="#3ddc84", help="color (o color oscuro del degradado)")
    ap.add_argument("--color2", default="#ff4fd8", help="color claro del degradado")
    ap.add_argument("--paleta", choices=list(PALETTES), default="Fuego")
    ap.add_argument("--intensidad", type=float, default=1.3, help="intensidad del color (modo original)")
    ap.add_argument("--fondo", default="#000000", help="color de fondo, ej. #000000 o 'blanco'")
    ap.add_argument("--ancho", type=int, default=1920, help="lado largo del video en px (0 = usar --fuente)")
    ap.add_argument("--fuente", type=int, default=12, help="tamano de letra (si --ancho es 0)")
    ap.add_argument("--estabilidad", type=int, default=25, help="0-100: 0 = las letras cambian siempre; mas = mas calmadas")
    ap.add_argument("--tonos", type=float, default=0.7, help="curva de tonos (menos = letras mas densas)")
    ap.add_argument("--niveles", type=int, default=0, help="reduce los colores a N niveles (0 = todos)")
    ap.add_argument("--blancos", type=float, default=0.5, help="0-1: acerca los blancos al blanco puro")
    ap.add_argument("--brillo", type=float, default=1.8, help="brillo del texto")
    ap.add_argument("--relleno", type=float, default=0.0, help="0-1: color de fondo de cada celda (0 = solo letras)")
    ap.add_argument("--grosor", type=float, default=0.7, help="0-1: grosor de las letras")
    ap.add_argument("--sin-suavizado", action="store_true", help="color por bloques, sin suavizar")
    ap.add_argument("--fps", type=float, default=0)
    ap.add_argument("--segundos", type=float, default=0)
    ap.add_argument("--calidad", choices=list(QUALITY), default="equilibrado")
    ap.add_argument("--invertir", action="store_true")
    ap.add_argument("--sin-audio", action="store_true")
    ap.add_argument("--sin-gpu", action="store_true")
    a = ap.parse_args(argv)

    bg = {"negro": "#000000", "blanco": "#ffffff"}.get(a.fondo.lower(), a.fondo)
    s = Settings(cols=a.cols, charset=a.charset, chars=a.caracteres, threshold=a.umbral,
                 contrast=a.contraste, invert=a.invertir, color_mode=MODOS[a.modo],
                 color1=a.color1, color2=a.color2, palette=a.paleta, color_boost=a.intensidad,
                 bg_color=bg, font_size=a.fuente, out_width=a.ancho, stability=a.estabilidad, tone=a.tonos,
                 color_levels=a.niveles, white_lift=a.blancos, brightness=a.brillo,
                 fill=a.relleno, weight=a.grosor, smooth_color=not a.sin_suavizado, max_seconds=a.segundos, fps=a.fps,
                 keep_audio=not a.sin_audio, quality=a.calidad, use_gpu=not a.sin_gpu)
    s = Settings.from_dict(s.__dict__)
    out = a.salida or default_output_path(a.entrada)
    t0 = time.time()

    def prog(p):
        sys.stdout.write(f"\rProgreso: {p * 100:5.1f}%")
        sys.stdout.flush()

    convert = convert_image if is_image(a.entrada) else convert_video
    _, enc = convert(a.entrada, out, s, progress=prog)
    print(f"\nListo: {out} ({time.time() - t0:.1f} s, encoder: {enc})")


if __name__ == "__main__":
    main()
