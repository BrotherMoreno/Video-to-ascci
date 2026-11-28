# ASCII Video Studio

Convierte cualquier video en un **video hecho de caracteres ASCII**, con **color** y **audio**.
Aplicación de escritorio para Windows con vista previa en vivo, lista para compilarse a `.exe` con GitHub Actions.

## Funciones

- **Vista previa en vivo**: el video se reproduce en ASCII mientras mueves los ajustes (pausa, barra para avanzar, cuadrícula y resolución de salida).
- **Selector de color completo**:
  - *Original*: usa los colores reales del video, con control de intensidad.
  - *Un color*: cualquier color con selector, código hexadecimal y muestras rápidas.
  - *Degradado*: dos colores (zonas oscuras → zonas claras).
  - *Paleta*: 12 paletas listas (Fuego, Océano, Neón, Atardecer, Hielo, Arcoíris, Bosque, Matrix, Sepia, Gris, Cereza, Cobre).
  - **Color de fondo** libre (también para fondos claros).
- Conjuntos de caracteres (o los tuyos), umbral, contraste, invertir brillo, fuente, tamaño de letra y espaciado.
- Arrastra y suelta el video sobre la ventana.
- Modo claro y oscuro. Conserva el audio. Se puede cancelar.

## Calidad de imagen

El ASCII se ve más oscuro que el video porque cada letra solo cubre entre el 3 % y el 25 % de su celda. Para compensarlo hay varios controles (los valores por defecto ya vienen ajustados):

- **Relleno de color detrás de las letras** (22 % por defecto): un fondo suave del color de cada celda. Más relleno = colores más vivos y fieles; en 0 % es ASCII puro. Si activas *Dejar ver el video detrás*, el relleno usa una versión fina de la imagen real (más detalle, pero el video se nota detrás de las letras).
- **Brillo del texto**, **intensidad del color** y **grosor de las letras**.
- **Tamaño del video** (720p, 1080p, 1440p, 4K) y **columnas** (detalle): para un sujeto pequeño sobre fondo negro, sube las columnas.
- **Suavizar el color entre letras**: evita el aspecto de bloques.
- Los colores saturados (por ejemplo un rojo puro) ya no se tratan como "oscuros" al elegir la letra.

En una prueba con un cuadro real de una flor roja, el brillo visto de lejos pasó del 8 % al 45 % del original con los valores por defecto (73 % con el relleno de imagen).

## Rapidez

- Render en paralelo (usa todos los núcleos), los cuadros idénticos se reutilizan y el video se manda al codificador ya en YUV420.
- **Usa la tarjeta de video** (NVIDIA NVENC, Intel QuickSync, AMD AMF o VideoToolbox) si tu PC la tiene; si falla, sigue solo con el procesador.
- Tres perfiles: *Rápido*, *Equilibrado* y *Calidad*. Reducir los FPS de salida o el tamaño del video también acelera.
- Con los mismos ajustes que la v1 (1280×720, sin relleno), un video de 1080p y 8 s tardó 5,3 s en vez de 12,6 s (un solo núcleo). Los valores por defecto actuales priorizan la calidad (1920×1080) y tardan más: unos 15 s en la misma prueba con un solo núcleo.

## Usar el .exe (sin instalar Python)

1. Ve a **Releases** del repositorio (o a **Actions → último build → Artifacts**).
2. Descarga `ASCIIVideoStudio.exe` y ábrelo con doble clic.
3. Si Windows muestra *"Windows protegió tu PC"*, pulsa **Más información → Ejecutar de todos modos**
   (el .exe no está firmado digitalmente).

La interfaz usa **WebView2**, que ya viene con Windows 10/11. Si tu PC no lo tiene, la app abre el navegador automáticamente.

## ¿Por qué esta interfaz y no Tkinter?

La interfaz es una página web local (HTML/CSS/JS) dentro de una ventana nativa ligera (**pywebview**). El motor sigue siendo Python.
Así se puede diseñar la UI/UX libremente con tecnologías web, sin llevar Electron ni un navegador completo (cientos de MB de RAM).

## Ejecutar desde el código

```bash
pip install -r requirements.txt
python run.py                       # abre la aplicación
python run.py video.mp4 salida.mp4 --cols 160 --modo paleta --paleta Fuego   # por terminal
python run.py --help
```

Estructura:

```
ascii_video_studio/
  engine.py   motor de conversión (render, colores, codificación)
  player.py   vista previa en vivo
  server.py   servidor local (127.0.0.1) y API
  app.py      lanzador (ventana nativa o navegador)
  cli.py      uso por terminal
  ui/index.html   interfaz (se edita como una página web normal)
```

Para trabajar solo en el diseño: `python run.py`, y edita `ui/index.html` (recarga con F5 en el navegador, o abre la URL que muestra la consola cuando no hay ventana nativa).

## Cómo se genera el .exe en GitHub

`.github/workflows/build-exe.yml` compila el `.exe` en Windows en cada `push` a `main` y **hace dos pruebas**: que la app arranca (servidor, interfaz y ventana) y que convierte un video.

- Build normal: **Actions → (ejecución) → Artifacts → ASCIIVideoStudio-windows**.
- Para publicar una versión descargable:

```bash
git tag v2.0.0
git push origin v2.0.0
```

## Compilar en tu PC (opcional)

Doble clic en `build_exe.bat` (Python 3.10 o superior). Resultado: `dist\ASCIIVideoStudio.exe`.

## Licencia y créditos

Creado por **[TU NOMBRE]** ([@[tu-usuario-de-github]](https://github.com/[tu-usuario-de-github])).

Licencia **Creative Commons Atribución-NoComercial 4.0 (CC BY-NC 4.0)**:

- ✅ Puedes usarlo, copiarlo, modificarlo y compartirlo **sin fines comerciales**.
- 🏷️ **Debes dar crédito**: menciona a [TU NOMBRE] (@[tu-usuario-de-github]), enlaza este repositorio y la licencia, e indica si hiciste cambios.
- ❌ **No se permite el uso comercial**.

Texto completo en `LICENSE`. Los componentes de terceros (OpenCV, NumPy, Pillow, imageio-ffmpeg, FFmpeg, pywebview) conservan sus propias licencias.
El video que generes con la app es tuyo; esta licencia cubre el programa, no tus videos.
