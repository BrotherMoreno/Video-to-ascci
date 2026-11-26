@echo off
REM Compila el .exe en tu propia PC con Windows (necesita Python 3.10+)
python -m venv .venv
call .venv\Scripts\activate
pip install -r requirements-build.txt
pyinstaller --noconfirm --onefile --windowed --name ASCIIVideoStudio --collect-all imageio_ffmpeg run.py
echo.
echo Listo: dist\ASCIIVideoStudio.exe
pause
