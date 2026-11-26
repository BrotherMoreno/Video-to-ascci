# ASCII Video Studio

Convierte cualquier video en un **video hecho de caracteres ASCII**, con **color** y **audio**.
Interfaz de escritorio para Windows, lista para compilarse a `.exe` con GitHub Actions.

## Funciones

- **Vista previa en vivo**: el video se reproduce en ASCII mientras mueves los ajustes (pausa, barra para avanzar y estadísticas de frames, grid y resolución).
- Modo oscuro y modo claro.
- Umbral, caracteres personalizados, fuente, tamaño de letra y espaciado horizontal/vertical.
- Modos de color: **Color real**, escala de grises, verde Matrix, ámbar retro y cian neón y azul suave.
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

## Licencia y créditos

Creado por **[TU NOMBRE]** ([@[tu-usuario-de-github]](https://github.com/[tu-usuario-de-github])).

Licencia **Creative Commons Atribución-NoComercial 4.0 (CC BY-NC 4.0)**:

- ✅ Puedes usarlo, copiarlo, modificarlo y compartirlo **sin fines comerciales**.
- 🏷️ **Debes dar crédito**: menciona a [TU NOMBRE] (@[tu-usuario-de-github]), enlaza este repositorio y la licencia, e indica si hiciste cambios.
- ❌ **No se permite el uso comercial** (venderlo, incluirlo en un producto o servicio de pago, etc.).

Texto completo en `LICENSE`. Los componentes de terceros (OpenCV, NumPy, Pillow, imageio-ffmpeg y FFmpeg) conservan sus propias licencias.
El video que tú generes con la app es tuyo; esta licencia cubre el programa, no tus videos.
