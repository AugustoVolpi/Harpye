#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Augusto Volpi
"""Harpye - a lean, privacy-focused web browser built on QtWebEngine.

Usage: python harpye.py [--bench]
"""
__version__ = "1.3.2"
__author__ = "Augusto Volpi"
import os, sys, re, json, time, shutil, sqlite3, html
from pathlib import Path
from urllib.parse import quote_plus

T0, BENCH = time.perf_counter(), "--bench" in sys.argv
HOME = Path.home() / ".harpye"
HOME.mkdir(mode=0o700, exist_ok=True)
DL = Path.home() / "Downloads"
# Chromium flags: no background services, no sync/telemetry, WebRTC can't leak local IPs.
try: _u = json.loads((HOME / "cfg.json").read_text()).get("ui", {}); GPU, GPUF = _u.get("gpu", True) is True, _u.get("gpu_force", False) is True
except Exception: GPU, GPUF = True, False
for _k in ("QTWEBENGINE_DISABLE_SANDBOX", "QTWEBENGINE_REMOTE_DEBUGGING"): os.environ.pop(_k, None)   # never inherit a weakened sandbox
os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = " ".join([
    "--disable-background-networking", "--disable-sync",
    "--disable-breakpad", "--disable-component-update", "--disable-domain-reliability", "--no-pings",
    "--disable-features=Translate,MediaRouter,OptimizationHints,CalculateNativeWinOcclusion",
    "--force-webrtc-ip-handling-policy=default_public_interface_only"]
    + (["--enable-gpu-rasterization"] + (["--ignore-gpu-blocklist"] if GPUF else []) if GPU else ["--disable-gpu"]))

from PyQt6.QtCore import Qt, QUrl, QTimer, QByteArray, QPropertyAnimation, QSize, QRect, QEvent
from PyQt6.QtGui import QAction, QIcon, QPixmap, QPainter, QKeySequence, QShortcut, QDesktopServices, QColor, QFont, QFontDatabase, QCursor, QRegion
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (QApplication, QMainWindow, QToolBar, QLineEdit, QTabWidget, QToolButton, QMenu, QLabel,
                             QMessageBox, QDialog, QVBoxLayout, QListWidget, QListWidgetItem, QProgressBar, QWidget, QSizeGrip, QFormLayout, QComboBox,
                             QCheckBox, QSlider, QSpinBox, QFontComboBox, QPushButton, QColorDialog, QFileDialog,
                             QHBoxLayout, QGraphicsOpacityEffect, QGroupBox, QScrollArea, QFrame, QSizePolicy)
from PyQt6.QtWebEngineCore import (QWebEngineProfile, QWebEnginePage, QWebEngineSettings,
                                   QWebEngineUrlRequestInterceptor, QWebEngineUrlRequestInfo)
from PyQt6.QtWebEngineWidgets import QWebEngineView
from harpye_glass import Chrome, GlassCanvas, apply_windows_backdrop, remove_windows_backdrop

LOGO = ('<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg" fill="#8b7bff">'
        '<path d="M31 54 8 12l17 9 6 16z"/><path d="M33 54 56 12l-17 9-6 16z"/>'
        '<path d="M28 50 14 26l11 6z" opacity=".45"/><path d="M36 50 50 26l-11 6z" opacity=".45"/>'
        '<circle cx="32" cy="17" r="4"/></svg>')
NT = """html{height:100%;background:linear-gradient(rgba(@BGR@,@NTA@),rgba(@BGR@,@NTA@)),@BGL@;color:@FG@;font:16px "@FONT@",system-ui,sans-serif}body{margin:0;height:100%;display:grid;place-items:center}
form{width:min(580px,88vw);text-align:center}svg{width:76px}h1{font-weight:300;letter-spacing:.4em;margin:.3em 0 1em;text-indent:.4em}
input{width:100%;box-sizing:border-box;padding:15px 24px;border-radius:30px;color:inherit;font:inherit;outline:0;background:rgba(@W@,.07);border:1px solid rgba(@W@,.16)}input:focus{border-color:@A@}"""
NT1 = """form{animation:up .7s cubic-bezier(.2,.8,.2,1) both}svg{filter:drop-shadow(0 6px 22px rgba(@AR@,.5))}
input{backdrop-filter:blur(18px);box-shadow:inset 0 1px 0 rgba(@W@,.12),0 14px 40px rgba(0,0,0,.3);transition:border-color .25s,box-shadow .25s,background .25s}
input:focus{background:rgba(@W@,.1);box-shadow:inset 0 1px 0 rgba(@W@,.16),0 0 0 4px rgba(@AR@,.22),0 14px 40px rgba(0,0,0,.3)}
@keyframes up{from{opacity:0;transform:translateY(14px)}}@media(prefers-reduced-motion:reduce){*{animation:none!important}}"""
NT2 = """.au{position:fixed;inset:-25%;z-index:-1;filter:blur(70px);background:radial-gradient(40% 40% at 30% 40%,rgba(@AR@,.45),transparent),radial-gradient(35% 35% at 70% 60%,rgba(120,200,255,.25),transparent);animation:dr 16s ease-in-out infinite alternate}@keyframes dr{to{transform:translate(5%,4%) rotate(8deg) scale(1.12)}}"""
QSS = """QMainWindow,QDialog,QStatusBar,QTabBar,QTabWidget::pane{background:@BG@;color:@FG@;border:0}
QLabel,QCheckBox{color:@FG@}
QToolBar{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 rgba(@W@,@G1@),stop:1 rgba(@W@,@G2@));border:0;border-bottom:1px solid rgba(@W@,@GH@);padding:@PAD@px 8px;spacing:6px}
QToolBar QToolButton{min-width:34px;max-width:34px;min-height:30px;font-size:17px}
QLineEdit,QComboBox,QSpinBox{background:rgba(@W@,@G@);border:1px solid rgba(@W@,@GH@);border-radius:@R@px;padding:6px 12px;color:@FG@;selection-background-color:@A@}
QLineEdit:focus{background:rgba(@W@,@GH@);border:1px solid @A@}QLineEdit[bad="true"]{border:1px solid #e5484d}
QComboBox QAbstractItemView{background:rgba(@W@,196);color:@FG@;selection-background-color:@A@;border:1px solid rgba(@W@,@GH@);border-radius:@R2@px}
QPushButton{background:rgba(@W@,@G@);border:1px solid rgba(@W@,@GH@);border-radius:@R2@px;padding:6px 14px;color:@FG@}QPushButton:hover{background:rgba(@W@,@GH@)}
QToolButton{border:0;border-radius:@R2@px;padding:2px 8px;color:@FG@;font-size:16px}QToolButton:hover{background:rgba(@W@,@GH@)}QToolButton::menu-indicator{image:none;width:0}
QTabBar::tab{background:rgba(@W@,@G@);border:1px solid rgba(@W@,@GH@);color:@FG@;border-radius:@R2@px;padding:6px 14px;margin:@PAD@px 3px;min-width:90px;max-width:200px}
QTabBar::tab:hover{background:rgba(@W@,@GH@)}
QTabBar::tab:selected{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 rgba(@AR@,100),stop:1 rgba(@AR@,40));border:1px solid rgba(@AR@,150)}
QProgressBar{border:0;background:transparent;min-height:2px;max-height:2px}QProgressBar::chunk{background:@A@}
QMenu{background:rgba(@W@,188);color:@FG@;border:1px solid rgba(@W@,@GH@);border-radius:@R2@px;padding:6px}QMenu::item{padding:7px 22px;border-radius:@R2@px}QMenu::item:selected{background:rgba(@AR@,90)}
QListWidget{background:@BG@;color:@FG@;border:0}
QSlider::groove:horizontal{height:4px;background:rgba(@W@,50);border-radius:2px}QSlider::sub-page:horizontal{background:@A@;border-radius:2px}QSlider::handle:horizontal{background:@A@;width:14px;margin:-6px 0;border-radius:7px}
QCheckBox::indicator{width:16px;height:16px;border-radius:5px;border:1px solid rgba(@W@,120);background:rgba(@W@,@G@)}QCheckBox::indicator:checked{background:@A@;border-color:@A@}\nQGroupBox{border:1px solid rgba(@W@,@GH@);border-radius:@R@px;margin-top:10px;padding:12px 10px 10px;color:@FG@;font-weight:600}QGroupBox::title{subcontrol-origin:margin;left:12px;padding:0 6px}\nQTabWidget::pane{border:1px solid rgba(@W@,@GH@);border-radius:@R@px}QScrollArea{background:transparent}"""
# Built-in tracker/ad blocklist; add more domains (one per line) to ~/.harpye/blocklist.txt
BLOCK = set("""doubleclick.net googlesyndication.com googleadservices.com google-analytics.com googletagmanager.com
googletagservices.com adservice.google.com connect.facebook.net scorecardresearch.com quantserve.com adnxs.com criteo.com
taboola.com outbrain.com hotjar.com mixpanel.com segment.io amplitude.com fullstory.com mouseflow.com rubiconproject.com
pubmatic.com openx.net adsrvr.org bat.bing.com ads.twitter.com analytics.tiktok.com ads.linkedin.com""".split())
if (HOME / "blocklist.txt").exists():
    BLOCK |= set((HOME / "blocklist.txt").read_text().split())
DLS = []
UP, wins = set(), []          # hosts we upgraded to HTTPS; open windows

cfg = {"exit": ["cache"], "session": [], "pending": []}
try: cfg.update(json.loads((HOME / "cfg.json").read_text()))
except Exception: pass
def save(): (HOME / "cfg.json").write_text(json.dumps(cfg))

THEMES = {"dark": ("#0f1115", "#e7e9ee"), "amoled": ("#000000", "#ffffff"), "light": ("#f4f5f8", "#1a1c22")}
# Profiles tune both presentation and real resource-management settings.
# Values are starting points; every option remains editable in Settings.
PRESETS = {
    "lite": dict(glass=12, glass_alpha=8, newtab_alpha=28, radius=12, fade=False, mica=False, newtab=0, compact=True,
                 freeze=20, discard=3, cache=128, gpu=True, gpu_force=False,
                 liquid=False, liquid_live=False, liquid_refract=False, liquid_acrylic=False),
    "balanced": dict(glass=22, glass_alpha=8, newtab_alpha=20, radius=16, fade=True, mica=False, newtab=1, compact=False,
                     freeze=30, discard=5, cache=256, gpu=True, gpu_force=False,
                     liquid=False, liquid_live=False, liquid_refract=False, liquid_acrylic=False),
    "max": dict(glass=48, glass_alpha=8, newtab_alpha=12, radius=24, fade=True, mica=False, newtab=2, compact=False,
                freeze=60, discard=10, cache=512, gpu=True, gpu_force=False,
                liquid=True, liquid_live=True, liquid_refract=True, liquid_acrylic=True)
}
UI = dict(preset="lite", theme="dark", accent="#8b7bff", bg="#0f1115", fg="#e7e9ee", font="Segoe UI", fsize=10, logo=True,
          bgimg="", wallpaper_enabled=True, wallpaper_preset="aurora", wallpaper_color="#8b7bff", wallpaper_file="", block=True, nocookie3=True, liquid_auto=True, savehist=True, language="pt-BR", **PRESETS["lite"])
UI0 = dict(UI)
UI.update({k: v for k, v in (cfg.get("ui") if isinstance(cfg.get("ui"), dict) else {}).items() if k in UI0})

def _sane():                       # cfg.json is untrusted input: validate everything that reaches CSS / HTML / paths
    for k in ("accent", "bg", "fg"):
        if not (isinstance(UI[k], str) and re.fullmatch(r"#[0-9a-fA-F]{6}", UI[k])): UI[k] = UI0[k]
    if not (isinstance(UI["font"], str) and re.fullmatch(r"[\w .\-]{1,40}", UI["font"])): UI["font"] = UI0["font"]
    for k, lo, hi in (("glass", 0, 60), ("glass_alpha", 8, 25), ("newtab_alpha", 0, 85), ("radius", 2, 24), ("fsize", 8, 20), ("freeze", 5, 600), ("discard", 0, 240), ("cache", 0, 4096), ("newtab", 0, 2)):
        if not (type(UI[k]) is int and lo <= UI[k] <= hi): UI[k] = UI0[k]
    for k in UI0:
        if isinstance(UI0[k], bool) and not isinstance(UI[k], bool): UI[k] = UI0[k]
    if UI["preset"] not in ("lite", "balanced", "max", "custom"): UI["preset"] = "lite"
    if UI["theme"] not in ("dark", "amoled", "light", "custom"): UI["theme"] = "dark"
    if UI["language"] not in ("pt-BR", "en"): UI["language"] = "pt-BR"
    if UI["language"] not in ("pt-BR", "en"): UI["language"] = "pt-BR"
    p = UI["bgimg"]
    if p and not (isinstance(p, str) and p.lower().endswith((".png", ".jpg", ".jpeg", ".webp")) and "'" not in p and os.path.isfile(p)): UI["bgimg"] = ""
    if UI["wallpaper_preset"] not in ("aurora", "liquid", "nebula"): UI["wallpaper_preset"] = "aurora"
    if not (isinstance(UI["wallpaper_color"], str) and re.fullmatch(r"#[0-9a-fA-F]{6}", UI["wallpaper_color"])): UI["wallpaper_color"] = UI0["wallpaper_color"]
    p = UI["wallpaper_file"]
    if p and not (isinstance(p, str) and p.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp4", ".webm")) and os.path.isfile(p)): UI["wallpaper_file"] = ""
_sane()

def tx(pt, en):
    """Translate visible browser chrome and dialogs using the active UI language."""
    return en if UI["language"] == "en" else pt

ACTION_PT = {
    "New tab": "Nova aba", "Private window": "Janela privativa",
    "Bookmark page": "Adicionar aos favoritos", "Bookmarks": "Favoritos",
    "History": "Histórico", "Settings": "Configurações",
    "Developer mode": "Modo desenvolvedor",
    "Clear browsing data now": "Limpar dados de navegação",
    "Reset site permissions": "Redefinir permissões dos sites",
}

def localized_action_text(source):
    base, sep, shortcut = source.partition("\t")
    return tx(ACTION_PT.get(base, base), base) + (sep + shortcut if sep else "")

def sub(t):                       # fill @TOKENS@ in the stylesheet / new-tab CSS from the current settings
    c, a, g = QColor(UI["bg"]), QColor(UI["accent"]), UI["glass"]
    d = {"@BG@": UI["bg"], "@FG@": UI["fg"], "@A@": UI["accent"], "@AR@": f"{a.red()},{a.green()},{a.blue()}",
         "@W@": "0,0,0" if c.lightness() > 140 else "255,255,255", "@BGR@": f"{c.red()},{c.green()},{c.blue()}", "@NTA@": UI["newtab_alpha"]/100, "@FONT@": UI["font"], "@G@": g, "@G1@": g + 6,
         "@G2@": max(2, g - 8), "@GH@": g + 10, "@R@": UI["radius"], "@R2@": max(3, UI["radius"] - 4),
         "@PAD@": 3 if UI["compact"] else 6}
    for k, v in d.items(): t = t.replace(k, str(v))
    return t

def newtab():
    fx, L = UI["newtab"], []
    if UI["bgimg"]: L.append(f"url('{QUrl.fromLocalFile(UI['bgimg']).toString()}') center/cover fixed")
    if fx == 1: L.append("radial-gradient(640px 420px at 50% 40%,rgba(@AR@,.24),transparent 70%)")
    # Transparent New Tab content lets the wallpaper sit beneath the Liquid Glass chrome.
    wallpaper = ""
    wallpaper_rgb = QColor(UI["wallpaper_color"])
    wallpaper_color = f"{wallpaper_rgb.red()},{wallpaper_rgb.green()},{wallpaper_rgb.blue()}"
    if UI["wallpaper_enabled"]:
        media = UI["wallpaper_file"]
        if media and os.path.isfile(media):
            media_url = html.escape(QUrl.fromLocalFile(media).toString(QUrl.ComponentFormattingOption.FullyEncoded), quote=True)
            ext = Path(media).suffix.lower()
            if ext in (".mp4", ".webm"):
                wallpaper = f'<div class="wallpaper media" data-kind="video:{media_url}" style="--wpr:{wallpaper_color}"><video autoplay muted loop playsinline preload="metadata" src="{media_url}"></video></div>'
            else:
                wallpaper = f'<div class="wallpaper media" data-kind="image:{media_url}" style="--wpr:{wallpaper_color}"><img src="{media_url}" alt=""></div>'
        else:
            preset = UI["wallpaper_preset"]
            wallpaper = f'<div class="wallpaper {preset}" data-kind="preset:{preset}" style="--wpr:{wallpaper_color}" aria-hidden="true"><i></i><i></i><i></i></div>'
    wp_css = """
body{background:transparent;position:relative;isolation:isolate}
form{position:relative;z-index:2;animation:none!important}
.wallpaper{position:fixed;z-index:0;inset:0;overflow:hidden;pointer-events:none;contain:paint;background-color:transparent;background-repeat:no-repeat;background-size:cover}
.wallpaper.aurora{background-image:radial-gradient(ellipse at 18% 18%,rgba(var(--wpr,139,123,255),.40),transparent 48%),radial-gradient(ellipse at 82% 72%,rgba(68,150,255,.22),transparent 50%),linear-gradient(145deg,#080d1a 0%,#101329 48%,#080b15 100%)}
.wallpaper.liquid{background-image:radial-gradient(ellipse at 22% 26%,rgba(var(--wpr,139,123,255),.46),transparent 45%),radial-gradient(ellipse at 76% 68%,rgba(74,188,255,.24),transparent 48%),radial-gradient(ellipse at 54% 8%,rgba(190,130,255,.18),transparent 42%),linear-gradient(145deg,#090d1a,#11142a 55%,#090b16)}
.wallpaper.nebula{background-image:radial-gradient(ellipse at 50% 110%,rgba(var(--wpr,139,123,255),.28),transparent 62%),radial-gradient(ellipse at 24% 24%,rgba(68,130,255,.16),transparent 52%),linear-gradient(150deg,#070a14,#111226 60%,#080a13)}
/* Static gradient layers avoid large filtered transform surfaces that flicker on some Windows GPUs. */
.wallpaper i{display:none!important}
.wallpaper.media img,.wallpaper.media video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:.88}
.wallpaper.media:after{content:"";position:absolute;inset:0;background:linear-gradient(135deg,rgba(5,8,18,.20),rgba(5,8,18,.06))}
.wallpaper.paused video{visibility:visible}
.au{display:none!important;animation:none!important;transform:none!important}
@media(prefers-reduced-motion:reduce){.wallpaper video{display:none}}
"""
    css = (NT + (NT1 if fx else "") + (NT2 if fx == 2 else "") + wp_css).replace("@BGL@", ",".join(L + ["transparent"]))
    head = (LOGO + "<h1>HARPYE</h1>") if UI["logo"] else ""
    mode = "light" if QColor(UI["bg"]).lightness() > 140 else "dark"
    script = """<script>
function setWallpaperActive(on){
 const w=document.querySelector('.wallpaper');if(!w)return;
 w.dataset.active=on?'1':'0';
 const active=!!on&&!document.hidden;
 w.classList.toggle('paused',!active);
 const v=w.querySelector('video');
 if(v){if(active){v.play().catch(()=>{});}else{v.pause();}}
}
function updateWallpaper(cfg){
 let w=document.querySelector('.wallpaper');
 if(!cfg.enabled){if(w)w.remove();return;}
 if(!w){w=document.createElement('div');w.className='wallpaper';w.setAttribute('aria-hidden','true');document.body.insertBefore(w,document.body.firstChild);}
 const kind=cfg.file?(cfg.video?'video:':'image:')+cfg.file:'preset:'+(cfg.preset||'aurora');
 if(w.dataset.kind!==kind){
  w.replaceChildren();
  if(cfg.file){
   if(cfg.video){const v=document.createElement('video');v.autoplay=true;v.muted=true;v.loop=true;v.playsInline=true;v.preload='metadata';v.src=cfg.file;w.appendChild(v);}
   else{const img=document.createElement('img');img.alt='';img.src=cfg.file;w.appendChild(img);}
  }else{for(let i=0;i<3;i++)w.appendChild(document.createElement('i'));}
  w.dataset.kind=kind;
 }
 w.className='wallpaper '+(cfg.file?'media':(cfg.preset||'aurora'));
 w.style.setProperty('--wpr',cfg.color||'139,123,255');
 setWallpaperActive(w.dataset.active==='1');
}
document.addEventListener('visibilitychange',()=>{const w=document.querySelector('.wallpaper');if(w)setWallpaperActive(w.dataset.active==='1');});
</script>"""
    return (f"<title>{tx('Nova aba', 'New tab')}</title><meta name=viewport content='width=device-width'><meta name=color-scheme content={mode}>"
            "<style>" + sub(css) + "</style>" + wallpaper + ("<div class=au></div>" if fx == 2 else "")
            + "<form action='https://www.google.com/search'>" + head
            + f"<input name=q placeholder='{'Search Google' if UI['language']=='en' else 'Pesquisar no Google'}' autofocus autocomplete=off></form>" + script)

def apply_ui():
    app = QApplication.instance()
    # Reject stale/nonexistent font families from cfg.json (e.g. the generic "System" alias).
    available_fonts = {name.casefold() for name in QFontDatabase.families()}
    requested_font = UI.get("font", "Segoe UI")
    if requested_font.casefold() not in available_fonts:
        requested_font = "Segoe UI" if "segoe ui" in available_fonts else app.font().family()
        UI["font"] = requested_font
        print(f"[Harpye] Requested font was unavailable; using {requested_font!r}.", file=sys.stderr)
    app.setFont(QFont(requested_font, UI["fsize"]))
    app.setStyleSheet(sub(QSS))
    for w in wins:
        if getattr(w, "glassy", False):
            acrylic(w)
        else:
            mica(w, UI["mica"])
        # Re-translate already-created widgets/actions immediately when the language changes.
        if hasattr(w, "bar"):
            w.bar.setPlaceholderText(tx("Pesquisar no Google ou digitar URL", "Search Google or type a URL"))
        if hasattr(w, "find"):
            w.find.setPlaceholderText(tx("Localizar na página", "Find in page"))
        w.setWindowTitle("Harpye" + (f" - {tx('Privativa', 'Private')}" if getattr(w, "private", False) else ""))
        for action in w.findChildren(QAction):
            source = action.property("harpye_source_text")
            if source:
                action.setText(localized_action_text(str(source)))
        exit_menu = getattr(w, "clear_exit_menu", None)
        if exit_menu:
            exit_menu.menuAction().setText(tx("Limpar ao sair", "Clear on exit"))
            for action in exit_menu.actions():
                pt = action.property("harpye_pt_text")
                en = action.property("harpye_en_text")
                if pt is not None and en is not None:
                    action.setText(tx(str(pt), str(en)))
        if hasattr(w, "tabs"):
            for index in range(w.tabs.count()):
                view = w.tabs.widget(index)
                if view and not view.title():
                    w.tabs.setTabText(index, tx("Nova aba", "New tab"))
    cfg["ui"] = UI

DB = sqlite3.connect(HOME / "harpye.db")
DB.execute("CREATE TABLE IF NOT EXISTS history(url TEXT, title TEXT, ts REAL)")
DB.execute("CREATE TABLE IF NOT EXISTS bookmarks(url TEXT UNIQUE, title TEXT, ts REAL)")

def apply_pending():          # runs at launch and after exit: wipes data the user chose to clear on close
    for k in cfg["pending"]:
        if k == "cookies": shutil.rmtree(HOME / "data", ignore_errors=True)
        elif k == "cache": shutil.rmtree(HOME / "cache", ignore_errors=True)
        elif k == "history": DB.execute("DELETE FROM history"); DB.commit()
    cfg["pending"] = []; save()

def local(h): return h == "localhost" or h.endswith(".local") or re.fullmatch(r"[\d.]+", h) is not None
def blocked(h):
    p = h.split("."); return any(".".join(p[i:]) in BLOCK for i in range(len(p) - 1))
def to_url(t):
    t = t.strip()
    if re.match(r"(?i)(https?|file)://", t): return QUrl(t)
    if t.lower() in ("chrome://gpu", "chrome://version"): return QUrl(t)       # no other chrome:// pages
    if " " not in t and re.fullmatch(r"(localhost|[\d.]+)(:\d+)?(/.*)?", t): return QUrl("http://" + t)
    if " " not in t and "." in t.split("/")[0]: return QUrl("https://" + t)       # HTTPS-first
    return QUrl("https://www.google.com/search?q=" + quote_plus(t))              # Google by default

class Shield(QWebEngineUrlRequestInterceptor):
    def interceptRequest(self, i):
        u = i.requestUrl(); h = u.host()
        if h.endswith(".googlevideo.com"): return          # never touch video segments
        if UI["block"] and blocked(h) and i.firstPartyUrl().host() != h: return i.block(True)
        if u.scheme() == "http" and not local(h) and h not in OKHTTP \
                and i.resourceType() == QWebEngineUrlRequestInfo.ResourceType.ResourceTypeMainFrame:
            UP.add(h); u.setScheme("https"); return i.redirect(u)
        i.setHttpHeader(b"Sec-GPC", b"1"); i.setHttpHeader(b"DNT", b"1")
OKHTTP = set()

def make_profile(private, parent):
    p = QWebEngineProfile(parent) if private else QWebEngineProfile("harpye", parent)   # no-name = in-memory
    if not private:
        p.setPersistentStoragePath(str(HOME / "data")); p.setCachePath(str(HOME / "cache"))
        p.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.AllowPersistentCookies)
        p.setHttpCacheMaximumSize(UI["cache"] << 20)
    p._shield = Shield(p); p.setUrlRequestInterceptor(p._shield)
    p.cookieStore().setCookieFilter(lambda r: not (UI["nocookie3"] and r.thirdParty))                       # no third-party cookies
    s, A = p.settings(), QWebEngineSettings.WebAttribute
    s.setAttribute(A.PluginsEnabled, False); s.setAttribute(A.ScrollAnimatorEnabled, False)
    s.setAttribute(A.WebRTCPublicInterfacesOnly, True); s.setAttribute(A.FullScreenSupportEnabled, True)
    if private: s.setAttribute(A.WebGLEnabled, False)                                 # fingerprint surface
    p.setSpellCheckEnabled(False)
    return p

def mica(w, on=False):
    """Optional native Mica for the standard framed window; failures are logged by the Win32 layer."""
    if sys.platform != "win32" or getattr(w, "glassy", False) or not on:
        return False
    return apply_windows_backdrop(
        int(w.winId()), QColor(UI["bg"]).lightness() < 140, window=w, backdrop="main"
    )

def acrylic(w):
    """Apply a real system backdrop to the frameless browser; Acrylic or Mica is user-selectable."""
    mode = "transient" if UI.get("liquid_acrylic", True) else "main"
    return apply_windows_backdrop(
        int(w.winId()), QColor(UI["bg"]).lightness() < 140, window=w, backdrop=mode
    )


class GlassMenu(QMenu):
    """Acrylic-backed native popup menu; keeps Qt's normal hit-testing and keyboard behavior."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def showEvent(self, event):
        super().showEvent(event)
        if sys.platform == "win32":
            QTimer.singleShot(0, lambda: apply_windows_backdrop(
                int(self.winId()), QColor(UI["bg"]).lightness() < 140,
                window=self, backdrop="transient"
            ))


class GlassDragBar(QFrame):
    """Small native-move handle for frameless translucent dialogs."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("GlassDialogTitleBar")
        self.setFixedHeight(44)
        self.setCursor(Qt.CursorShape.SizeAllCursor)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            handle = self.window().windowHandle()
            if handle is not None:
                handle.startSystemMove()
                event.accept()
                return
        super().mousePressEvent(event)


class GlassDialog(QDialog):
    """Frameless translucent dialog with a DWM backdrop, drag handle and resize grip."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("GlassDialog")
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        dark = QColor(UI["bg"]).lightness() < 140
        bg = "rgba(12,14,20,48)" if dark else "rgba(245,247,252,48)"
        self.setStyleSheet(
            "QDialog#GlassDialog{background:" + bg +
            ";border:1px solid rgba(255,255,255,48);border-radius:20px;color:" +
            QColor(UI["fg"]).name() + ";}"
        )

        self._root_layout = QVBoxLayout(self)
        self._root_layout.setContentsMargins(1, 1, 1, 1)
        self._root_layout.setSpacing(0)

        self._title_bar = GlassDragBar(self)
        self._title_bar.setStyleSheet(
            "QFrame#GlassDialogTitleBar{background:rgba(255,255,255,12);"
            "border-bottom:1px solid rgba(255,255,255,32);"
            "border-top-left-radius:19px;border-top-right-radius:19px;}"
        )
        title_layout = QHBoxLayout(self._title_bar)
        title_layout.setContentsMargins(16, 0, 8, 0)
        title_layout.setSpacing(8)
        self._title_label = QLabel(self.windowTitle(), self._title_bar)
        self._title_label.setObjectName("GlassDialogTitle")
        self._title_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._title_label.setStyleSheet(
            "QLabel#GlassDialogTitle{background:transparent;color:" +
            QColor(UI["fg"]).name() + ";font-size:14px;font-weight:600;}"
        )
        title_layout.addWidget(self._title_label, 1)
        self._close_button = QToolButton(self._title_bar)
        self._close_button.setObjectName("GlassDialogClose")
        self._close_button.setText("×")
        self._close_button.setToolTip(tx("Fechar", "Close"))
        self._close_button.setFixedSize(32, 30)
        self._close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._close_button.setStyleSheet(
            "QToolButton#GlassDialogClose{background:rgba(255,255,255,14);"
            "border:1px solid rgba(255,255,255,32);border-radius:11px;"
            "color:" + QColor(UI["fg"]).name() + ";font-size:18px;}"
            "QToolButton#GlassDialogClose:hover{background:rgba(229,72,77,185);color:white;}"
        )
        self._close_button.clicked.connect(self.reject)
        title_layout.addWidget(self._close_button)
        self._root_layout.addWidget(self._title_bar)

        self._content = QWidget(self)
        self._content.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.content_layout = QVBoxLayout(self._content)
        self.content_layout.setContentsMargins(16, 12, 16, 12)
        self.content_layout.setSpacing(10)
        self._root_layout.addWidget(self._content, 1)

        grip_row = QHBoxLayout()
        grip_row.setContentsMargins(0, 0, 4, 2)
        grip_row.addStretch(1)
        self._size_grip = QSizeGrip(self)
        self._size_grip.setFixedSize(14, 14)
        grip_row.addWidget(self._size_grip)
        self._root_layout.addLayout(grip_row)

    def setWindowTitle(self, title):
        super().setWindowTitle(title)
        label = getattr(self, "_title_label", None)
        if label is not None:
            label.setText(title)

    def showEvent(self, event):
        super().showEvent(event)
        if sys.platform == "win32":
            ok = apply_windows_backdrop(
                int(self.winId()), QColor(UI["bg"]).lightness() < 140,
                window=self, backdrop="transient"
            )
            if not ok:
                print("[Harpye] Native dialog backdrop unavailable; see ~/.harpye/glass.log.", file=sys.stderr)


SENS = re.compile(r"[?&#;](access_token|id_token|token|code|key|apikey|api_key|secret|password|passwd|pwd|session|sid|auth|sig|signature|otp|reset)=", re.I)
def sensitive(u): return bool(SENS.search(u))          # such URLs are never saved to history / session
DANGER = (".exe", ".msi", ".bat", ".cmd", ".com", ".scr", ".pif", ".ps1", ".psm1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh", ".hta", ".lnk",
          ".jar", ".reg", ".dll", ".sys", ".cpl", ".msc", ".appx", ".msix", ".iso", ".img", ".vhd", ".chm", ".scf", ".url", ".docm", ".xlsm",
          ".pptm", ".apk", ".dmg", ".pkg", ".sh", ".py")
def motw(path, src):               # Windows "Mark of the Web": SmartScreen / Office Protected View treat the file as downloaded
    if sys.platform == "win32":
        try:
            with open(path + ":Zone.Identifier", "w") as f: f.write(f"[ZoneTransfer]\r\nZoneId=3\r\nHostUrl={src}\r\n")
        except OSError: pass
def engine_text():
    try:
        import datetime
        from PyQt6.QtWebEngineCore import qWebEngineChromiumVersion
        v = qWebEngineChromiumVersion(); d = datetime.date(2022, 3, 29) + datetime.timedelta(days=31.4 * (int(v.split(".")[0]) - 100))
        return (f"Motor: Chromium {v} (lançado por volta de {d:%m/%Y}). Um navegador só é seguro com o motor atualizado: "
                "refaça o build com o PyQt6-WebEngine mais novo a cada 1-2 meses.")
    except Exception: return "Motor: versão desconhecida."

class SafePage(QWebEnginePage):
    """Every web tab: external-app protocols are never launched and certificate errors are always refused."""
    WEB = {"http", "https", "about", "blob", "data", "file", "chrome", "chrome-error", "view-source", "qrc", "javascript"}
    def __init__(s, prof, parent):
        super().__init__(prof, parent); s.certificateError.connect(lambda e: e.rejectCertificate())
    def acceptNavigationRequest(s, url, kind, main):
        sc = url.scheme()
        if sc in s.WEB: return True
        if sc in ("mailto", "tel") and main:
            Y, N = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
            if QMessageBox.question(QApplication.activeWindow(), "Harpye", tx(f"Abrir este link {sc}: em outro aplicativo?\n{url.toString()[:200]}", f"Open this {sc}: link in another app?\n{url.toString()[:200]}"), Y | N, N) == Y:
                QDesktopServices.openUrl(url)
        return False                                  # ms-msdt:, search-ms:, custom app protocols... are dropped

class View(QWebEngineView):
    def __init__(s, win):
        super().__init__(); s.win, s.away = win, None
        s.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        s.setStyleSheet("background:transparent;border:0")
        s.setPage(SafePage(win.prof, s))
        s.page().setBackgroundColor(QColor(Qt.GlobalColor.transparent))
    def createWindow(s, _): return s.win.tab("about:blank")

class Win(QMainWindow):
    def __init__(s, private=False):
        super().__init__(); s.private = private
        s.glassy = bool(UI["liquid"]) and not os.environ.get("HARPYE_NOGLASS")     # HARPYE_NOGLASS=1 = emergency off
        if s.glassy:
            s.setWindowFlag(Qt.WindowType.FramelessWindowHint)
            s.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
            s.setStyleSheet("QMainWindow{background:transparent;border:0}")
        s.setWindowTitle("Harpye" + (f" - {tx('Privativa', 'Private')}" if private else "")); s.setWindowIcon(ICON); s.resize(1100, 760)
        s.prof = make_profile(private, s); s.prof.downloadRequested.connect(s.download)
        s.tabs = QTabWidget(documentMode=True, tabsClosable=True, movable=True)
        s.tabs.setElideMode(Qt.TextElideMode.ElideRight); s.tabs.setIconSize(QSize(16, 16))
        s.prog = QProgressBar(textVisible=False, maximum=100); s.closed = []; s.busy_perm = False
        c = QWidget()
        if s.glassy:
            c.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
            c.setStyleSheet("background:transparent;border:0")
            s.tabs.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
            s.tabs.setStyleSheet("QTabWidget::pane{background:transparent;border:0}")
        cl = QVBoxLayout(c); cl.setContentsMargins(0, 0, 0, 0); cl.setSpacing(0)
        cl.addWidget(s.prog); cl.addWidget(s.tabs); s.setCentralWidget(c)
        plus = QToolButton(text="+"); plus.clicked.connect(lambda: s.tab()); s.tabs.setCornerWidget(plus, Qt.Corner.TopLeftCorner)
        s.tabs.tabBar().setExpanding(False); s.tabs.tabBar().setDrawBase(False)
        s.tabs.tabCloseRequested.connect(s.close_tab); s.tabs.currentChanged.connect(s.switched)
        s.tabs.tabBar().tabMoved.connect(lambda *_: QTimer.singleShot(0, s.sync_glass_z_order) if s.glassy else None)
        tb = s.tb = QToolBar(); tb.setMovable(False); tb.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu); s.addToolBar(tb)
        for g, f in (("←", lambda: s.cur().back()), ("→", lambda: s.cur().forward()),
                     ("⟳", lambda: s.cur().reload())): tb.addAction(s.act(g, f))
        s.bar = QLineEdit(placeholderText=tx("Pesquisar no Google ou digitar URL", "Search Google or type a URL"))
        s.bar.returnPressed.connect(lambda: s.cur().load(to_url(s.bar.text()))); tb.addWidget(s.bar)
        m, b = GlassMenu(s), QToolButton(); b.setText("⋯"); b.setMenu(m)
        b.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup); tb.addWidget(b)
        keys = [("New tab", "Ctrl+T", lambda: s.tab()), ("Private window", "Ctrl+Shift+N", s.private_win),
                ("Bookmark page", "Ctrl+D", s.bookmark), ("Bookmarks", "Ctrl+B", lambda: s.listing("bookmarks")),
                ("History", "Ctrl+H", lambda: s.listing("history")),
                ("Downloads", "Ctrl+J", s.downloads),
                ("Settings", "Ctrl+,", s.open_settings), ("Developer mode", "Ctrl+Shift+F12", s.open_dev), ("Clear browsing data now", "Ctrl+Shift+Del", s.wipe),
                (None, "Ctrl+W", lambda: s.close_tab(s.tabs.currentIndex())),
                (None, "Ctrl+L", s.focus_bar),
                (None, "Ctrl+R", lambda: s.cur().reload()), (None, "Alt+Left", lambda: s.cur().back()),
                (None, "Alt+Right", lambda: s.cur().forward()),
                (None, "Ctrl+F", lambda: (s.find.show(), s.find.setFocus(), s.find.selectAll())),
                (None, "Ctrl+=", lambda: s.zoom(.1)), (None, "Ctrl++", lambda: s.zoom(.1)),
                (None, "Ctrl+-", lambda: s.zoom(-.1)), (None, "Ctrl+0", lambda: s.zoom(0)),
                (None, "Ctrl+Shift+T", lambda: s.closed and s.tab(s.closed.pop())),
                (None, "F11", lambda: s.showNormal() if s.isFullScreen() else s.showFullScreen())]
        for n, k, f in keys:
            QShortcut(QKeySequence(k), s, activated=f)
            if n: m.addAction(s.act(f"{n}\t{k}", f))
        m.addSeparator()
        m.addAction(s.act("Reset site permissions", lambda: [p.reset() for p in s.prof.listAllPermissions()]))
        sub = GlassMenu(m); sub.setTitle(tx("Limpar ao sair", "Clear on exit")); m.addMenu(sub)
        s.clear_exit_menu = sub
        for k, pt_label, en_label in (("cookies", "Cookies e dados dos sites", "Cookies & site data"), ("cache", "Cache", "Cache"), ("history", "Histórico", "History")):
            a = sub.addAction(tx(pt_label, en_label))
            a.setProperty("harpye_pt_text", pt_label); a.setProperty("harpye_en_text", en_label)
            a.setCheckable(True); a.setChecked(k in cfg["exit"])
            a.toggled.connect(lambda on, k=k: (cfg.update(exit=sorted(set(cfg["exit"]) ^ {k})), save()))
        s.find = QLineEdit(placeholderText=tx("Localizar na página", "Find in page")); s.find.hide(); s.statusBar().addPermanentWidget(s.find)
        s.find.textChanged.connect(lambda x: s.cur().findText(x)); s.find.returnPressed.connect(lambda: s.cur().findText(s.find.text()))
        esc = QShortcut(QKeySequence("Esc"), s.find, activated=lambda: (s.find.hide(), s.cur().findText(""), s.cur().setFocus()))
        esc.setContext(Qt.ShortcutContext.WidgetShortcut)
        t = QTimer(s); t.timeout.connect(s.sweep); t.start(15000)
        s.menu = m
        if s.glassy:                                 # layer 2: replace the Qt bars with the floating HTML glass chrome
            s.tb.hide(); s.prog.hide(); s.tabs.tabBar().hide(); s.tabs.cornerWidget(Qt.Corner.TopLeftCorner).hide()
            s.glass_canvas = GlassCanvas(c); s.glass_canvas.setGeometry(c.rect())
            s.glass_canvas.set_theme(QColor(UI["bg"]).lightness() < 140); s.glass_canvas.raise_()
            s.glass = Chrome(s); c = s.centralWidget(); s.statusBar().hide()          # no black strip at the bottom
            top = Qt.WidgetAttribute.WA_AlwaysStackOnTop
            s.find.setParent(c); s.find.setFixedWidth(240); s.find.setAttribute(top)
            s.toast = QLabel(c); s.toast.setAttribute(top); s.toast.hide()
            s.toast.setStyleSheet("background:rgba(20,22,30,215);color:#fff;border:1px solid rgba(255,255,255,60);border-radius:14px;padding:8px 16px")
            s.toast_t = QTimer(s); s.toast_t.setSingleShot(True); s.toast_t.timeout.connect(s.toast.hide)
            s.grip = QSizeGrip(c); s.grip.resize(16, 16); s.grip.setAttribute(top)       # resize handle (frameless window)   # freeze idle tabs, discard long-idle ones

    def act(s, text, f):
        a = QAction(localized_action_text(text), s)
        a.setProperty("harpye_source_text", text)
        a.triggered.connect(f)
        return a
    def cur(s): return s.tabs.currentWidget()

    def sync_glass_z_order(s):
        """Keep the paint-only glass between the tab stack and interactive WebEngine chrome."""
        if not s.glassy: return
        c = s.centralWidget()
        canvas = getattr(s, "glass_canvas", None)
        glass = getattr(s, "glass", None)
        if canvas:
            canvas.setGeometry(c.rect())
            canvas.raise_()
        if glass:
            glass.setGeometry(0, 0, c.width(), glass.cur_h)
            glass.raise_()
        for name in ("find", "toast", "grip"):
            widget = getattr(s, name, None)
            if widget and widget.isVisible(): widget.raise_()

    def showEvent(s, event):
        super().showEvent(event)
        if s.glassy: QTimer.singleShot(0, s.sync_glass_z_order)

    def resizeEvent(s, event):
        super().resizeEvent(event)
        if s.glassy: QTimer.singleShot(0, s.sync_glass_z_order)

    def changeEvent(s, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            QTimer.singleShot(0, s.sync_wallpaper)

    def sync_wallpaper(s):
        active = not s.isMinimized()
        current = s.tabs.currentWidget() if hasattr(s, "tabs") else None
        for i in range(s.tabs.count()):
            view = s.tabs.widget(i)
            if getattr(view, "_harpye_newtab", False):
                view.page().runJavaScript("setWallpaperActive(" + ("true" if active and view is current else "false") + ")")

    def refresh_newtabs(s):
        color = QColor(UI["wallpaper_color"])
        media = UI["wallpaper_file"] if UI["wallpaper_enabled"] and UI["wallpaper_file"] and os.path.isfile(UI["wallpaper_file"]) else ""
        ext = Path(media).suffix.lower() if media else ""
        state = {
            "enabled": bool(UI["wallpaper_enabled"]),
            "preset": UI["wallpaper_preset"],
            "color": f"{color.red()},{color.green()},{color.blue()}",
            "file": QUrl.fromLocalFile(media).toString(QUrl.ComponentFormattingOption.FullyEncoded) if media else "",
            "video": ext in (".mp4", ".webm")
        }
        js = "if(typeof updateWallpaper==='function')updateWallpaper(" + json.dumps(state, ensure_ascii=True) + ")"
        for i in range(s.tabs.count()):
            view = s.tabs.widget(i)
            if getattr(view, "_harpye_newtab", False):
                view.page().runJavaScript(js)
        QTimer.singleShot(120, s.sync_wallpaper)

    def tab(s, url=None):
        v = View(s); v._harpye_newtab = url is None; i = s.tabs.addTab(v, "Nova aba" if UI["language"] == "pt-BR" else "New tab"); s.tabs.setCurrentIndex(i)
        v.page().permissionRequested.connect(s.perm)
        def title(t): i = s.tabs.indexOf(v); s.tabs.setTabText(i, t or tx("Nova aba", "New tab")); s.tabs.setTabToolTip(i, t)
        v.titleChanged.connect(title); v.page().fullScreenRequested.connect(s.fs)
        s.tabs.setTabIcon(i, ICON)   # site favicon when available, Harpye logo otherwise
        v.iconChanged.connect(lambda ic: s.tabs.setTabIcon(s.tabs.indexOf(v), ic if not ic.isNull() else ICON))
        v.loadProgress.connect(lambda p: v is s.cur() and s.prog.setValue(0 if p >= 100 else p))
        v.urlChanged.connect(lambda u: v is s.cur() and s.show_url(u))
        v.loadFinished.connect(lambda ok: (s.loaded(v, ok), s.sync_wallpaper()))
        if url: v.load(QUrl(url))
        else:
            v.page().setBackgroundColor(QColor(0, 0, 0, 0))
            v.setHtml(newtab(), QUrl.fromLocalFile(UI["bgimg"] or UI["wallpaper_file"]) if (UI["bgimg"] or UI["wallpaper_file"]) else QUrl()); v.setFocus()
        if s.glassy: QTimer.singleShot(0, s.sync_glass_z_order)
        QTimer.singleShot(0, s.sync_wallpaper)
        return v

    def show_url(s, u):
        current = s.cur()
        if current and u.toString() not in ("", "about:blank"):
            current._harpye_newtab = False
        s.bar.setText((u.toString() if u.host().isascii() else u.toString(QUrl.ComponentFormattingOption.FullyEncoded))   # IDN lookalikes show as xn--
                       if u.scheme() in ("http", "https", "file", "chrome") else "")
        s.bar.setProperty("bad", u.scheme() == "http"); s.bar.style().unpolish(s.bar); s.bar.style().polish(s.bar)  # red = unencrypted
    def zoom(s, d):
        v = s.cur(); v.setZoomFactor(1.0 if d == 0 else max(.25, min(5, v.zoomFactor() + d)))
    def fs(s, r):                                   # HTML fullscreen (YouTube etc.)
        r.accept(); on = r.toggleOn(); s.tb.setVisible(not on and not s.glassy); s.tabs.tabBar().setVisible(not on and not s.glassy)
        if s.glassy: s.glass.setVisible(not on)
        s.showFullScreen() if on else s.showNormal()
        if on: s.say(tx("Tela cheia — pressione Esc para sair", "Fullscreen — press Esc to exit"), 4000)        # lets you spot fake-browser fullscreen pages
    def close_tab(s, i):
        v = s.tabs.widget(i); u = v.url().toString(); s.tabs.removeTab(i); v.deleteLater()
        if u.startswith("http"): s.closed.append(u)
        if s.glassy: QTimer.singleShot(0, s.sync_glass_z_order)
        if not s.tabs.count(): s.close()
    def switched(s, i):
        v, now = s.tabs.widget(i), time.time()
        for k in range(s.tabs.count()):
            w = s.tabs.widget(k); w.away = None if w is v else (w.away or now)
        if v: v.page().setLifecycleState(QWebEnginePage.LifecycleState.Active); s.show_url(v.url()); s.prog.setValue(0)
        s.sync_wallpaper()
        if s.glassy: QTimer.singleShot(0, s.sync_glass_z_order)
    def sweep(s):
        now, L = time.time(), QWebEnginePage.LifecycleState
        for i in range(s.tabs.count()):
            v = s.tabs.widget(i)
            if v.away and not v.page().recentlyAudible():
                d = now - v.away
                if UI["discard"] and d > UI["discard"] * 60: v.page().setLifecycleState(L.Discarded)
                elif d > UI["freeze"]: v.page().setLifecycleState(L.Frozen)

    def loaded(s, v, ok):
        global BENCH
        if BENCH: print(f"startup -> first page: {(time.perf_counter() - T0) * 1000:.0f} ms"); BENCH = False
        u = v.url()
        if not ok and u.scheme() == "https" and u.host() in UP and QMessageBox.question(
                s, "Harpye", tx(f"{u.host()} não oferece suporte a HTTPS.\nContinuar sem criptografia?", f"{u.host()} doesn't support HTTPS.\nContinue over unencrypted HTTP?"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No
        ) == QMessageBox.StandardButton.Yes:
            OKHTTP.add(u.host()); u.setScheme("http"); return v.load(u)
        if ok and not s.private and UI["savehist"] and u.scheme() in ("http", "https") and not sensitive(u.toString()):
            DB.execute("INSERT INTO history VALUES(?,?,?)", (u.toString(), v.title(), time.time())); DB.commit()

    def perm(s, p):                                   # default answer is NO; only the visible tab may ask, one prompt at a time
        v = s.cur()
        if s.busy_perm or v is None or p.origin().host() != v.url().host(): return p.deny()
        s.busy_perm = True; Y, N = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
        ok = QMessageBox.question(s, tx("Permissão", "Permission"), tx(f"{p.origin().host()} solicitou a permissão: {p.permissionType().name}\nPermitir?", f"{p.origin().host()} wants permission: {p.permissionType().name}\nAllow?"), Y | N, N) == Y
        s.busy_perm = False
        p.grant() if ok else p.deny()

    def download(s, d):
        n = d.downloadFileName(); Y, N = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
        if n.lower().endswith(DANGER) and QMessageBox.warning(s, "Harpye", tx(f"'{n}' pode executar código no computador.\nMantenha-o somente se você confiar totalmente em {d.url().host()}.\n\nDeseja baixar mesmo assim?", f"'{n}' can run code on your computer.\nOnly keep it if you fully trust {d.url().host()}.\n\nDownload anyway?"), Y | N, N) != Y:
            return d.cancel()
        d.setDownloadDirectory(str(DL)); d.accept(); DLS.append(d)
        def prog():
            t, r = d.totalBytes(), d.receivedBytes()
            s.say(f"↓ {n}  " + (f"{100 * r // t}%" if t > 0 else f"{r >> 10} KB"))
        d.receivedBytesChanged.connect(prog)
        def done():
            if d.state().name != "DownloadCompleted": return
            s.say(f"✓ {tx('Salvo', 'Saved')} {n}", 6000); motw(str(Path(d.downloadDirectory()) / d.downloadFileName()), d.url().toString())
        d.isFinishedChanged.connect(done)

    def say(s, text, ms=3000):                       # status-bar message, or a floating toast in glass mode
        if not s.glassy: return s.statusBar().showMessage(text, ms)
        s.toast.setText(text); s.toast.adjustSize(); c = s.centralWidget()
        s.toast.move((c.width() - s.toast.width()) // 2, c.height() - s.toast.height() - 24); s.toast.show(); s.toast_t.start(ms or 3000)
    def glass_auto(s): return UI["liquid_auto"]
    def glass_refract(s): return UI["liquid_refract"]
    def glass_live(s): return UI["liquid_live"]
    def glass_alpha(s): return UI["glass_alpha"] / 100
    def glass_language(s): return UI["language"]
    def focus_bar(s):
        if s.glassy: s.glass.setFocus(); s.glass.page().runJavaScript("show(8000);A.focus();A.select()")
        else: s.bar.setFocus(); s.bar.selectAll()
    def glass_cmd(s, c, a):                          # commands coming from the HTML chrome
        v = s.cur()
        if c == "new": s.tab()
        elif c == "sel": s.tabs.setCurrentIndex(int(a))
        elif c == "close": s.close_tab(int(a))
        elif c == "back": v.back()
        elif c == "fwd": v.forward()
        elif c == "reload": v.reload()
        elif c == "go": v.load(to_url(a)); v.setFocus()
        elif c == "menu": s.menu.exec(QCursor.pos())
        elif c == "min": s.showMinimized()
        elif c == "max": s.showNormal() if s.isMaximized() else s.showMaximized()
        elif c == "x": s.close()
        elif c == "drag": s.windowHandle().startSystemMove()
        elif c == "panels":                         # paint-only geometry; does not change the WebEngine input region
            if getattr(s, "glass_canvas", None):
                panels = [QRect(*map(int, q.split(","))) for q in a.split(";") if q]
                s.glass_canvas.set_theme(QColor(UI["bg"]).lightness() < 140)
                s.glass_canvas.set_panels(panels if s.glass.cur_h > 8 else [])
        elif c == "mask":                            # only visible chrome and the reveal strip catch clicks
            r = QRegion()
            max_bottom = 8
            for q in a.split(";"):
                if q:
                    x, y, w, h = map(int, q.split(","))
                    if w > 0 and h > 0:
                        r = r.united(QRegion(x, y, w, h))
                        max_bottom = max(max_bottom, y + h)
            g = s.glass
            # Keep enough WebEngine height for the permanent tab row and the reveal strip.
            g.cur_h = max(8, min(g.H, max_bottom))
            g.place()
            g.setMask(r)
            g.sig = None


    def open_dev(s):
        from harpye_dev import open_dev; open_dev(s)        # loaded only when used

    def open_settings(s): Settings(s).exec()

    def fade(s):
        if not UI["fade"]: return        # fades only the toolbar, and removes the effect afterwards (no lasting cost)
        e = QGraphicsOpacityEffect(s.tb); s.tb.setGraphicsEffect(e)
        s.anim = QPropertyAnimation(e, b"opacity", s); s.anim.setDuration(400); s.anim.setStartValue(0.0); s.anim.setEndValue(1.0)
        s.anim.finished.connect(lambda: s.tb.setGraphicsEffect(None)); s.anim.start()

    def downloads(s):
        d = GlassDialog(s); d.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose); d.setWindowTitle("Downloads"); d.resize(520, 360)
        l = QListWidget(); d.content_layout.addWidget(l)
        def fill():
            l.clear()
            for x in reversed(DLS):
                t, r = x.totalBytes(), x.receivedBytes()
                st = f"✓ {tx('Concluído', 'Done')}" if x.isFinished() else (f"{100 * r // t}%" if t > 0 else f"{r >> 10} KB")
                i = QListWidgetItem(f"{x.downloadFileName()}    {st}")
                i.setData(Qt.ItemDataRole.UserRole, str(Path(x.downloadDirectory()) / x.downloadFileName())); l.addItem(i)
        t = QTimer(d); t.timeout.connect(fill); t.start(500); fill()
        l.itemActivated.connect(lambda i: QDesktopServices.openUrl(QUrl.fromLocalFile(i.data(Qt.ItemDataRole.UserRole))))
        d.show()

    def bookmark(s):
        v, u = s.cur(), s.cur().url().toString()
        if DB.execute("DELETE FROM bookmarks WHERE url=?", (u,)).rowcount: m = tx("Favorito removido", "Bookmark removed")
        else: DB.execute("INSERT INTO bookmarks VALUES(?,?,?)", (u, v.title(), time.time())); m = tx("Adicionado aos favoritos", "Bookmarked")
        DB.commit(); s.say(m, 2500)

    def listing(s, kind):                       # kind is only ever "history" or "bookmarks"
        d = GlassDialog(s); d.setWindowTitle(tx("Histórico", "History") if kind == "history" else tx("Favoritos", "Bookmarks")); d.resize(560, 480); v = d.content_layout
        f, l = QLineEdit(placeholderText=tx("Filtrar", "Filter")), QListWidget(); v.addWidget(f); v.addWidget(l)
        def fill():
            l.clear(); q = f"%{f.text()}%"
            for u, t in DB.execute(f"SELECT url,title FROM {kind} WHERE url LIKE ? OR title LIKE ? "
                                   "ORDER BY ts DESC LIMIT 300", (q, q)):
                i = QListWidgetItem(f"{t or u}\n{u}"); i.setData(Qt.ItemDataRole.UserRole, u); l.addItem(i)
        f.textChanged.connect(fill); fill()
        l.itemActivated.connect(lambda i: (s.tab(i.data(Qt.ItemDataRole.UserRole)), d.close()))
        d.show()

    def wipe(s):
        if QMessageBox.question(s, "Harpye", tx("Limpar cookies, cache e histórico?", "Clear cookies, cache and history?")) != QMessageBox.StandardButton.Yes: return
        s.prof.cookieStore().deleteAllCookies(); s.prof.clearHttpCache()
        DB.execute("DELETE FROM history"); DB.commit(); s.say(tx("Dados apagados", "Cleared"), 3000)

    def private_win(s):
        w = Win(True); wins.append(w); w.tab(); w.show()
        if w.glassy: acrylic(w)
        else: mica(w, UI["mica"])

    def closeEvent(s, e):
        if not s.private:
            cfg["session"] = [u for u in (s.tabs.widget(i).url().toString() for i in range(s.tabs.count()))
                              if u.startswith("http") and not sensitive(u)]
            cfg["pending"] = list(cfg["exit"]); save()
        if s in wins: wins.remove(s)
        e.accept()

class _SettingsWheelMixin:
    """Route wheel gestures to the settings page, never to a value control."""
    def wheelEvent(self, event):
        area = self.parentWidget()
        while area is not None and not isinstance(area, QScrollArea):
            area = area.parentWidget()
        if area is None:
            super().wheelEvent(event)
            return
        delta = event.pixelDelta().y()
        if not delta:
            steps = event.angleDelta().y() / 120.0
            delta = int(steps * max(24, area.verticalScrollBar().singleStep() * 3))
        bar = area.verticalScrollBar()
        bar.setValue(bar.value() - delta)
        event.accept()


class ScrollSafeComboBox(_SettingsWheelMixin, QComboBox):
    pass


class ScrollSafeFontComboBox(_SettingsWheelMixin, QFontComboBox):
    pass


class ScrollSafeSpinBox(_SettingsWheelMixin, QSpinBox):
    pass


class ScrollSafeSlider(_SettingsWheelMixin, QSlider):
    pass


class Settings(GlassDialog):
    PK = set(PRESETS["lite"])

    def __init__(s, win):
        super().__init__(win)
        s.setObjectName("SettingsDialog")
        s.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        s.setWindowTitle(s.tr("Configurações do Harpye", "Harpye Settings"))
        screen = s.screen() or QApplication.primaryScreen()
        available = screen.availableGeometry() if screen else QRect(0, 0, 1280, 800)
        max_w, max_h = max(300, available.width() - 32), max(280, available.height() - 32)
        s.setMinimumSize(min(520, max_w), min(360, max_h))
        s.resize(min(760, max_w), min(720, max_h))
        settings_qss = sub(sub(QSS) + """
            QDialog#SettingsDialog { background: #000000; color: #f3f5fb; border: 1px solid #252525; border-radius: 22px; }
            QDialog#SettingsDialog QWidget { color: #f3f5fb; background: #050505; }
            QDialog#SettingsDialog QTabWidget,
            QDialog#SettingsDialog QTabWidget::pane,
            QDialog#SettingsDialog QTabWidget > QWidget,
            QDialog#SettingsDialog QScrollArea,
            QDialog#SettingsDialog QScrollArea > QWidget,
            QDialog#SettingsDialog QScrollArea QWidget#qt_scrollarea_viewport,
            QDialog#SettingsDialog QWidget#qt_scrollarea_content,
            QDialog#SettingsDialog QGroupBox { background: #050505; color: #f3f5fb; border-color: #202020; }
            QDialog#SettingsDialog QLabel { color: #e8ebf4; background: transparent; }
            QDialog#SettingsDialog QGroupBox { border: 1px solid #202020; border-radius: 15px; margin-top: 12px; padding: 14px 10px 10px; }
            QDialog#SettingsDialog QGroupBox::title { subcontrol-origin: margin; left: 14px; padding: 0 7px; }
            QDialog#SettingsDialog QTabWidget::pane { border: 1px solid #202020; border-radius: 15px; }
            QDialog#SettingsDialog QTabBar::tab { min-width: 0; padding: 8px 13px; border-radius: 10px; background: #0a0a0a; color: #e8ebf4; border: 1px solid #202020; }
            QDialog#SettingsDialog QTabBar::tab:selected { background: #171717; color: #ffffff; border-color: #555555; }
            QDialog#SettingsDialog QLineEdit,
            QDialog#SettingsDialog QComboBox,
            QDialog#SettingsDialog QSpinBox,
            QDialog#SettingsDialog QFontComboBox { min-height: 22px; background: #0a0a0a; color: #f3f5fb; border: 1px solid #292929; border-radius: 10px; padding: 6px 10px; }
            QDialog#SettingsDialog QComboBox QAbstractItemView { background: #050505; color: #f3f5fb; selection-background-color: #222222; }
            QDialog#SettingsDialog QPushButton { min-height: 24px; background: #0a0a0a; color: #f3f5fb; border: 1px solid #292929; border-radius: 11px; padding: 7px 14px; }
            QDialog#SettingsDialog QPushButton:hover { background: #181818; border-color: #555555; }
            QDialog#SettingsDialog QScrollArea,
            QDialog#SettingsDialog QScrollArea > QWidget > QWidget { background: #050505; border: 0; }
            QDialog#SettingsDialog QScrollBar:vertical { width: 8px; background: #050505; margin: 4px 1px; }
            QDialog#SettingsDialog QScrollBar::handle:vertical { background: #454545; border-radius: 4px; min-height: 24px; }
            QDialog#SettingsDialog QScrollBar:horizontal { height: 0; }
            QDialog#SettingsDialog QSizeGrip { background: transparent; }
        """)
        s.setStyleSheet(settings_qss)
        s._content.setStyleSheet("background:#050505;color:#f3f5fb;border:0")
        s._title_bar.setStyleSheet("QFrame#GlassDialogTitleBar{background:#000000;border-bottom:1px solid #202020;border-top-left-radius:19px;border-top-right-radius:19px}")
        s._close_button.setStyleSheet("QToolButton#GlassDialogClose{background:#0a0a0a;color:#f3f5fb;border:1px solid #303030;border-radius:10px;font-size:18px}QToolButton#GlassDialogClose:hover{background:#242424;color:#ffffff}")
        s.ctl = {}

        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        tabs.setUsesScrollButtons(True)
        tabs.setMinimumWidth(0)
        tabs.tabBar().setExpanding(False)
        lay = s.content_layout
        lay.setContentsMargins(18, 18, 18, 14)
        lay.setSpacing(12)
        lay.addWidget(tabs)

        def tr(pt, en): return en if UI["language"] == "en" else pt
        s.tr = tr
        def page(name, intro):
            root = QWidget()
            root.setMinimumWidth(0)
            root.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
            outer = QVBoxLayout(root)
            outer.setContentsMargins(8, 8, 8, 8)
            outer.setSpacing(8)
            note = QLabel(intro)
            note.setWordWrap(True)
            note.setMinimumWidth(0)
            note.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            note.setStyleSheet("color:rgba(128,128,128,220);padding:2px 2px 8px 2px")
            outer.addWidget(note)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
            scroll.setMinimumWidth(0)
            scroll.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
            scroll.setViewportMargins(0, 0, 0, 0)
            content = QWidget()
            content.setMinimumWidth(0)
            content.setMinimumHeight(0)
            content.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            stack = QVBoxLayout(content)
            stack.setContentsMargins(2, 2, 2, 4)
            stack.setSpacing(10)
            scroll.setWidget(content)
            outer.addWidget(scroll, 1)
            tabs.addTab(root, name)
            return stack

        def section(stack, title):
            group = QGroupBox(title)
            group.setMinimumWidth(0)
            group.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            form = QFormLayout(group)
            form.setContentsMargins(12, 16, 12, 12)
            form.setHorizontalSpacing(12)
            form.setVerticalSpacing(10)
            # Put each descriptive label above its control: no squeezed first column or clipped first letters.
            form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
            form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
            form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            form.setFormAlignment(Qt.AlignmentFlag.AlignTop)
            stack.addWidget(group)
            return form

        a = page(tr("Aparência","Appearance"), tr("Deixe o navegador com a sua cara. As mudanças visuais são aplicadas na hora.","Make the browser yours. Visual changes apply immediately."))
        p = page(tr("Desempenho","Performance"), tr("Escolha como o Harpye distribui memória, cache e recursos entre as abas.","Control memory, cache and tab resources."))
        v = page(tr("Privacidade","Privacy"), tr("Controles simples para reduzir rastreamento e decidir quais dados ficam no computador.","Reduce tracking and choose what data stays on this computer."))

        ap = section(a, tr("Modo de uso","Usage mode"))
        C = s.add
        C(ap, tr("Perfil","Profile"), "preset", "combo", [
            (tr("Econômico", "Economy"), "lite"),
            (tr("Equilibrado", "Balanced"), "balanced"),
            (tr("Imersivo", "Immersive"), "max"),
            (tr("Personalizado", "Custom"), "custom")
        ])
        s.profile_note = QLabel()
        s.profile_note.setWordWrap(True)
        s.profile_note.setStyleSheet("color:rgba(128,128,128,230);padding:4px 2px 2px 2px")
        ap.addRow("", s.profile_note)

        ac = section(a, tr("Cores e transparência","Color and transparency"))
        C(ac, tr("Tema","Theme"), "theme", "combo", [(tr("Escuro", "Dark"), "dark"), (tr("Preto AMOLED", "AMOLED black"), "amoled"), (tr("Claro", "Light"), "light"), (tr("Personalizado", "Custom"), "custom")])
        C(ac, tr("Cor de destaque","Accent color"), "accent", "color")
        sw = QWidget()
        h = QHBoxLayout(sw)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        for c in ("#8b7bff", "#4f9dff", "#2ecc9a", "#ffb454", "#ff6b8b", "#e5484d"):
            b = QPushButton()
            b.setFixedSize(26, 26)
            b.setToolTip(c)
            b.setStyleSheet(f"background:{c};border-radius:13px;border:0")
            b.clicked.connect(lambda _, c=c: s.set("accent", c))
            h.addWidget(b)
        h.addStretch()
        ac.addRow(tr("Cores rápidas","Quick colors"), sw)
        C(ac, tr("Cor de fundo","Background color"), "bg", "color")
        C(ac, tr("Cor do texto","Text color"), "fg", "color")
        C(ac, tr("Desfoque do vidro","Glass blur"), "glass", "slider", 0, 60)
        C(ac, tr("Transparência da interface","Interface transparency"), "glass_alpha", "slider", 8, 25)
        C(ac, tr("Transparência da tela inicial","Start page transparency"), "newtab_alpha", "slider", 0, 85)
        C(ac, tr("Idioma da interface","Interface language"), "language", "combo", [("Português (Brasil)", "pt-BR"), ("English", "en")])
        C(ac, tr("Arredondamento","Corner radius"), "radius", "slider", 2, 24)

        at = section(a, tr("Tipografia e detalhes","Typography and details"))
        C(at, tr("Fonte","Font"), "font", "font")
        C(at, tr("Tamanho do texto","Text size"), "fsize", "spin", 8, 20, " pt")
        C(at, tr("Barra compacta","Compact toolbar"), "compact", "check")
        C(at, tr("Animação ao abrir","Opening animation"), "fade", "check")
        C(at, tr("Barra de título Mica (Windows 11)","Mica title bar (Windows 11)"), "mica", "check")

        an = section(a, tr("Nova aba e janela","New tab and window"))
        C(an, tr("Efeitos na nova aba","New tab effects"), "newtab", "combo", [(tr("Nenhum","None"), 0), (tr("Suave","Subtle"), 1), (tr("Aurora animada","Animated aurora"), 2)])
        C(an, tr("Logo na nova aba","Logo on new tab"), "logo", "check")
        C(an, tr("Liquid Glass: janela sem moldura (reiniciar)","Liquid Glass: frameless window (restart)"), "liquid", "check")
        C(an, tr("Liquid Glass: vidro ao vivo (usa mais CPU)","Liquid Glass: live glass (uses more CPU)"), "liquid_live", "check")
        C(an, tr("Liquid Glass: ocultar barras automaticamente","Liquid Glass: auto-hide bars"), "liquid_auto", "check")
        C(an, tr("Liquid Glass: refração SVG nas bordas (mais pesado)","Liquid Glass: SVG edge refraction (heavier)"), "liquid_refract", "check")
        C(an, tr("Liquid Glass: Fundo translúcido do Windows (reiniciar)","Liquid Glass: Windows translucent backdrop (restart)"), "liquid_acrylic", "check")
        r = QWidget()
        h = QHBoxLayout(r)
        h.setContentsMargins(0, 0, 0, 0)
        b, x = QPushButton(tr("Escolher imagem…","Choose image…")), QPushButton(tr("Remover","Remove"))
        h.addWidget(b)
        h.addWidget(x)
        h.addStretch()
        b.clicked.connect(lambda: (lambda f: f and s.set("bgimg", f))(
            QFileDialog.getOpenFileName(s, tr("Imagem de fundo","Background image"), "", tr("Imagens (*.png *.jpg *.jpeg *.webp)","Images (*.png *.jpg *.jpeg *.webp)"))[0]))
        x.clicked.connect(lambda: s.set("bgimg", ""))
        an.addRow(tr("Imagem de fundo","Background image"), r)

        wp = section(a, tr("Papel de parede animado","Animated wallpaper"))
        C(wp, tr("Ativar papel de parede","Enable animated wallpaper"), "wallpaper_enabled", "check")
        C(wp, tr("Estilo do movimento","Animation style"), "wallpaper_preset", "combo", [
            (tr("Aurora líquida","Liquid aurora"), "aurora"),
            (tr("Orbes Liquid Glass","Liquid Glass orbs"), "liquid"),
            (tr("Nebulosa suave","Soft nebula"), "nebula")
        ])
        C(wp, tr("Cor principal","Main color"), "wallpaper_color", "color")
        media_row = QWidget()
        media_layout = QHBoxLayout(media_row)
        media_layout.setContentsMargins(0, 0, 0, 0)
        media_layout.setSpacing(8)
        choose_media = QPushButton(tr("Carregar mídia…","Choose media…"))
        clear_media = QPushButton(tr("Usar preset","Use preset"))
        media_layout.addWidget(choose_media)
        media_layout.addWidget(clear_media)
        media_layout.addStretch(1)
        choose_media.clicked.connect(lambda: (lambda f: f and s.set("wallpaper_file", f))(
            QFileDialog.getOpenFileName(s, tr("Papel de parede","Wallpaper"), "", tr("Mídia (*.png *.jpg *.jpeg *.webp *.gif *.mp4 *.webm)","Media (*.png *.jpg *.jpeg *.webp *.gif *.mp4 *.webm)"))[0]))
        clear_media.clicked.connect(lambda: s.set("wallpaper_file", ""))
        wp.addRow(tr("Arquivo próprio","Custom file"), media_row)
        wp_hint = QLabel(tr("GIF e vídeo são reproduzidos em loop e sem som. O movimento pausa ao minimizar o Harpye ou trocar para uma página normal.","GIFs and videos loop silently. Motion pauses when Harpye is minimized or you switch to a normal webpage."))
        wp_hint.setWordWrap(True)
        wp_hint.setMinimumWidth(0)
        wp.addRow(wp_hint)

        pr = section(p, tr("Gerenciamento de abas","Tab management"))
        C(pr, tr("Congelar abas inativas após","Freeze inactive tabs after"), "freeze", "spin", 5, 600, " s")
        C(pr, tr("Descartar abas após (0 = nunca)","Discard tabs after (0 = never)"), "discard", "spin", 0, 240, " min")
        C(pr, tr("Cache em disco (0 = automático)","Disk cache (0 = automatic)"), "cache", "spin", 0, 4096, " MB")
        pg = section(p, tr("Aceleração gráfica","Graphics acceleration"))
        C(pg, tr("Aceleração por GPU","GPU acceleration"), "gpu", "check")
        C(pg, tr("Forçar GPU em driver bloqueado (menos seguro)","Force GPU on blocked driver (less safe)"), "gpu_force", "check")
        hint = QLabel(tr("As opções de GPU e cache entram em vigor ao reiniciar o Harpye. Se houver falhas em vídeos ou páginas, volte ao perfil Equilibrado.","GPU and cache options take effect after restarting Harpye. If video or page rendering fails, switch back to Balanced."))
        hint.setWordWrap(True)
        hint.setStyleSheet("color:rgba(128,128,128,220);padding:4px")
        pg.addRow(hint)
        g = QPushButton(tr("Ver diagnóstico gráfico","View graphics diagnostics"))
        g.clicked.connect(lambda: (win.tab("chrome://gpu"), s.accept()))
        pg.addRow(g)

        pv = section(v, tr("Proteção e dados","Protection and data"))
        C(pv, tr("Bloquear rastreadores e anúncios","Block trackers and ads"), "block", "check")
        C(pv, tr("Bloquear cookies de terceiros","Block third-party cookies"), "nocookie3", "check")
        C(pv, tr("Salvar histórico de navegação","Save browsing history"), "savehist", "check")
        engine_text_value = engine_text()
        if UI["language"] == "en":
            engine_text_value = (engine_text_value.replace("Motor:", "Engine:")
                                 .replace("lançado por volta de", "released around")
                                 .replace("Um navegador só é seguro com o motor atualizado:", "A browser is only as secure as its updated engine:")
                                 .replace("refaça o build com o PyQt6-WebEngine mais novo a cada 1-2 meses.", "rebuild with the latest PyQt6-WebEngine every 1-2 months.")
                                 .replace("versão desconhecida", "unknown version"))
        engine = QLabel(engine_text_value)
        engine.setWordWrap(True)
        engine.setStyleSheet("color:rgba(128,128,128,220);padding:4px")
        pv.addRow(tr("Motor do navegador","Browser engine"), engine)

        for stack in (a, p, v):
            stack.addStretch(1)

        foot = QHBoxLayout()
        sig = QLabel(f"Harpye {__version__}")
        sig.setStyleSheet("color:rgba(128,128,128,170);font-size:11px")
        close = QPushButton(tr(tr("Concluir","Done"),"Done"))
        close.clicked.connect(s.accept)
        foot.addWidget(sig)
        foot.addStretch()
        foot.addWidget(close)
        lay.addLayout(foot)
        s.finished.connect(lambda: save())
        s.load()


    def tr(s, pt, en):
        return en if UI["language"] == "en" else pt

    def add(s, f, label, key, kind, *a):
        if kind == "combo":
            w = ScrollSafeComboBox()
            [w.addItem(t, d) for t, d in a[0]]
            get, put, sig = w.currentData, (lambda x: w.setCurrentIndex(max(0, w.findData(x)))), w.currentIndexChanged
        elif kind == "check":
            w = QCheckBox()
            get, put, sig = w.isChecked, w.setChecked, w.toggled
        elif kind == "slider":
            w = ScrollSafeSlider(Qt.Orientation.Horizontal)
            w.setRange(*a)
            get, put, sig = w.value, w.setValue, w.valueChanged
        elif kind == "spin":
            w = ScrollSafeSpinBox()
            w.setRange(a[0], a[1])
            w.setSuffix(a[2] if len(a) > 2 else "")
            get, put, sig = w.value, w.setValue, w.valueChanged
        elif kind == "font":
            w = ScrollSafeFontComboBox()
            get, sig = (lambda: w.currentFont().family()), w.currentFontChanged
            put = lambda x: w.setCurrentFont(QFont(x))
        else:
            w = QPushButton()
            sig = get = None
            def put(x):
                w.setText(x)
                w.setStyleSheet(f"background:{x};color:{'#000' if QColor(x).lightness() > 140 else '#fff'};border:1px solid #888;padding:6px 12px")
            w.clicked.connect(lambda: (lambda c: c.isValid() and s.set(key, c.name()))(QColorDialog.getColor(QColor(UI[key]), s)))
        if sig:
            sig.connect(lambda *_: s.set(key, get()))
        w.setMinimumWidth(0)
        w.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        label_widget = QLabel(label)
        label_widget.setWordWrap(True)
        label_widget.setMinimumWidth(0)
        label_widget.setContentsMargins(2, 2, 2, 2)
        label_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        s.ctl[key] = (w, put)
        f.addRow(label_widget, w)

    def set(s, k, v):
        if UI.get(k) == v:
            return
        previous_language = UI.get("language")
        UI[k] = v
        if k == "preset" and v in PRESETS:
            UI.update(PRESETS[v])
        elif k == "theme" and v in THEMES:
            UI["bg"], UI["fg"] = THEMES[v]
        elif k in s.PK:
            UI["preset"] = "custom"
        elif k in ("bg", "fg"):
            UI["theme"] = "custom"
        s.load()
        apply_ui()
        if k in ("wallpaper_enabled", "wallpaper_preset", "wallpaper_color", "wallpaper_file"):
            for browser in wins:
                browser.refresh_newtabs()
        if k == "language" and previous_language != v:
            QTimer.singleShot(0, s.accept)
            QTimer.singleShot(180, win.open_settings)

    def load(s):
        for k, (w, put) in s.ctl.items():
            w.blockSignals(True)
            put(UI[k])
            w.blockSignals(False)
        if hasattr(s, "profile_note"):
            notes = {
                "lite": s.tr("Reduz efeitos visuais e mantém uma política mais agressiva de suspensão de abas para poupar memória.", "Reduces visual effects and suspends inactive tabs more aggressively to save memory."),
                "balanced": s.tr("Combina aparência refinada com consumo moderado. É o melhor ponto de partida para a maioria das pessoas.", "Balances a refined appearance with moderate resource use. A good starting point for most people."),
                "max": s.tr("Experiência de vidro em tela inteira: janela translúcida, barras flutuantes, refração e efeitos avançados. Usa mais GPU e pode exigir reinício para ativar a moldura transparente.", "Full glass experience: translucent window, floating bars, refraction and advanced effects. Uses more GPU and may require a restart to enable the transparent frame."),
                "custom": s.tr("Ajuste cada opção manualmente. Ao mudar uma configuração de um perfil, o Harpye passa automaticamente para Personalizado.", "Adjust each option manually. Changing a profile setting switches the profile to Custom.")
            }
            s.profile_note.setText(notes.get(UI["preset"], notes["custom"]))

def main():
    global ICON
    app = QApplication(sys.argv); app.setApplicationName("Harpye")
    px = QPixmap(64, 64); px.fill(Qt.GlobalColor.transparent); p = QPainter(px)
    QSvgRenderer(QByteArray(LOGO.encode())).render(p); p.end(); ICON = QIcon(px)
    apply_pending()
    apply_ui(); w = Win(); wins.append(w)
    ses = [u for u in cfg["session"] if isinstance(u, str) and u.startswith(("http://", "https://"))]     # cfg.json is untrusted
    for u in ses or [None]: w.tab(u)
    w.show()
    if w.glassy: acrylic(w)
    else: mica(w, UI["mica"])
    w.fade(); code = app.exec(); apply_pending(); sys.exit(code)

if __name__ == "__main__":
    main()
