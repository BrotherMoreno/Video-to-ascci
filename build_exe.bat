@echo off
REM Compila ASVI en tu propia PC con Windows (necesita Python 3.10 o superior)
python -m venv .venv
call .venv\Scripts\activate
pip install -r requirements-build.txt
set COMMON=--noconfirm --windowed --icon assets\icon.ico --collect-all imageio_ffmpeg --collect-all webview --collect-all pythonnet --collect-all clr_loader --add-data "asvi/ui;asvi/ui" --exclude-module tkinter
pyinstaller %COMMON% --onefile --name ASVI-Portable run.py
pyinstaller %COMMON% --onedir --name ASVI run.py
echo.
echo Portable:    dist\ASVI-Portable.exe
echo Carpeta app: dist\ASVI\   (para el instalador: abre installer\asvi.iss con Inno Setup)
pause
