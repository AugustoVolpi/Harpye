# Harpye

**Less RAM. More Speed. Maximum Privacy. Absolute Simplicity.**

Harpye is a lightweight, privacy-focused desktop web browser for Windows, built on the Chromium engine through Qt (PyQt6 + QtWebEngine). Google is the default search engine.

*Harpye é um navegador leve e focado em privacidade, baseado em Chromium (QtWebEngine). O Google é o buscador padrão.*

## Features

- Tabs with site icons, session restore, reopen closed tab, bookmarks, history, download manager, private windows
- Find in page, zoom, HTML fullscreen, local PDF viewer
- Tracker and ad-domain blocking, third-party cookie blocking, HTTPS-first navigation, Global Privacy Control header
- WebRTC IP-leak protection, no telemetry, no sync, no crash reporting
- Permission prompts (deny by default), warnings for risky downloads, Mark-of-the-Web on downloaded files
- Optional clearing of cookies, cache and history on exit
- Tab freezing and discarding to keep memory use low
- Settings panel with Econômico, Equilibrado, Imersivo and Personalizado modes. Imersivo enables the frameless translucent glass interface, floating controls, live backdrop and advanced refraction effects on supported Windows systems; it uses more GPU resources and requires restarting the browser after changing profiles. Colors, transparency, typography, GPU options and privacy controls remain adjustable.
- Optional *Liquid Glass* interface: frameless window with floating, auto-hiding tab and address bars
- Animated New Tab wallpaper: smooth CSS liquid gradients/orbs, selectable color and preset, or custom image/GIF/MP4/WebM. Custom media loops silently and pauses when minimized or when a normal webpage is selected.

## Run from source

Requires Python 3.10+ on Windows. Runtime dependencies are installed from `requirements.txt`. Windows backdrop composition uses the native DWM and SetWindowCompositionAttribute APIs through Python's standard-library `ctypes`, so no additional Win32 wrapper package is required.

```
pip install -r requirements.txt
python harpye.py
```

`python harpye.py --bench` prints the time from launch to the first loaded page.

## Build the installer

Run `build.bat`. It creates a virtual environment, builds `dist\Harpye\Harpye.exe` with PyInstaller and, if [Inno Setup](https://jrsoftware.org/isinfo.php) is available (it is installed through `winget` when missing), `installer\Harpye-Setup.exe`.

## Keyboard shortcuts

| Shortcut | Action | Shortcut | Action |
|---|---|---|---|
| Ctrl+T | New tab | Ctrl+F | Find in page |
| Ctrl+W | Close tab | Ctrl+= / Ctrl+- / Ctrl+0 | Zoom in / out / reset |
| Ctrl+Shift+T | Reopen closed tab | F11 | Fullscreen |
| Ctrl+L | Address bar | Ctrl+D | Bookmark page |
| Ctrl+R | Reload | Ctrl+B / Ctrl+H / Ctrl+J | Bookmarks / History / Downloads |
| Alt+Left / Alt+Right | Back / Forward | Ctrl+Shift+N | Private window |
| Ctrl+, | Settings | Ctrl+Shift+Del | Clear browsing data |

## Privacy and security notes

- Web content runs in Chromium's sandboxed renderer processes.
- Your data stays on your computer, in `%USERPROFILE%\.harpye`. History and bookmarks are stored unencrypted; history can be turned off in Settings.
- The browser engine is only as current as the installed `PyQt6-WebEngine`. Rebuild with the latest release regularly.
- Not included: Safe Browsing-style phishing/malware lists, a password manager, extensions, account sync.
- The installer is not code-signed, so Windows SmartScreen may warn on first run.

## Built with

[Qt](https://www.qt.io/) / [QtWebEngine](https://doc.qt.io/qt-6/qtwebengine-index.html) (Chromium), [PyQt6](https://www.riverbankcomputing.com/software/pyqt/), [PyInstaller](https://pyinstaller.org/), [Inno Setup](https://jrsoftware.org/isinfo.php).

## License

GNU General Public License v3.0 or later (required by PyQt6's open-source license). See `LICENSE`.

Copyright (C) 2026 Augusto Volpi
