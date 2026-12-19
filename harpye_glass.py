# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Augusto Volpi
"""Harpye - Liquid Glass chrome: transparent HTML/CSS overlay (tabs + address bar) floating over the page.
A web view cannot blur ANOTHER web view, so the strip of page under the bars is snapshotted (Qt grab) and
fed to the overlay as its backdrop; backdrop-filter + SVG displacement then refract/blur that snapshot."""
import json, time
from urllib.parse import parse_qs
from PyQt6.QtCore import Qt, QTimer, QRect, QBuffer, QByteArray, QIODevice, QUrl
from PyQt6.QtGui import QColor
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PyQt6.QtWebEngineWidgets import QWebEngineView

HTML = r"""<!doctype html><meta charset=utf-8><style>
:root{
  /* ================= LIQUID GLASS - calibre aqui ================= */
  --glass-tint:rgba(24,26,36,var(--glass-alpha,.30));         /* cor + transparencia do vidro (alpha menor = mais transparente) */
  --glass-tint-bright:rgba(10,12,20,.55);  /* usada automaticamente sobre sites claros (contraste) */
  --glass-blur:24px;                       /* desfoque do fallback: blur(24px) saturate(180%) */
  --glass-blur-refract:5px;                /* desfoque quando a refracao SVG esta ativa */
  --glass-saturate:180%;
  --refraction:22;                         /* forca da refracao nas bordas (0 = desliga, usa so o fallback) */
  --spec-width:1.5px; --spec-opacity:.95;  /* borda especular */
  --glow-size:240px;  --glow-opacity:.30;  /* brilho que segue o mouse */
  --radius:22px;      --accent:#8b7bff;
  --spring:cubic-bezier(.34,1.56,.64,1);   /* curva elastica */
  --text:#fff;        --text-dim:rgba(255,255,255,.78);
}
*{box-sizing:border-box}
html,body{margin:0;height:100%;background:transparent;overflow:hidden;color:var(--text);font:13px/1 "SF Pro Text","Segoe UI",system-ui,sans-serif;user-select:none;cursor:default}
body.bright{--glass-tint:var(--glass-tint-bright)}
#bd{position:fixed;inset:0;pointer-events:none;background:center top/100% 100% no-repeat;transition:opacity .25s}body.hid #bd{opacity:0}
.r{position:absolute;left:14px;right:14px;display:flex;gap:10px;transition:transform .6s var(--spring),opacity .35s}#r1{top:8px;height:44px}#r2{top:62px;height:48px}
body.hid .r{transform:translateY(-130%);opacity:0;pointer-events:none}
#hot{position:fixed;left:0;right:0;top:0;height:8px;z-index:9;pointer-events:none}body.hid #hot{pointer-events:auto}
#hot::after{content:"";position:absolute;left:50%;top:2px;width:56px;height:3px;margin-left:-28px;border-radius:3px;background:rgba(255,255,255,.6);box-shadow:0 0 6px rgba(0,0,0,.5);opacity:0;transition:opacity .4s}body.hid #hot::after{opacity:1}
.g{position:relative;isolation:isolate;overflow:hidden;border-radius:var(--radius);
  background:linear-gradient(145deg,rgba(255,255,255,.105),rgba(255,255,255,.025) 42%,rgba(5,8,18,.16)),var(--glass-tint);
  -webkit-backdrop-filter:blur(var(--glass-blur)) saturate(var(--glass-saturate));backdrop-filter:blur(var(--glass-blur)) saturate(var(--glass-saturate));
  box-shadow:0 18px 48px rgba(0,0,0,.28),0 3px 10px rgba(0,0,0,.16),inset 0 1px 1px rgba(255,255,255,.32),inset 0 -1px 1px rgba(255,255,255,.10);
  transform:translateZ(0);transition:box-shadow .3s ease,background .3s ease}
.g::before{content:"";position:absolute;inset:0;border-radius:inherit;padding:var(--spec-width);pointer-events:none;z-index:3;
  background:linear-gradient(132deg,rgba(255,255,255,var(--spec-opacity)),rgba(255,255,255,.20) 18%,rgba(255,255,255,0) 43%,rgba(255,255,255,.035) 66%,rgba(255,255,255,.30) 86%,rgba(255,255,255,.72));
  -webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude}
.g::after{content:"";position:absolute;inset:-1px;border-radius:inherit;pointer-events:none;z-index:1;opacity:0;transition:opacity .35s;
  background:radial-gradient(var(--glow-size) circle at var(--mx,50%) var(--my,0),rgba(255,255,255,var(--glow-opacity)),transparent 65%),
             linear-gradient(115deg,rgba(255,255,255,.13),transparent 36%,rgba(150,180,255,.055) 72%,transparent)}
.g:hover{box-shadow:0 22px 56px rgba(0,0,0,.32),0 4px 12px rgba(0,0,0,.18),inset 0 1px 1px rgba(255,255,255,.38),inset 0 -1px 1px rgba(255,255,255,.12)}
.g:hover::after{opacity:1}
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
#lens{position:absolute;z-index:1;top:6px;height:32px;border-radius:16px;background:rgba(255,255,255,.20);box-shadow:inset 0 1px 1px rgba(255,255,255,.5),0 2px 8px rgba(0,0,0,.2);transition:left .55s var(--spring),width .55s var(--spring)}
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
const $=s=>document.querySelector(s),A=$('#a'),NS='http://www.w3.org/2000/svg',rf=CSS.supports('backdrop-filter','url(#a)');let N=0,lastM='',n0=0,hm=false,canHide=false,hideT,lastK='',wasBlank=true;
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
 const m=hm?`0,0,${innerWidth},8`:B.map(b=>[b[0]-6,b[1]-6,b[2]+12,b[3]+14].join(',')).join(';');
 if(m!=lastM){lastM=m;cmd('mask',m)}}
function show(ms){document.body.classList.remove('hid');hm=false;clearTimeout(hideT);if(canHide)hideT=setTimeout(tryHide,ms||1600);fit()}
function tryHide(){if(document.activeElement===A||document.querySelector('.g:hover'))return hideT=setTimeout(tryHide,1000);
 document.body.classList.add('hid');setTimeout(()=>{if(document.body.classList.contains('hid')){hm=true;fit()}},700)}
$('#hot').addEventListener('pointerenter',()=>show());
addEventListener('resize',()=>requestAnimationFrame(fit));
function S(st){document.documentElement.style.setProperty('--glass-alpha',String(st.alpha??.30));A.placeholder=st.lang==='en'?'Search Google or enter URL':'Pesquisar no Google ou digitar URL';document.body.classList.toggle('nr',!st.refr);document.body.classList.toggle('bad',!!st.bad);document.documentElement.style.setProperty('--p',st.p);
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
        w, c = s.win, s.win.centralWidget(); s.setGeometry(0, 0, c.width(), s.cur_h); s.raise_()
        w.find.move(c.width() - w.find.width() - 20, c.height() - w.find.height() - 20); w.grip.move(c.width() - 16, c.height() - 16)

    def png(s, icon):
        k = icon.cacheKey()
        if k not in s.cache:
            ba = QByteArray(); b = QBuffer(ba); b.open(QIODevice.OpenModeFlag.WriteOnly); icon.pixmap(32, 32).save(b, "PNG")
            s.cache[k] = "data:image/png;base64," + bytes(ba.toBase64()).decode()
        return s.cache[k]

    def tick(s):
        w, c = s.win, s.win.centralWidget(); v = w.cur()
        if s.width() != c.width() or s.height() != s.cur_h: s.place()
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
