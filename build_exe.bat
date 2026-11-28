@echo off
REM Compila el .exe en tu propia PC con Windows (necesita Python 3.10 o superior)
python -m venv .venv
call .venv\Scripts\activate
pip install -r requirements-build.txt
pyinstaller --noconfirm --onefile --windowed --name ASCIIVideoStudio --collect-all imageio_ffmpeg --collect-all webview --collect-all pythonnet --collect-all clr_loader --add-data "ascii_video_studio/ui;ascii_video_studio/ui" --exclude-module tkinter run.py
echo.
echo Listo: dist\ASCIIVideoStudio.exe
pause
