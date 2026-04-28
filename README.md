# Quick Clicker

A small Windows-friendly mouse auto clicker with a desktop UI.

## Features

- Start and stop clicking from the window.
- Toggle clicking with a global hotkey, default `F6`.
- Set the click interval in milliseconds.
- Choose left, right, or middle mouse button.

## Run on Windows

```bat
py -3 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python quick_clicker.py
```

## Build a Windows exe

Run:

```bat
build_windows.bat
```

The generated file will be:

```text
dist\QuickClicker.exe
```

## Build from a Mac

PyInstaller should build Windows executables on Windows, not directly on macOS.
This repository includes a GitHub Actions workflow that uses a Windows runner.

1. Push this repository to GitHub.
2. Open the repository's **Actions** tab.
3. Run **Build Windows exe**.
4. Download the `QuickClicker-windows` artifact.

## Notes

- Use a reasonable interval. Extremely small values can make the computer hard to control.
- If a game or app blocks simulated input, try running Quick Clicker as administrator.
