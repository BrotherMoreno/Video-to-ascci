# Cómo se construye ASVI

Todo se compila solo en GitHub Actions (`.github/workflows/build.yml`) con cada `push` a `main`.

| Resultado | Cómo se genera |
|---|---|
| `ASVI-Portable-x.y.z.exe` | PyInstaller `--onefile` en `windows-latest` |
| `ASVI-Setup-x.y.z.exe` | PyInstaller `--onedir` + Inno Setup (`installer/asvi.iss`) |
| `ASVI-android-x.y.z.apk` | Capacitor + Gradle (`assembleDebug`) en `ubuntu-latest` |

El workflow también **prueba** el resultado: arranca la app, convierte un video y una imagen, e instala y desinstala el instalador.

## Publicar una versión

1. Cambia la versión en `asvi/__init__.py` y en `package.json` (deben coincidir).
2. Haz commit y `git push`.
3. Crea la etiqueta:

```bash
git tag v3.0.0
git push origin v3.0.0
```

GitHub compilará todo y lo adjuntará en **Releases**.

## Compilar en tu PC

- **Windows**: doble clic en `build_exe.bat` (Python 3.10+). Para el instalador, abre `installer/asvi.iss` con Inno Setup 6.
- **Android**: `npm install`, `npx cap add android`, `pip install pillow`, `python android-tools/prepare_android.py`, `npx cap sync android` y luego
  `cd android && ./gradlew assembleDebug` (necesita Android SDK y Java 17).

## APK firmado (opcional)

El APK que genera el workflow está firmado con la clave de depuración: se instala sin problema, pero Google Play no lo acepta.
Para publicar en Play Store hay que crear un *keystore* propio, guardarlo en los *Secrets* del repositorio y usar `assembleRelease`.
