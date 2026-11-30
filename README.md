<p align="center"><img src="assets/icon-512.png" width="120" alt="ASVI"></p>

# ASVI

Convierte **videos e imágenes** en arte **ASCII** con color. Con vista previa en vivo, para **Windows** (instalador y portable) y **Android**.

Desarrollado por **Brother Pablo Moreno** ([@BrotherMoreno](https://github.com/BrotherMoreno)).

## Descargas

En **[Releases](https://github.com/BrotherMoreno/Video-to-ascci/releases)**:

| Archivo | Para qué |
|---|---|
| `ASVI-Setup-x.y.z.exe` | **Instalador de Windows** (acceso directo, desinstalador) |
| `ASVI-Portable-x.y.z.exe` | **Portable**: un solo archivo, no instala nada |
| `ASVI-android-x.y.z.apk` | **Android** (hay que permitir "instalar apps de origen desconocido") |

Si Windows muestra *"Windows protegió tu PC"*, pulsa **Más información → Ejecutar de todos modos** (los programas no están firmados digitalmente).

## Funciones

- **Videos e imágenes**: arrastra el archivo a la ventana. Las imágenes se guardan como PNG; los videos como MP4 con audio.
- **Vista previa en vivo** mientras ajustas (pausa, barra para avanzar, cuadrícula y resolución de salida).
- **Color**: *Original*, *Un color*, *Degradado* y *Paleta* (12 paletas), con selector, código hexadecimal y color de fondo libre.
- **Letras**: 9 conjuntos (incluido el de 70 caracteres) o los tuyos, umbral, contraste, curva de tonos, grosor y tamaño de letra.
- **Estabilidad de las letras**: en 0 las letras centellean con cada cuadro (estilo "lluvia de letras"); más alto = más calmadas.
- **Niveles de color** y **blancos más brillantes** para colores más estables y vivos.
- **Tamaño de salida** de 720p a 4K. Modo claro y oscuro.
- **Rápido**: render en paralelo, reutiliza cuadros iguales y usa la tarjeta de video (NVIDIA, Intel, AMD, Mac) si se puede.

## Por terminal

```bash
python run.py video.mp4 salida.mp4 --cols 200 --modo paleta --paleta Fuego --estabilidad 0
python run.py foto.png salida.png --cols 240
python run.py --help
```

## Desarrollo

```bash
pip install -r requirements.txt
python run.py                 # abre la aplicación de escritorio
python run.py --selftest      # comprueba servidor e interfaz
npm install && npm run check  # versión Android / web
```

```
asvi/            motor (Python), servidor local y ventana
  ui/index.html  interfaz de escritorio
web/             versión Android (motor en JavaScript + interfaz táctil)
installer/       script del instalador de Windows (Inno Setup)
android-tools/   personaliza el proyecto Android (icono, nombre, versión)
assets/          icono en png, ico y para Android
```

Más detalles de los builds en [`docs/CONSTRUIR.md`](docs/CONSTRUIR.md).

## Licencia y colaboración

**CC BY-NC-ND 4.0** ([texto completo](LICENSE)): puedes usarlo y compartirlo **sin cambios**, **sin fines comerciales** y **dando crédito**
al autor. No se permiten versiones modificadas ni uso comercial sin permiso.

El código es público para verlo y aprender, pero **solo el autor decide qué cambios se aceptan**. Si quieres colaborar:
abre un Issue y lee [`CONTRIBUTING.md`](CONTRIBUTING.md).

Créditos en [`NOTICE.md`](NOTICE.md).
