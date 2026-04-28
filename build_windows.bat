@echo off
setlocal

if not exist .venv (
    py -3 -m venv .venv
)

call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install pyinstaller==6.20.0
python -m PyInstaller --noconsole --onefile --name QuickClicker quick_clicker.py

echo.
echo Build finished. The executable is at dist\QuickClicker.exe
pause
