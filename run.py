"""Punto de entrada del .exe (PyInstaller).

  ASCIIVideoStudio.exe                       -> abre la aplicacion
  ASCIIVideoStudio.exe video.mp4 salida.mp4  -> convierte por terminal
"""
import os
import sys

# En modo --windowed no hay consola: evita errores al escribir en stdout/stderr
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

if __name__ == "__main__":
    from ascii_video_studio.app import main
    sys.exit(main())
