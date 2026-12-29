@echo off
setlocal
py -3.12 -m pip install --upgrade pip
py -3.12 -m pip install -r requirements.txt pyinstaller
py -3.12 -m PyInstaller --noconfirm --clean --windowed --name PCModdingToolkit --collect-all PIL --hidden-import=keyboard --hidden-import=PIL.ImageGrab pctoolkit\\app.py
echo.
echo Build finished. EXE: dist\\PCModdingToolkit\\PCModdingToolkit.exe
pause
