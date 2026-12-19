@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python 3.10+ is required: https://www.python.org/downloads/ ^(tick "Add python.exe to PATH"^)
  pause
  exit /b 1
)
python -m venv .venv
if errorlevel 1 goto fail
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto fail
python -m pip check
if errorlevel 1 goto fail
python make_icon.py
if errorlevel 1 goto fail
rem onedir (not onefile): onefile unpacks to a temp folder on every launch and would slow startup
pyinstaller --noconfirm --clean --windowed --name Harpye --icon harpye.ico --collect-all qframelesswindow --collect-all win32com --hidden-import win32comext.shell.shellcon --hidden-import win32print --hidden-import win32gui --hidden-import win32api --hidden-import win32con harpye.py
if errorlevel 1 goto fail
echo.
echo Portable app: dist\Harpye\Harpye.exe
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" winget install -e --id JRSoftware.InnoSetup --silent --accept-package-agreements --accept-source-agreements
if not exist "%ISCC%" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" goto noinno
"%ISCC%" harpye.iss
if errorlevel 1 goto fail
echo.
echo Installer: installer\Harpye-Setup.exe
pause
exit /b 0
:noinno
echo Inno Setup not found. Install it from https://jrsoftware.org/isdl.php and run build.bat again to get the installer.
pause
exit /b 0
:fail
echo Build failed - see the messages above.
pause
exit /b 1
