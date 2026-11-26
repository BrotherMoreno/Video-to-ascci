"""Punto de entrada del .exe (PyInstaller). Sin argumentos abre la interfaz."""
import os
import sys

# En modo --windowed no hay consola: evita errores al escribir en stdout/stderr
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        from ascii_video_studio.cli import main
    else:
        from ascii_video_studio.gui import main
    main()
