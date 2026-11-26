# ASCII Video Studio

Convierte cualquier video en un **video hecho de caracteres ASCII**, con **color** y **audio**.
Interfaz de escritorio para Windows, lista para compilarse a `.exe` con GitHub Actions.

## Funciones

- Vista previa en vivo: ves el resultado en un frame antes de convertir todo el video.
- Modos de color: **Color real**, escala de grises, verde Matrix, ámbar retro y cian neón.
- 5 conjuntos de caracteres (clásico, detallado, bloques, binario y mínimo).
- Fondo negro o blanco, contraste, intensidad del color, ancho en caracteres, tamaño de letra y FPS.
- Conserva el audio original. Botón para cancelar. Modo de prueba de 5 segundos.
- Salida en MP4 (H.264 + AAC), compatible con casi todo.

## Usar el .exe (sin instalar Python)

1. Ve a la pestaña **Releases** del repositorio (o a **Actions → último build → Artifacts**).
2. Descarga `ASCIIVideoStudio.exe` y ábrelo con doble clic.
3. Si Windows muestra *"Windows protegió tu PC"*, pulsa **Más información → Ejecutar de todos modos**
   (el .exe no está firmado digitalmente, es normal en apps hechas con PyInstaller).

## Ejecutar desde el código

```bash
pip install -r requirements.txt
python run.py                      # abre la interfaz
python run.py video.mp4 salida.mp4 --cols 160 --modo Color   # por terminal
```

## Cómo se genera el .exe en GitHub

El archivo `.github/workflows/build-exe.yml` compila el `.exe` en un servidor Windows
cada vez que haces `push` a `main`, y además **prueba que el .exe convierta un video**.

- Build normal: queda en **Actions → (ejecución) → Artifacts → ASCIIVideoStudio-windows**.
- Para publicar una versión descargable por todos, crea una etiqueta:

```bash
git tag v1.0.0
git push origin v1.0.0
```

GitHub compilará y adjuntará el `.exe` automáticamente en **Releases**.

## Compilar en tu propia PC (opcional)

Doble clic en `build_exe.bat` (necesita Python 3.10 o superior). El resultado queda en `dist\ASCIIVideoStudio.exe`.

## Consejos

- Más detalle: sube el ancho (160–240 caracteres). Tarda más y el video sale más grande.
- Video más liviano: baja los FPS a 15–20 o reduce el tamaño de letra.
- Prueba siempre primero con "Solo los primeros 5 segundos".

## Licencia

MIT. Ver `LICENSE`.
