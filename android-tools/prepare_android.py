"""Personaliza el proyecto Android que genera Capacitor: icono, nombre y version.

Uso (despues de `npx cap add android`):  python android-tools/prepare_android.py
"""
import json
import pathlib
import re
import shutil
import sys

root = pathlib.Path(__file__).resolve().parent.parent
android = root / "android"
if not android.exists():
    sys.exit("No existe la carpeta android/. Ejecuta primero: npx cap add android")

# Los iconos deben existir en el repositorio (si faltan, suele ser por un .gitignore)
required = [root / "assets" / "icon-512.png",
            root / "assets" / "android" / "values" / "ic_launcher_background.xml",
            root / "assets" / "android" / "res" / "mipmap-xxxhdpi" / "ic_launcher.png",
            root / "assets" / "android" / "res" / "mipmap-xxxhdpi" / "ic_launcher_foreground.png"]
missing = [str(p.relative_to(root)) for p in required if not p.exists()]
if missing:
    sys.exit("Faltan archivos de iconos en el repositorio: " + ", ".join(missing)
             + "\nRevisa que .gitignore no los oculte (usa /android/ y no android/) y haz git add assets.")

version = json.loads((root / "package.json").read_text(encoding="utf-8"))["version"]

# 1) Iconos (legacy, redondo y primer plano del icono adaptativo)
res_src = root / "assets" / "android" / "res"
res_dst = android / "app" / "src" / "main" / "res"
for d in res_src.glob("mipmap-*"):
    target = res_dst / d.name
    target.mkdir(parents=True, exist_ok=True)
    for f in d.glob("*.png"):
        shutil.copy2(f, target / f.name)
# el icono adaptativo de Capacitor usa un vector de primer plano: lo reemplazamos por el PNG
for xml in (res_dst / "mipmap-anydpi-v26").glob("ic_launcher*.xml"):
    xml.write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <background android:drawable="@color/ic_launcher_background"/>\n'
        '    <foreground android:drawable="@mipmap/ic_launcher_foreground"/>\n'
        '</adaptive-icon>\n', encoding="utf-8")
vals = res_dst / "values"
vals.mkdir(parents=True, exist_ok=True)
shutil.copy2(root / "assets" / "android" / "values" / "ic_launcher_background.xml",
             vals / "ic_launcher_background.xml")
for old in (res_dst / "drawable-v24").glob("ic_launcher_foreground.xml"):
    old.unlink()
for old in (res_dst / "drawable").glob("ic_launcher_background.xml"):
    old.unlink()

# 1b) Pantalla de inicio (splash) con el logo de ASVI
try:
    from PIL import Image
    logo = Image.open(root / "assets" / "icon-512.png").convert("RGBA")
    for f in res_dst.glob("drawable*/splash.png"):
        w, h = Image.open(f).size
        canvas = Image.new("RGBA", (w, h), (18, 20, 28, 255))
        side = int(min(w, h) * 0.32)
        canvas.alpha_composite(logo.resize((side, side)), ((w - side) // 2, (h - side) // 2))
        canvas.convert("RGB").save(f)
except ImportError:
    print("Pillow no esta instalado: se mantiene la pantalla de inicio por defecto")

# 2) Nombre visible
strings = vals / "strings.xml"
if strings.exists():
    t = strings.read_text(encoding="utf-8")
    t = re.sub(r"(<string name=\"app_name\">).*?(</string>)", r"\1ASVI\2", t)
    t = re.sub(r"(<string name=\"title_activity_main\">).*?(</string>)", r"\1ASVI\2", t)
    strings.write_text(t, encoding="utf-8")

# 3) Version
gradle = android / "app" / "build.gradle"
if gradle.exists():
    g = gradle.read_text(encoding="utf-8")
    code = sum(int(x) * m for x, m in zip(version.split("."), (10000, 100, 1)))
    g = re.sub(r"versionCode\s+\d+", f"versionCode {code}", g)
    g = re.sub(r'versionName\s+"[^"]*"', f'versionName "{version}"', g)
    gradle.write_text(g, encoding="utf-8")

print(f"Android preparado: icono ASVI, nombre y version {version}")