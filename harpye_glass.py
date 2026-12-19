# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Augusto Volpi
"""Harpye - Liquid Glass chrome: transparent HTML/CSS overlay (tabs + address bar) floating over the page.
A web view cannot blur ANOTHER web view, so the strip of page under the bars is snapshotted (Qt grab) and
fed to the overlay as its backdrop; backdrop-filter + SVG displacement then refract/blur that snapshot."""
import json, time, sys, logging
from pathlib import Path
from urllib.parse import parse_qs
from PyQt6.QtCore import Qt, QTimer, QRect, QRectF, QPointF, QBuffer, QByteArray, QIODevice, QUrl
from PyQt6.QtGui import QColor, QPainter, QPen, QBrush, QLinearGradient, QRadialGradient, QPainterPath
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import QWidget

_logger = logging.getLogger("harpye.glass")
if not _logger.handlers:
    try:
        _log_dir = Path.home() / ".harpye"
        _log_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        _handler = logging.FileHandler(_log_dir / "glass.log", encoding="utf-8")
        _handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        _logger.addHandler(_handler)
        _logger.setLevel(logging.INFO)
    except Exception:
        logging.basicConfig(level=logging.INFO)


HTML = r"""<!doctype html><meta charset=utf-8><style>
:root{
  /* Liquid Glass: cristal transparente, não um painel opaco. */
  --glass-alpha:.08;
  --glass-tint:rgba(255,255,255,var(--glass-alpha));
  --glass-blur:24px;
  --glass-saturate:180%;
  --glass-blur-refract:5px;
  --refraction:22;
  --spec-width:1px;
  --glow-size:240px;
  --glow-opacity:.16;
  --radius:24px;
  --accent:#8b7bff;
  --spring:cubic-bezier(.22,1,.36,1);
  --text:#fff;
  --text-dim:rgba(255,255,255,.78);
}
*{box-sizing:border-box}
html,body{margin:0;height:100%;background:transparent;overflow:hidden;color:var(--text);font:13px/1 "SF Pro Text","Segoe UI",system-ui,sans-serif;user-select:none;cursor:default}
body.bright{--glass-alpha:.25;--text:#171923;--text-dim:rgba(23,25,35,.72)}
#bd{position:fixed;inset:0;pointer-events:none;background:center top/100% 100% no-repeat;opacity:.76;transition:opacity .25s}
body.hid #bd{opacity:0}
.r{position:absolute;left:14px;right:14px;display:flex;gap:10px;transition:transform .6s var(--spring),opacity .35s}
#r1{top:8px;height:44px}#r2{top:62px;height:48px}
body.hid .r{transform:translateY(-130%);opacity:0;pointer-events:none}
#hot{position:fixed;left:0;right:0;top:0;height:8px;z-index:9;pointer-events:none}
body.hid #hot{pointer-events:auto}
#hot::after{content:"";position:absolute;left:50%;top:2px;width:56px;height:3px;margin-left:-28px;border-radius:3px;background:rgba(255,255,255,.6);box-shadow:0 0 6px rgba(0,0,0,.5);opacity:0;transition:opacity .4s}
body.hid #hot::after{opacity:1}

/* O QPainter do GlassCanvas desenha base, reflexos e bordas.
   Aqui o HTML só faz blur/saturação do snapshot da página, sem placa opaca. */
.g{position:relative;isolation:isolate;overflow:hidden;border-radius:var(--radius);
  background:linear-gradient(145deg,rgba(255,255,255,.105),rgba(255,255,255,.035) 46%,rgba(0,0,0,.055));
  border:1px solid rgba(255,255,255,.19);
  -webkit-backdrop-filter:blur(24px) saturate(180%) brightness(1.1);
  backdrop-filter:blur(24px) saturate(180%) brightness(1.1);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.20),inset 0 -1px 0 rgba(0,0,0,.12),0 12px 32px rgba(0,0,0,.16);
  transform:translateZ(0);transition:filter .35s ease}
body.bright .g{background:linear-gradient(145deg,rgba(255,255,255,.38),rgba(255,255,255,.15) 46%,rgba(0,0,0,.035));border-color:rgba(255,255,255,.55);box-shadow:inset 0 1px 0 rgba(255,255,255,.72),inset 0 -1px 0 rgba(0,0,0,.06),0 12px 32px rgba(0,0,0,.10)}
.g::before,.g::after{display:none!important;content:none!important}
.g{animation:glass-arrive .72s cubic-bezier(.2,.8,.2,1) both}
#r1{animation-delay:.02s}#r2{animation-delay:.09s}
@keyframes glass-arrive{from{opacity:0;transform:translateY(-10px) scale(.985);filter:blur(8px)}to{opacity:1;transform:translateY(0) scale(1);filter:blur(0)}}
.tab{animation:tab-enter .42s var(--spring) both}
@keyframes tab-enter{from{opacity:0;transform:translateY(7px) scale(.96)}to{opacity:1;transform:translateY(0) scale(1)}}
#lens{background:linear-gradient(120deg,rgba(255,255,255,.26),rgba(255,255,255,.075) 48%,rgba(255,255,255,.18));backdrop-filter:blur(14px) saturate(190%)}
#addr:focus-within{box-shadow:0 18px 50px rgba(0,0,0,.3),inset 0 0 0 1px rgba(255,255,255,.28),inset 0 1px 0 rgba(255,255,255,.45)}
@media(prefers-reduced-motion:reduce){.g,.r,.b,#lens{transition:none!important}.pop{animation:none!important}}
#tabs{flex:1;display:flex;align-items:center;gap:4px;padding:5px;overflow:hidden}
.tab{position:relative;z-index:2;flex:0 1 200px;min-width:56px;height:32px;display:flex;align-items:center;gap:8px;padding:0 10px;border-radius:16px;color:var(--text-dim);text-shadow:0 1px 2px rgba(0,0,0,.5);transition:color .2s,background .2s}
.tab:hover{background:rgba(255,255,255,.10)}.tab.on{color:var(--text)}
.tab img{width:16px;height:16px;border-radius:4px;flex:none}.tab span{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:500}
.tab i{font-style:normal;width:18px;height:18px;line-height:18px;text-align:center;border-radius:9px;opacity:0;font-size:11px}.tab:hover i,.tab.on i{opacity:.8}.tab i:hover{background:rgba(255,255,255,.22);opacity:1}
.pop{animation:pop .55s var(--spring)}@keyframes pop{from{transform:scale(.5);opacity:0}}
#lens{position:absolute;z-index:1;top:6px;height:32px;border-radius:16px;background:rgba(255,255,255,.055);-webkit-backdrop-filter:blur(18px) saturate(180%) brightness(1.1);backdrop-filter:blur(18px) saturate(180%) brightness(1.1);box-shadow:inset 0 1px 1px rgba(255,255,255,.25),0 2px 8px rgba(0,0,0,.08);transition:left .55s var(--spring),width .55s var(--spring)}
.row{display:flex;align-items:center;gap:2px;padding:0 6px}
.b{position:relative;z-index:2;width:34px;height:34px;border-radius:17px;display:grid;place-items:center;font-size:18px;text-shadow:0 1px 2px rgba(0,0,0,.55);transition:transform .35s var(--spring),background .2s}
.b:hover{background:rgba(255,255,255,.16);transform:scale(1.12)}.b:active{transform:scale(.88)}.b.off{opacity:.35;pointer-events:none}
#win .b:last-child:hover{background:rgba(229,72,77,.85)}
#addr{flex:1;padding:0 20px;display:flex;align-items:center}
#a{position:relative;z-index:2;flex:1;background:none;border:0;outline:0;color:var(--text);font:500 14px "SF Pro Text","Segoe UI",system-ui,sans-serif;text-shadow:0 1px 2px rgba(0,0,0,.45);user-select:text}
#a::selection{background:var(--accent)}
body.bad #addr{box-shadow:0 10px 30px rgba(0,0,0,.3),inset 0 0 0 1.5px #ff5a5f}
#p{position:absolute;z-index:2;left:20px;bottom:4px;height:2px;border-radius:2px;background:var(--accent);box-shadow:0 0 8px var(--accent);width:calc((100% - 40px)*var(--p,0)/100);transition:width .25s}
</style>
<body><div id=bd></div><div id=hot></div><svg width=0 height=0 style=position:absolute><defs id=defs></defs></svg>
<div id=r1 class=r><div id=tabs class=g><div id=lens></div></div>
 <div id=win class="g row"><div class=b data-c=min>&#8211;</div><div class=b data-c=max>&#9633;</div><div class=b data-c=x>&#10005;</div></div></div>
<div id=r2 class=r><div id=nav class="g row"><div class=b id=bk data-c=back>&#8249;</div><div class=b id=fw data-c=fwd>&#8250;</div><div class=b data-c=reload>&#8635;</div><div class=b data-c=new>+</div></div>
 <div id=addr class=g><input id=a spellcheck=false placeholder="Pesquisar no Google ou digitar URL"><div id=p></div></div>
 <div id=menu class="g row"><div class=b data-c=menu>&#8943;</div></div></div>
<script>
const $=s=>document.querySelector(s),A=$('#a'),NS='http://www.w3.org/2000/svg',rf=CSS.supports('backdrop-filter','url(#a)');let N=0,lastM='',lastPanels='',n0=0,hm=false,canHide=false,hideT,lastK='',wasBlank=true;
const cmd=(c,a)=>{location.href='hcmd://c/'+c+'?a='+encodeURIComponent(a||'')+'&n='+(++N)};
document.addEventListener('click',e=>{const b=e.target.closest('[data-c]');if(b)cmd(b.dataset.c,b.dataset.a)});
$('#tabs').addEventListener('mousedown',e=>{if(e.target.id=='tabs')cmd('drag')});
$('#tabs').addEventListener('dblclick',e=>{if(e.target.id=='tabs')cmd('max')});
A.addEventListener('keydown',e=>{if(e.key=='Enter'){cmd('go',A.value);A.blur()}});A.addEventListener('focus',()=>A.select());
let mx=0,my=0,raf=0;document.addEventListener('pointermove',e=>{if(canHide&&!document.body.classList.contains('hid')){clearTimeout(hideT);hideT=setTimeout(tryHide,1600)}
 mx=e.clientX;my=e.clientY;if(!raf)raf=requestAnimationFrame(()=>{raf=0;const g=document.querySelector('.g:hover');if(g){const r=g.getBoundingClientRect();g.style.setProperty('--mx',mx-r.left+'px');g.style.setProperty('--my',my-r.top+'px')}})});
function gmap(w,h,e,y){const s=y?e/h:e/w,c=y?['#ffffff','#ff80ff','#ff00ff']:['#ffffff','#80ffff','#00ffff'];  // red = x shift, green = y shift
 return 'data:image/svg+xml,'+encodeURIComponent(`<svg xmlns="${NS}" width="${w}" height="${h}"><linearGradient id="g" x2="${y?0:1}" y2="${y?1:0}"><stop offset="0" stop-color="${c[0]}"/><stop offset="${s}" stop-color="${c[1]}"/><stop offset="${1-s}" stop-color="${c[1]}"/><stop offset="1" stop-color="${c[2]}"/></linearGradient><rect width="${w}" height="${h}" fill="url(#g)"/></svg>`)}
function lens(g,i){const S=+getComputedStyle(document.documentElement).getPropertyValue('--refraction');if(!rf||!S||document.body.classList.contains('nr')){if(g._k){g.style.webkitBackdropFilter=g.style.backdropFilter='';g._k=null}return}
 const r=g.getBoundingClientRect(),w=Math.round(r.width),h=Math.round(r.height),k=w+'x'+h;if(!w||g._k==k)return;g._k=k;
 const e=Math.min(28,h/2),id='lg'+i;let f=document.getElementById(id);
 if(!f){f=document.createElementNS(NS,'filter');f.id=id;f.setAttribute('color-interpolation-filters','sRGB');f.setAttribute('filterUnits','userSpaceOnUse');$('#defs').appendChild(f)}
 f.setAttribute('x',0);f.setAttribute('y',0);f.setAttribute('width',w);f.setAttribute('height',h);
 f.innerHTML=`<feImage href="${gmap(w,h,e,0)}" x="0" y="0" width="${w}" height="${h}" result="a"/><feImage href="${gmap(w,h,e,1)}" x="0" y="0" width="${w}" height="${h}" result="b"/><feComposite in="a" in2="b" operator="arithmetic" k1="1" k2="0" k3="0" k4="0" result="m"/><feDisplacementMap in="SourceGraphic" in2="m" scale="${S}" xChannelSelector="R" yChannelSelector="G"/>`;
 g.style.webkitBackdropFilter=g.style.backdropFilter=`url(#${id}) blur(var(--glass-blur-refract)) saturate(var(--glass-saturate))`}
function rr(x,y,w,h,r){r=Math.min(r,h/2,w/2);return `M${x+r} ${y}H${x+w-r}A${r} ${r} 0 0 1 ${x+w} ${y+r}V${y+h-r}A${r} ${r} 0 0 1 ${x+w-r} ${y+h}H${x+r}A${r} ${r} 0 0 1 ${x} ${y+h-r}V${y+r}A${r} ${r} 0 0 1 ${x+r} ${y}Z`}
function fit(){const G=[...document.querySelectorAll('.g')];G.forEach(lens);
 const B=G.map(g=>{const p=g.parentElement;return [p.offsetLeft+g.offsetLeft,p.offsetTop+g.offsetTop,g.offsetWidth,g.offsetHeight]}),R=parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--radius'))||22;
 $('#bd').style.clipPath="path('"+B.map(b=>rr(...b,R)).join('')+"')";           // snapshot visible only under the pills
 const panelData=hm?'':B.map(b=>b.join(',')).join(';');
 if(panelData!==lastPanels){lastPanels=panelData;cmd('panels',panelData)}
 const m=hm?`0,0,${innerWidth},8`:B.map(b=>[b[0]-6,b[1]-6,b[2]+12,b[3]+14].join(',')).join(';');
 if(m!=lastM){lastM=m;cmd('mask',m)}}
function show(ms){document.body.classList.remove('hid');hm=false;clearTimeout(hideT);if(canHide)hideT=setTimeout(tryHide,ms||1600);fit()}
function tryHide(){if(document.activeElement===A||document.querySelector('.g:hover'))return hideT=setTimeout(tryHide,1000);
 document.body.classList.add('hid');setTimeout(()=>{if(document.body.classList.contains('hid')){hm=true;fit()}},700)}
$('#hot').addEventListener('pointerenter',()=>show());
addEventListener('resize',()=>requestAnimationFrame(fit));
function S(st){document.documentElement.style.setProperty('--glass-alpha',String(Math.min(.25,Math.max(.08,Number(st.alpha??.08)))));A.placeholder=st.lang==='en'?'Search Google or enter URL':'Pesquisar no Google ou digitar URL';document.body.classList.toggle('nr',!st.refr);document.body.classList.toggle('bad',!!st.bad);document.documentElement.style.setProperty('--p',st.p);
 $('#bk').classList.toggle('off',!st.b);$('#fw').classList.toggle('off',!st.f);if(document.activeElement!==A)A.value=st.url;
 const T=$('#tabs');T.querySelectorAll('.tab').forEach(e=>e.remove());
 st.tabs.forEach((t,i)=>{const e=document.createElement('div');e.className='tab'+(i==st.cur?' on':'')+(st.tabs.length>n0&&i==st.tabs.length-1?' pop':'');
  e.dataset.c='sel';e.dataset.a=i;e.innerHTML=`<img src="${t.i}"><span></span><i data-c="close" data-a="${i}">&#10005;</i>`;e.children[1].textContent=t.t||'Nova aba';T.appendChild(e)});
 n0=st.tabs.length;const blank=!st.url||!st.auto,k=st.cur+'/'+st.tabs.length;canHide=!blank;   // auto-hide only on real pages
 if(blank){document.body.classList.remove('hid');hm=false;clearTimeout(hideT)}else if(wasBlank||k!=lastK)show(1800);wasBlank=blank;lastK=k;
 requestAnimationFrame(()=>{const on=T.querySelector('.on');if(on){const L=$('#lens');L.style.left=on.offsetLeft+'px';L.style.width=on.offsetWidth+'px'}fit()})}
function B(u,l){$('#bd').style.backgroundImage=`url(${u})`;document.body.classList.toggle('bright',l>150)}
requestAnimationFrame(fit);
</script>"""


class GlassCanvas(QWidget):
    """Painter layer behind the HTML controls: crisp text stays in the WebEngine layer."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._panels = []
        self._dark = True
        self._phase = 0.0
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setStyleSheet("background:transparent;border:0")
        self._shine = QTimer(self)
        self._shine.timeout.connect(self._advance)
        self._shine.start(42)

    def set_theme(self, dark=True):
        dark = bool(dark)
        if dark != self._dark:
            self._dark = dark
            self.update()

    def set_panels(self, rects):
        self._panels = [QRectF(r) for r in rects if r.width() > 0 and r.height() > 0]
        self.update()

    def _advance(self):
        self._phase = (self._phase + 0.006) % 1.0
        if self._panels:
            self.update()

    @staticmethod
    def _rounded(rect):
        path = QPainterPath()
        radius = min(24.0, rect.height() / 2, rect.width() / 2)
        path.addRoundedRect(rect, radius, radius)
        return path

    def paintEvent(self, event):
        if not self._panels:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        for rect in self._panels:
            path = self._rounded(rect)
            p.save()
            p.setClipPath(path)
            p.fillPath(path, QBrush(QColor(255, 255, 255, 18 if self._dark else 55)))

            top = QLinearGradient(rect.topLeft(), rect.bottomRight())
            top.setColorAt(0.0, QColor(255, 255, 255, 28 if self._dark else 34))
            top.setColorAt(0.34, QColor(255, 255, 255, 7))
            top.setColorAt(0.72, QColor(255, 255, 255, 0))
            top.setColorAt(1.0, QColor(255, 255, 255, 10))
            p.fillPath(path, QBrush(top))

            x = rect.left() + rect.width() * (0.16 + 0.68 * self._phase)
            glow = QRadialGradient(QPointF(x, rect.top() + 1), max(60.0, rect.width() * .58))
            glow.setColorAt(0.0, QColor(255, 255, 255, 20))
            glow.setColorAt(0.48, QColor(255, 255, 255, 7))
            glow.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.fillPath(path, QBrush(glow))

            lower = QLinearGradient(rect.topLeft(), rect.bottomLeft())
            lower.setColorAt(0.0, QColor(0, 0, 0, 0))
            lower.setColorAt(0.72, QColor(0, 0, 0, 0))
            lower.setColorAt(1.0, QColor(0, 0, 0, 24))
            p.fillPath(path, QBrush(lower))

            edge = QLinearGradient(rect.topLeft(), rect.bottomRight())
            edge.setColorAt(0.0, QColor(255, 255, 255, 154))
            edge.setColorAt(0.16, QColor(255, 255, 255, 68))
            edge.setColorAt(0.48, QColor(255, 255, 255, 12))
            edge.setColorAt(0.78, QColor(255, 255, 255, 24))
            edge.setColorAt(1.0, QColor(255, 255, 255, 76))
            pen = QPen(QBrush(edge), 1.0)
            pen.setCosmetic(True)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
            p.setPen(QPen(QColor(0, 0, 0, 24), 1.0))
            p.drawPath(path.translated(0, 1))
            p.restore()
        p.end()


def apply_windows_backdrop(hwnd, dark=True, window=None):
    """Apply verified Win32 Acrylic, then DWM Mica, then legacy blur; log every fallback."""
    if sys.platform != "win32" or not hwnd:
        _logger.info("Native backdrop skipped (platform=%s, hwnd=%r)", sys.platform, hwnd)
        return False
    try:
        import ctypes
        from ctypes import wintypes
        from qframelesswindow.windows.window_effect import WindowsWindowEffect
        from qframelesswindow.windows.c_structures import (
            ACCENT_POLICY, ACCENT_STATE, WINDOWCOMPOSITIONATTRIB,
            WINDOWCOMPOSITIONATTRIBDATA,
        )
        effect = WindowsWindowEffect(window)
        fn = effect.SetWindowCompositionAttribute
        fn.argtypes = [wintypes.HWND, ctypes.POINTER(WINDOWCOMPOSITIONATTRIBDATA)]
        fn.restype = wintypes.BOOL
        policy = ACCENT_POLICY()
        policy.AccentState = ACCENT_STATE.ACCENT_ENABLE_ACRYLICBLURBEHIND.value
        policy.AccentFlags = 0x20 | 0x40 | 0x80 | 0x100
        rgba = "18181818" if dark else "F4F4F425"
        policy.GradientColor = int("".join(rgba[i:i+2] for i in range(6, -1, -2)), 16)
        policy.AnimationId = 0
        data = WINDOWCOMPOSITIONATTRIBDATA()
        data.Attribute = WINDOWCOMPOSITIONATTRIB.WCA_ACCENT_POLICY.value
        data.Data = ctypes.pointer(policy)
        data.SizeOfData = ctypes.sizeof(policy)
        if fn(wintypes.HWND(hwnd), ctypes.byref(data)):
            _logger.info("Acrylic enabled via SetWindowCompositionAttribute (build=%s)", sys.getwindowsversion().build)
            if window is not None:
                window._harpye_window_effect = effect
            return True
        _logger.warning("Acrylic API returned FALSE (winerror=%s); trying DWM Mica", ctypes.get_last_error())
    except Exception:
        _logger.exception("Acrylic wrapper initialization failed; trying native DWM Mica")
    try:
        import ctypes
        from ctypes import wintypes
        dwm = ctypes.WinDLL("dwmapi", use_last_error=True)
        hwnd_t = wintypes.HWND(hwnd)
        dark_value, backdrop = ctypes.c_int(1 if dark else 0), ctypes.c_int(2)
        hr_dark = dwm.DwmSetWindowAttribute(hwnd_t, 20, ctypes.byref(dark_value), ctypes.sizeof(dark_value))
        hr_backdrop = dwm.DwmSetWindowAttribute(hwnd_t, 38, ctypes.byref(backdrop), ctypes.sizeof(backdrop))
        class MARGINS(ctypes.Structure):
            _fields_ = [("left", ctypes.c_int), ("right", ctypes.c_int), ("top", ctypes.c_int), ("bottom", ctypes.c_int)]
        margins = MARGINS(-1, -1, -1, -1)
        dwm.DwmExtendFrameIntoClientArea(hwnd_t, ctypes.byref(margins))
        if hr_backdrop == 0:
            _logger.warning("Acrylic unavailable; DWM Mica enabled (dark_status=%s)", hr_dark)
            return True
        _logger.warning("DWM Mica failed (HRESULT=0x%08X); trying legacy blur", hr_backdrop & 0xFFFFFFFF)
    except Exception:
        _logger.exception("DWM Mica fallback failed; trying legacy blur")
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        class ACCENT_POLICY(ctypes.Structure):
            _fields_ = [("AccentState", ctypes.c_int), ("AccentFlags", ctypes.c_int),
                        ("GradientColor", ctypes.c_uint), ("AnimationId", ctypes.c_int)]
        class WINDOWCOMPOSITIONATTRIBDATA(ctypes.Structure):
            _fields_ = [("Attribute", ctypes.c_int), ("Data", ctypes.c_void_p),
                        ("SizeOfData", ctypes.c_size_t)]
        policy = ACCENT_POLICY(3, 2, 0x14181818 if dark else 0x14F4F4F4, 0)
        data = WINDOWCOMPOSITIONATTRIBDATA(19, ctypes.cast(ctypes.pointer(policy), ctypes.c_void_p), ctypes.sizeof(policy))
        fn = user32.SetWindowCompositionAttribute
        fn.argtypes = [wintypes.HWND, ctypes.POINTER(WINDOWCOMPOSITIONATTRIBDATA)]
        fn.restype = wintypes.BOOL
        ok = bool(fn(wintypes.HWND(hwnd), ctypes.byref(data)))
        if ok:
            _logger.warning("Using legacy DWM blur; Acrylic and Mica were unavailable")
        else:
            _logger.error("All native backdrop methods failed (winerror=%s)", ctypes.get_last_error())
        return ok
    except Exception:
        _logger.exception("All native backdrop methods failed; translucent QSS fallback remains active")
        return False

def remove_windows_backdrop(hwnd, window=None):
    """Disable the current Windows accent policy without truncating 64-bit HWND values."""
    if sys.platform != "win32" or not hwnd:
        return False
    try:
        import ctypes
        from ctypes import wintypes
        from qframelesswindow.windows.window_effect import WindowsWindowEffect
        from qframelesswindow.windows.c_structures import (
            ACCENT_POLICY, ACCENT_STATE, WINDOWCOMPOSITIONATTRIB,
            WINDOWCOMPOSITIONATTRIBDATA,
        )
        effect = WindowsWindowEffect(window)
        fn = effect.SetWindowCompositionAttribute
        fn.argtypes = [wintypes.HWND, ctypes.POINTER(WINDOWCOMPOSITIONATTRIBDATA)]
        fn.restype = wintypes.BOOL
        policy = ACCENT_POLICY()
        policy.AccentState = ACCENT_STATE.ACCENT_DISABLED.value
        data = WINDOWCOMPOSITIONATTRIBDATA()
        data.Attribute = WINDOWCOMPOSITIONATTRIB.WCA_ACCENT_POLICY.value
        data.Data = ctypes.pointer(policy)
        data.SizeOfData = ctypes.sizeof(policy)
        ok = bool(fn(wintypes.HWND(hwnd), ctypes.byref(data)))
        if ok:
            _logger.info("Windows backdrop disabled")
        else:
            _logger.warning("Windows backdrop disable API returned FALSE (winerror=%s)", ctypes.get_last_error())
        return ok
    except Exception:
        _logger.exception("Could not disable Windows backdrop")
        return False



class Page(QWebEnginePage):
    def __init__(s, prof, win, parent):
        super().__init__(prof, parent); s.win = win

    def acceptNavigationRequest(s, url, kind, main):            # hcmd://c/<cmd>?a=<arg>  ->  Python
        if url.scheme() != "hcmd": return True
        q = parse_qs(url.query(QUrl.ComponentFormattingOption.FullyEncoded))
        s.win.glass_cmd(url.path().lstrip("/"), q.get("a", [""])[0]); return False


class Chrome(QWebEngineView):
    H = 128                                                    # overlay strip height; keep in sync with the CSS rows

    def __init__(s, win):
        super().__init__(win.centralWidget()); s.win, s.last, s.sig, s.cache, s.cur_h = win, "", None, {}, s.H
        s.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground); s.setStyleSheet("background:transparent")
        s.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        s._prof = QWebEngineProfile(s); s.setPage(Page(s._prof, win, s)); s.page().setBackgroundColor(QColor(0, 0, 0, 0))
        s.setHtml(HTML); s.show(); s.raise_()
        s.prev, s.mar = None, None; s._last_snap = 0.0
        s.timer = QTimer(s); s.timer.timeout.connect(s.tick); s.timer.start(150)

    def place(s):                                  # runs only when the window size / overlay height changes
        w, c = s.win, s.win.centralWidget()
        s.setGeometry(0, 0, c.width(), s.cur_h)
        w.find.move(c.width() - w.find.width() - 20, c.height() - w.find.height() - 20)
        w.grip.move(c.width() - 16, c.height() - 16)
        w.sync_glass_z_order()

    def png(s, icon):
        k = icon.cacheKey()
        if k not in s.cache:
            ba = QByteArray(); b = QBuffer(ba); b.open(QIODevice.OpenModeFlag.WriteOnly); icon.pixmap(32, 32).save(b, "PNG")
            s.cache[k] = "data:image/png;base64," + bytes(ba.toBase64()).decode()
        return s.cache[k]

    def tick(s):
        w, c = s.win, s.win.centralWidget(); v = w.cur()
        if (s.width() != c.width() or s.height() != s.cur_h
                or (getattr(w, "glass_canvas", None) and w.glass_canvas.size() != c.size())): s.place()
        m = 0 if w.glass_auto() else s.H
        if m != s.mar: s.mar = m; c.layout().setContentsMargins(0, m, 0, 0)       # pinned bars push the page down
        n = 500 if s.cur_h <= 10 else 220                                          # idle polling while the bars are hidden
        if s.timer.interval() != n: s.timer.setInterval(n)
        if not v or not s.isVisible() or w.isMinimized(): return
        st = {"tabs": [{"t": w.tabs.tabText(i), "i": s.png(w.tabs.tabIcon(i))} for i in range(w.tabs.count())],
              "cur": w.tabs.currentIndex(), "url": w.bar.text(), "p": w.prog.value(), "bad": bool(w.bar.property("bad")), "alpha": w.glass_alpha(), "lang": w.glass_language(),
              "b": v.history().canGoBack(), "f": v.history().canGoForward(), "auto": w.glass_auto(), "refr": w.glass_refract()}
        j = json.dumps(st)
        if j != s.last: s.last = j; s.page().runJavaScript(f"S({j})")
        sig = (j, int(v.page().scrollPosition().y()), v.width())
        hidden = s.cur_h <= 10                                 # bars slid away: no snapshots needed
        settled = sig == s.prev; s.prev = sig                     # snapshot only after scrolling / loading settles
        if w.glass_auto() and not hidden and ((settled and sig != s.sig) or (w.glass_live() and time.monotonic() - s._last_snap >= .35)):
            s.sig = sig; s._last_snap = time.monotonic(); s.snap(v)

    def snap(s, v):                                            # page strip under the bars -> overlay backdrop
        pm = v.grab(QRect(0, 0, v.width(), s.H))
        if pm.isNull(): return
        small = pm.scaledToWidth(max(320, v.width() // 3), Qt.TransformationMode.SmoothTransformation)      # it ends up blurred anyway
        lum = small.toImage().scaled(1, 1, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).pixelColor(0, 0).lightness()
        ba = QByteArray(); b = QBuffer(ba); b.open(QIODevice.OpenModeFlag.WriteOnly); small.save(b, "JPG", 72)
        s.page().runJavaScript(f"B('data:image/jpeg;base64,{bytes(ba.toBase64()).decode()}',{lum})")
