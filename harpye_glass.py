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
        _console = logging.StreamHandler(sys.stderr)
        _console.setFormatter(logging.Formatter("[Harpye Glass] %(levelname)s %(message)s"))
        _logger.addHandler(_console)
        _logger.setLevel(logging.INFO)
    except Exception:
        logging.basicConfig(level=logging.INFO)

# Public DWM / AccentPolicy values. Kept explicit so OS-version fallbacks are auditable.
DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWA_SYSTEMBACKDROP_TYPE = 38
DWMSBT_MAINWINDOW = 2
DWMSBT_TRANSIENTWINDOW = 3
DWMSBT_NONE = 1
DWMWCP_ROUND = 2
WCA_ACCENT_POLICY = 19
ACCENT_ENABLE_BLURBEHIND = 3
ACCENT_ENABLE_ACRYLICBLURBEHIND = 4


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
/* Auto-hide only the address/search row; keep the open-tab strip visible. */
body.hid #r2{transform:translateY(-130%);opacity:0;pointer-events:none}
#hot{position:fixed;left:14px;right:14px;top:52px;height:10px;z-index:9;pointer-events:none}
body.hid #hot{pointer-events:auto}
#hot::after{content:"";position:absolute;left:50%;top:3px;width:52px;height:3px;margin-left:-26px;border-radius:3px;background:rgba(255,255,255,.72);box-shadow:0 0 8px rgba(0,0,0,.55);opacity:0;transition:opacity .25s}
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
/* Avoid entrance animations on frequently refreshed WebEngine chrome: prevents tab/start-page flashing. */
.g,.tab{animation:none!important}
#lens{background:linear-gradient(120deg,rgba(255,255,255,.26),rgba(255,255,255,.075) 48%,rgba(255,255,255,.18));backdrop-filter:blur(14px) saturate(190%)}
#addr:focus-within{border-color:rgba(255,255,255,.48);background:linear-gradient(125deg,rgba(255,255,255,.19),rgba(255,255,255,.075) 48%,rgba(0,0,0,.035));
  box-shadow:0 14px 38px rgba(0,0,0,.22),inset 0 0 0 1px rgba(255,255,255,.24),inset 0 1px 0 rgba(255,255,255,.46),0 0 0 3px color-mix(in srgb,var(--accent) 18%,transparent)}
@media(prefers-reduced-motion:reduce){.g,.r,.b,#lens{transition:none!important}.pop{animation:none!important}}
/* Expo Glass Effects — camada óptica adicional para o chrome do Harpye. */
.g{background:
  radial-gradient(260px circle at var(--mx,50%) var(--my,0%),rgba(255,255,255,.105),transparent 68%),
  linear-gradient(155deg,rgba(255,255,255,.13),rgba(255,255,255,.035) 52%,rgba(8,12,24,.075));
  border-color:rgba(255,255,255,.24);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.28),inset 0 -1px 0 rgba(0,0,0,.14),0 14px 36px rgba(0,0,0,.18),0 2px 8px rgba(0,0,0,.08)}
.g:hover{filter:brightness(1.055) saturate(1.08)}
body.bright .g{background:
  radial-gradient(260px circle at var(--mx,50%) var(--my,0%),rgba(255,255,255,.34),transparent 68%),
  linear-gradient(155deg,rgba(255,255,255,.48),rgba(255,255,255,.16) 52%,rgba(210,218,238,.10));
  border-color:rgba(255,255,255,.62)}
#tabs{background-image:linear-gradient(115deg,rgba(255,255,255,.035),transparent 35%,rgba(255,255,255,.045));}
.tab{border:1px solid transparent;transition:color .24s,background .28s,border-color .28s,transform .38s var(--spring),box-shadow .28s}
.tab:hover{border-color:rgba(255,255,255,.16);background:linear-gradient(135deg,rgba(255,255,255,.16),rgba(255,255,255,.045));box-shadow:inset 0 1px 0 rgba(255,255,255,.18),0 3px 12px rgba(0,0,0,.08)}
.tab.on{background:linear-gradient(135deg,rgba(255,255,255,.105),rgba(255,255,255,.025));text-shadow:0 1px 3px rgba(0,0,0,.42)}
.tab img{box-shadow:0 1px 4px rgba(0,0,0,.22)}
.tab i{transition:opacity .2s,background .2s,transform .2s}
.tab i:hover{transform:scale(1.12)}
#lens{background:linear-gradient(115deg,rgba(255,255,255,.23),rgba(255,255,255,.065) 42%,rgba(255,255,255,.18));border:1px solid rgba(255,255,255,.24);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.42),inset 0 -1px 0 rgba(255,255,255,.06),0 4px 16px rgba(0,0,0,.12),0 0 18px rgba(255,255,255,.045)}
#lens::after{content:"";position:absolute;left:12%;right:12%;top:1px;height:1px;pointer-events:none;background:linear-gradient(90deg,transparent,rgba(255,255,255,.8),transparent);opacity:.72}
#nav,#menu,#win{background-color:rgba(255,255,255,.018)}
#nav .b,#menu .b,#win .b{margin:0 1px}
#addr{background-image:radial-gradient(340px circle at var(--mx,50%) var(--my,0%),rgba(255,255,255,.10),transparent 72%),linear-gradient(125deg,rgba(255,255,255,.11),rgba(255,255,255,.025) 55%,rgba(0,0,0,.045))}
#addr:focus-within{transform:translateY(-1px);transition:transform .3s var(--spring),border-color .28s,box-shadow .28s,background .28s}
#a::placeholder{color:var(--text-dim);opacity:.72}
.b{background-image:radial-gradient(100px circle at var(--mx,50%) var(--my,0%),rgba(255,255,255,.15),transparent 72%),linear-gradient(145deg,rgba(255,255,255,.12),rgba(255,255,255,.025) 58%,rgba(0,0,0,.05))}
.b:focus-visible{box-shadow:0 0 0 3px color-mix(in srgb,var(--accent) 22%,transparent),inset 0 1px 0 rgba(255,255,255,.3)}
body.bright .tab:hover{background:linear-gradient(135deg,rgba(255,255,255,.48),rgba(255,255,255,.16));border-color:rgba(255,255,255,.5)}
body.bright .tab.on{background:rgba(255,255,255,.26)}
body.bright #lens{background:linear-gradient(115deg,rgba(255,255,255,.68),rgba(255,255,255,.26));border-color:rgba(255,255,255,.72)}
body.bright #addr{background-image:radial-gradient(340px circle at var(--mx,50%) var(--my,0%),rgba(255,255,255,.35),transparent 72%),linear-gradient(125deg,rgba(255,255,255,.46),rgba(255,255,255,.14) 55%,rgba(0,0,0,.025))}
@media(prefers-reduced-motion:reduce){.tab,.b,#addr,.g{transition:none!important;animation:none!important}}
#tabs{position:relative;flex:1 1 0%;width:0;min-width:160px;display:flex;align-items:center;gap:5px;padding:5px;overflow-x:auto!important;overflow-y:hidden!important;scrollbar-width:none;overscroll-behavior-x:contain}
#tabs::-webkit-scrollbar{display:none}
#win{flex:0 0 auto}
#tabs>.tab{position:relative;z-index:3;display:flex!important;visibility:visible!important;opacity:1!important;flex:0 0 168px;width:168px;min-width:112px;max-width:190px;height:32px;align-items:center;gap:8px;padding:0 10px;border-radius:16px;color:#f5f7ff;text-shadow:0 1px 2px rgba(0,0,0,.5);transition:color .2s,background .2s;border:1px solid rgba(255,255,255,.17);background:linear-gradient(145deg,rgba(255,255,255,.12),rgba(255,255,255,.035))}
#tabs>.tab>span{display:block;flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:#f5f7ff;opacity:1;font-size:13px;font-weight:600}
#tabs>.tab>img{display:block;flex:none;width:16px;height:16px;visibility:visible;opacity:1}
#tabs>.tab>i{display:block;flex:none;color:#f5f7ff}
#tabs>.tab.on{background:linear-gradient(145deg,rgba(145,132,255,.34),rgba(255,255,255,.10));border-color:rgba(207,201,255,.58);box-shadow:inset 0 1px 0 rgba(255,255,255,.34),0 3px 12px rgba(0,0,0,.15)}
.tab:hover{background:rgba(255,255,255,.10)}.tab.on{color:var(--text)}
.tab img{width:16px;height:16px;border-radius:4px;flex:none}.tab span{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:500}
.tab i{font-style:normal;width:18px;height:18px;line-height:18px;text-align:center;border-radius:9px;opacity:0;font-size:11px}.tab:hover i,.tab.on i{opacity:.8}.tab i:hover{background:rgba(255,255,255,.22);opacity:1}
.pop{animation:pop .55s var(--spring)}@keyframes pop{from{transform:scale(.5);opacity:0}}
#lens{position:absolute;z-index:1;pointer-events:none;top:6px;height:32px;border-radius:16px;background:rgba(255,255,255,.055);-webkit-backdrop-filter:blur(18px) saturate(180%) brightness(1.1);backdrop-filter:blur(18px) saturate(180%) brightness(1.1);box-shadow:inset 0 1px 1px rgba(255,255,255,.25),0 2px 8px rgba(0,0,0,.08);transition:left .55s var(--spring),width .55s var(--spring)}
.row{display:flex;align-items:center;gap:2px;padding:0 6px}
.b{position:relative;isolation:isolate;overflow:hidden;z-index:2;width:36px;height:36px;flex:none;border-radius:18px;display:grid;place-items:center;
  color:var(--text);font-size:17px;font-weight:500;text-shadow:0 1px 2px rgba(0,0,0,.38);
  background:linear-gradient(145deg,rgba(255,255,255,.115),rgba(255,255,255,.035) 58%,rgba(0,0,0,.045));
  border:1px solid rgba(255,255,255,.13);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.20),inset 0 -1px 0 rgba(0,0,0,.10),0 2px 7px rgba(0,0,0,.08);
  -webkit-backdrop-filter:blur(16px) saturate(175%);backdrop-filter:blur(16px) saturate(175%);
  transition:transform .38s var(--spring),background .24s,border-color .24s,box-shadow .24s,filter .24s}
.b::before{content:"";position:absolute;inset:0;border-radius:inherit;z-index:-1;pointer-events:none;
  background:radial-gradient(90px circle at var(--mx,50%) var(--my,0%),rgba(255,255,255,.32),transparent 72%);
  opacity:0;transition:opacity .25s}
.b::after{content:"";position:absolute;left:18%;right:18%;top:1px;height:1px;border-radius:50%;pointer-events:none;
  background:linear-gradient(90deg,transparent,rgba(255,255,255,.72),transparent);opacity:.48}
.b:hover{background:linear-gradient(145deg,rgba(255,255,255,.23),rgba(255,255,255,.085));border-color:rgba(255,255,255,.34);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.34),inset 0 -1px 0 rgba(0,0,0,.08),0 7px 18px rgba(0,0,0,.18),0 0 18px rgba(255,255,255,.055);
  transform:translateY(-1px) scale(1.055);filter:brightness(1.08)}
.b:hover::before{opacity:1}.b:active{transform:scale(.91);background:rgba(255,255,255,.20);transition-duration:.10s}
.b:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.b.off{opacity:.32;pointer-events:none;filter:saturate(.55)}
body.bright .b{color:#171923;text-shadow:0 1px 1px rgba(255,255,255,.35);background:linear-gradient(145deg,rgba(255,255,255,.58),rgba(255,255,255,.20));border-color:rgba(255,255,255,.48);box-shadow:inset 0 1px 0 rgba(255,255,255,.78),0 3px 10px rgba(20,25,40,.10)}
body.bright .b:hover{background:linear-gradient(145deg,rgba(255,255,255,.78),rgba(255,255,255,.34));border-color:rgba(255,255,255,.78)}
#win .b:last-child:hover{background:linear-gradient(145deg,rgba(255,105,112,.92),rgba(190,35,48,.78));border-color:rgba(255,190,190,.65);color:white}
#win .b:last-child:active{background:rgba(190,35,48,.95)}
#addr{flex:1;padding:0 20px;display:flex;align-items:center;min-width:0;border-color:rgba(255,255,255,.23);
  background:linear-gradient(125deg,rgba(255,255,255,.13),rgba(255,255,255,.045) 42%,rgba(0,0,0,.045));
  box-shadow:inset 0 1px 0 rgba(255,255,255,.24),inset 0 -1px 0 rgba(0,0,0,.10),0 8px 24px rgba(0,0,0,.10);
  transition:border-color .28s,box-shadow .28s,background .28s}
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
const $=s=>document.querySelector(s),A=$('#a'),NS='http://www.w3.org/2000/svg',rf=CSS.supports('backdrop-filter','url(#a)');let N=0,lastM='',lastPanels='',lastTabsKey='',lastActive=-1,n0=0,hm=false,canHide=false,hideT,lastK='',wasBlank=true;
const cmd=(c,a)=>{location.href='hcmd://c/'+c+'?a='+encodeURIComponent(a||'')+'&n='+(++N)};
document.addEventListener('click',e=>{const b=e.target.closest('[data-c]');if(b)cmd(b.dataset.c,b.dataset.a)});
$('#tabs').addEventListener('mousedown',e=>{if(e.target.id=='tabs')cmd('drag')});
$('#tabs').addEventListener('dblclick',e=>{if(e.target.id=='tabs')cmd('max')});
A.addEventListener('keydown',e=>{if(e.key=='Enter'){cmd('go',A.value);A.blur()}});A.addEventListener('focus',()=>A.select());
let mx=0,my=0,raf=0;document.addEventListener('pointermove',e=>{
 if(canHide&&document.body.classList.contains('hid')&&e.clientY>=50&&e.clientY<=66)show();
 else if(canHide&&!document.body.classList.contains('hid')){clearTimeout(hideT);hideT=setTimeout(tryHide,1600)}
 mx=e.clientX;my=e.clientY;if(!raf)raf=requestAnimationFrame(()=>{raf=0;const g=document.querySelector('.g:hover');if(g){const r=g.getBoundingClientRect();g.style.setProperty('--mx',mx-r.left+'px');g.style.setProperty('--my',my-r.top+'px')}})
});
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
function fit(){
 const all=[...document.querySelectorAll('.g')];
 /* In auto-hide mode, only the tab/window row remains interactive and painted. */
 const G=hm?all.filter(g=>g.parentElement&&g.parentElement.id==='r1'):all;
 G.forEach(lens);
 const B=G.map(g=>{const r=g.getBoundingClientRect();return [Math.round(r.left),Math.round(r.top),Math.round(r.width),Math.round(r.height)]});
 const R=parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--radius'))||22;
 $('#bd').style.clipPath="path('"+B.map(b=>rr(...b,R)).join('')+"')";
 const panelData=B.map(b=>b.join(',')).join(';');
 if(panelData!==lastPanels){lastPanels=panelData;cmd('panels',panelData)}
 const regions=B.map(b=>[b[0]-6,b[1]-6,b[2]+12,b[3]+14]);
 if(hm){const h=$('#hot').getBoundingClientRect();regions.push([Math.round(h.left),Math.round(h.top),Math.round(h.width),Math.round(h.height)])}
 const m=regions.map(b=>b.join(',')).join(';');
 if(m!==lastM){lastM=m;cmd('mask',m)}
}
function show(ms){document.body.classList.remove('hid');hm=false;clearTimeout(hideT);if(canHide)hideT=setTimeout(tryHide,ms||1600);fit()}
function tryHide(){
 if(document.activeElement===A)return hideT=setTimeout(tryHide,700);
 document.body.classList.add('hid');
 setTimeout(()=>{if(document.body.classList.contains('hid')){hm=true;fit()}},720)
}
$('#hot').addEventListener('pointerenter',()=>show());
addEventListener('resize',()=>requestAnimationFrame(fit));
function renderTabs(items,current,language){
 const T=$('#tabs'),existing=[...T.querySelectorAll('.tab')];
 for(let i=items.length;i<existing.length;i++)existing[i].remove();
 items.forEach((t,i)=>{
  let e=T.querySelector('.tab[data-index="'+i+'"]');
  if(!e){
   e=document.createElement('div');e.className='tab';e.dataset.index=i;
   const img=document.createElement('img'),label=document.createElement('span'),close=document.createElement('i');
   close.textContent='×';e.append(img,label,close);T.appendChild(e);
  }
  e.dataset.c='sel';e.dataset.a=i;e.dataset.index=i;
  const img=e.querySelector('img'),label=e.querySelector('span'),close=e.querySelector('i');
  const src=t.i||'';
  if(src&&img.getAttribute('src')!==src)img.setAttribute('src',src);
  label.textContent=t.t||(language==='en'?'New tab':'Nova aba');
  e.title=label.textContent;
  close.dataset.c='close';close.dataset.a=i;close.setAttribute('aria-label',language==='en'?'Close tab':'Fechar aba');
  e.classList.toggle('on',i===current);
 });
 const active=T.querySelector('.tab.on');
 if(active&&current!==lastActive){
  const left=active.offsetLeft-T.offsetLeft,right=left+active.offsetWidth;
  if(left<T.scrollLeft)T.scrollLeft=left;
  else if(right>T.scrollLeft+T.clientWidth)T.scrollLeft=right-T.clientWidth;
 }
 lastActive=current;
}
function S(st){document.documentElement.style.setProperty('--glass-alpha',String(Math.min(.25,Math.max(.08,Number(st.alpha??.08)))));A.placeholder=st.lang==='en'?'Search Google or enter URL':'Pesquisar no Google ou digitar URL';document.body.classList.toggle('nr',!st.refr);document.body.classList.toggle('bad',!!st.bad);document.documentElement.style.setProperty('--p',st.p);
 $('#bk').classList.toggle('off',!st.b);$('#fw').classList.toggle('off',!st.f);if(document.activeElement!==A)A.value=st.url;
 renderTabs(Array.isArray(st.tabs)?st.tabs:[],Number(st.cur)||0,st.lang||'pt-BR');
 const blank=!st.url,k=st.cur+'/'+st.tabs.length+'/'+(blank?'newtab':'page');canHide=!!st.auto;
 if(!st.auto){document.body.classList.remove('hid');hm=false;clearTimeout(hideT)}
 else if(k!==lastK){show(1800)}
 wasBlank=blank;lastK=k;
 requestAnimationFrame(()=>{const on=$('#tabs .tab.on');if(on){const L=$('#lens');L.style.left=on.offsetLeft+'px';L.style.width=on.offsetWidth+'px'}fit()})}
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
        # Keep the specular highlight static. A permanent 24 FPS panel repaint
        # can flicker on some Windows/QtWebEngine compositors and is not needed for glass.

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


def _windows_build_info():
    """Return the real Windows build from the registry, with RtlGetVersion fallback."""
    if sys.platform != "win32":
        return 0, 0, 0, 0
    try:
        import winreg
        key_path = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
        access = winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0)
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path, 0, access) as key:
            values = {}
            for name in ("CurrentBuildNumber", "CurrentBuild", "UBR", "ProductName"):
                try:
                    values[name] = winreg.QueryValueEx(key, name)[0]
                except OSError:
                    pass
        raw_build = values.get("CurrentBuildNumber", values.get("CurrentBuild", 0))
        build = int(raw_build)
        ubr = int(values.get("UBR", 0))
        if build:
            _logger.info("Windows version from registry: %s build %d.%d", values.get("ProductName", "Windows"), build, ubr)
            return 10, 0, build, ubr
    except Exception:
        _logger.exception("Could not read Windows CurrentBuild/UBR; trying RtlGetVersion")
    try:
        import ctypes
        class RTL_OSVERSIONINFOEXW(ctypes.Structure):
            _fields_ = [
                ("dwOSVersionInfoSize", ctypes.c_ulong),
                ("dwMajorVersion", ctypes.c_ulong),
                ("dwMinorVersion", ctypes.c_ulong),
                ("dwBuildNumber", ctypes.c_ulong),
                ("dwPlatformId", ctypes.c_ulong),
                ("szCSDVersion", ctypes.c_wchar * 128),
                ("wServicePackMajor", ctypes.c_ushort),
                ("wServicePackMinor", ctypes.c_ushort),
                ("wSuiteMask", ctypes.c_ushort),
                ("wProductType", ctypes.c_ubyte),
                ("wReserved", ctypes.c_ubyte),
            ]
        version = RTL_OSVERSIONINFOEXW()
        version.dwOSVersionInfoSize = ctypes.sizeof(version)
        rtl = ctypes.WinDLL("ntdll").RtlGetVersion
        rtl.argtypes = [ctypes.POINTER(RTL_OSVERSIONINFOEXW)]
        rtl.restype = ctypes.c_long
        status = int(rtl(ctypes.byref(version)))
        if status == 0:
            result = (int(version.dwMajorVersion), int(version.dwMinorVersion), int(version.dwBuildNumber), 0)
            _logger.info("Windows version from RtlGetVersion: %d.%d build %d", *result[:3])
            return result
        _logger.error("RtlGetVersion failed (NTSTATUS=0x%08X)", status & 0xFFFFFFFF)
    except Exception:
        _logger.exception("RtlGetVersion fallback failed")
    try:
        v = sys.getwindowsversion()
        return int(v.major), int(v.minor), int(v.build), 0
    except Exception:
        _logger.exception("All Windows version detection methods failed")
        return 0, 0, 0, 0


def _set_win32_accent(hwnd, state, gradient_abgr, label):
    """Set WCA_ACCENT_POLICY using only ctypes; ABGR's high byte is real opacity."""
    try:
        import ctypes
        from ctypes import wintypes
        class ACCENT_POLICY(ctypes.Structure):
            _fields_ = [
                ("AccentState", ctypes.c_int),
                ("AccentFlags", ctypes.c_int),
                ("GradientColor", ctypes.c_uint32),
                ("AnimationId", ctypes.c_int),
            ]
        class WINDOWCOMPOSITIONATTRIBDATA(ctypes.Structure):
            _fields_ = [
                ("Attribute", ctypes.c_int),
                ("Data", ctypes.c_void_p),
                ("SizeOfData", ctypes.c_size_t),
            ]
        policy = ACCENT_POLICY(int(state), 2, int(gradient_abgr), 0)
        data = WINDOWCOMPOSITIONATTRIBDATA(
            WCA_ACCENT_POLICY, ctypes.cast(ctypes.pointer(policy), ctypes.c_void_p), ctypes.sizeof(policy)
        )
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        fn = user32.SetWindowCompositionAttribute
        fn.argtypes = [wintypes.HWND, ctypes.POINTER(WINDOWCOMPOSITIONATTRIBDATA)]
        fn.restype = wintypes.BOOL
        ctypes.set_last_error(0)
        ok = bool(fn(wintypes.HWND(int(hwnd)), ctypes.byref(data)))
        if ok:
            _logger.info("%s returned TRUE (WCA_ACCENT_POLICY state=%d ABGR=0x%08X)", label, state, gradient_abgr)
        else:
            _logger.error("%s returned FALSE (GetLastError=%d, state=%d)", label, ctypes.get_last_error(), state)
        return ok
    except Exception:
        _logger.exception("%s could not be called", label)
        return False


def apply_windows_backdrop(hwnd, dark=True, window=None, backdrop="main"):
    """Use Win11 DWM system backdrops; fall back explicitly to translucent Win32 Acrylic/blur."""
    if sys.platform != "win32" or not hwnd:
        _logger.warning("Native backdrop unavailable (platform=%s, hwnd=%r)", sys.platform, hwnd)
        return False

    major, minor, build, ubr = _windows_build_info()
    dark = bool(dark)
    backdrop_type = DWMSBT_MAINWINDOW if backdrop == "main" else DWMSBT_TRANSIENTWINDOW  # MAINWINDOW=Mica; TRANSIENTWINDOW=Acrylic
    try:
        import ctypes
        from ctypes import wintypes
        hwnd_t = wintypes.HWND(int(hwnd))

        if build >= 22000:
            dwm = ctypes.WinDLL("dwmapi", use_last_error=True)
            fn = dwm.DwmSetWindowAttribute
            fn.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
            fn.restype = ctypes.c_long

            def set_dwm(attribute, value, name):
                native_value = ctypes.c_int(int(value))
                hr = int(fn(hwnd_t, int(attribute), ctypes.byref(native_value), ctypes.sizeof(native_value)))
                ok = (hr & 0xFFFFFFFF) == 0
                if ok:
                    _logger.info("%s succeeded (HRESULT=0x%08X, build=%d.%d)", name, hr & 0xFFFFFFFF, build, ubr)
                else:
                    _logger.error("%s failed (HRESULT=0x%08X, build=%d.%d)", name, hr & 0xFFFFFFFF, build, ubr)
                return ok

            set_dwm(DWMWA_USE_IMMERSIVE_DARK_MODE, 1 if dark else 0, "DWMWA_USE_IMMERSIVE_DARK_MODE")
            backdrop_ok = set_dwm(DWMWA_SYSTEMBACKDROP_TYPE, backdrop_type, "DWMWA_SYSTEMBACKDROP_TYPE")
            set_dwm(DWMWA_WINDOW_CORNER_PREFERENCE, DWMWCP_ROUND, "DWMWA_WINDOW_CORNER_PREFERENCE/DWMWCP_ROUND")
            if backdrop_ok:
                _logger.info("Native DWM backdrop ACTIVE: %s (type=%d)", "MAINWINDOW/Mica" if backdrop_type == 2 else "TRANSIENTWINDOW/Acrylic", backdrop_type)
                if window is not None:
                    window._harpye_native_backdrop = ("dwm", backdrop_type)
                return True
            _logger.warning("DWM system backdrop was rejected; falling back to WCA Acrylic/blur.")

        # Windows 10 / unsupported DWM builds: AccentPolicy color uses ABGR, alpha 0x66
        # so the material stays translucent instead of becoming an opaque painted panel.
        accent_abgr = 0x66181818 if dark else 0x66F4F4F4
        acrylic_state = ACCENT_ENABLE_ACRYLICBLURBEHIND if build >= 17134 else ACCENT_ENABLE_BLURBEHIND  # ACCENT_ENABLE_ACRYLICBLURBEHIND / BLURBEHIND
        if _set_win32_accent(hwnd, acrylic_state, accent_abgr, "SetWindowCompositionAttribute Acrylic/blur"):
            if window is not None:
                window._harpye_native_backdrop = ("wca", acrylic_state)
            return True
        if acrylic_state == ACCENT_ENABLE_ACRYLICBLURBEHIND:
            _logger.warning("WCA Acrylic failed; retrying ACCENT_ENABLE_BLURBEHIND.")
            if _set_win32_accent(hwnd, ACCENT_ENABLE_BLURBEHIND, 0x55181818 if dark else 0x55F4F4F4, "SetWindowCompositionAttribute blur fallback"):
                if window is not None:
                    window._harpye_native_backdrop = ("wca", 3)
                return True

        _logger.error("All native backdrop paths failed on Windows build %d.%d; no native glass is active.", build, ubr)
        return False
    except Exception:
        _logger.exception("Native Windows backdrop initialization failed (build=%d.%d)", build, ubr)
        return False


def remove_windows_backdrop(hwnd, window=None):
    """Remove AccentPolicy and reset DWM backdrop; every Win32 return is logged."""
    if sys.platform != "win32" or not hwnd:
        _logger.warning("Cannot remove native backdrop (platform=%s, hwnd=%r)", sys.platform, hwnd)
        return False
    accent_ok = _set_win32_accent(hwnd, 0, 0x00000000, "Remove SetWindowCompositionAttribute accent")
    dwm_ok = False
    try:
        import ctypes
        from ctypes import wintypes
        dwm = ctypes.WinDLL("dwmapi", use_last_error=True)
        fn = dwm.DwmSetWindowAttribute
        fn.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
        fn.restype = ctypes.c_long
        value = ctypes.c_int(DWMSBT_NONE)  # DWMSBT_NONE
        hr = int(fn(wintypes.HWND(int(hwnd)), DWMWA_SYSTEMBACKDROP_TYPE, ctypes.byref(value), ctypes.sizeof(value)))
        dwm_ok = (hr & 0xFFFFFFFF) == 0
        if dwm_ok:
            _logger.info("Reset DWMWA_SYSTEMBACKDROP_TYPE to DWMSBT_NONE (HRESULT=0x%08X)", hr & 0xFFFFFFFF)
        else:
            _logger.warning("Reset DWMWA_SYSTEMBACKDROP_TYPE unsupported/failed (HRESULT=0x%08X)", hr & 0xFFFFFFFF)
    except Exception:
        _logger.exception("Could not reset DWM system backdrop")
    if window is not None:
        window._harpye_native_backdrop = None
    return accent_ok or dwm_ok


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
        s._prof = QWebEngineProfile(s); s.setPage(Page(s._prof, win, s)); s.page().setBackgroundColor(QColor(Qt.GlobalColor.transparent))
        # The 150 ms UI timer must not call S()/B() before the HTML script has finished loading.
        s._html_ready = False
        s.loadFinished.connect(s._html_loaded)
        s.setHtml(HTML); s.show(); s.raise_()
        s.prev, s.mar = None, None; s._last_snap = 0.0
        s.timer = QTimer(s); s.timer.timeout.connect(s.tick); s.timer.start(150)

    def _html_loaded(s, ok):
        s._html_ready = bool(ok)
        s.last = ""                                  # force first state sync after JS functions exist
        if not ok:
            print("[Harpye Glass] ERROR Chrome overlay HTML failed to load; JS state sync paused.", file=sys.stderr)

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
        n = 500 if s.cur_h <= 64 else 220                                          # idle polling with only the tab row visible
        if s.timer.interval() != n: s.timer.setInterval(n)
        if not v or not s.isVisible() or w.isMinimized() or not s._html_ready: return
        st = {"tabs": [{"t": w.tabs.tabText(i), "i": s.png(w.tabs.tabIcon(i))} for i in range(w.tabs.count())],
              "cur": w.tabs.currentIndex(), "url": w.bar.text(), "p": w.prog.value(), "bad": bool(w.bar.property("bad")), "alpha": w.glass_alpha(), "lang": w.glass_language(),
              "b": v.history().canGoBack(), "f": v.history().canGoForward(), "auto": w.glass_auto(), "refr": w.glass_refract()}
        j = json.dumps(st)
        if j != s.last: s.last = j; s.page().runJavaScript(f"S({j})")
        sig = (j, int(v.page().scrollPosition().y()), v.width())
        hidden = s.cur_h <= 64                                 # address row hidden; tabs remain visible
        settled = sig == s.prev; s.prev = sig                     # snapshot only after scrolling / loading settles
        if w.glass_auto() and not hidden and ((settled and sig != s.sig) or (w.glass_live() and time.monotonic() - s._last_snap >= .35)):
            s.sig = sig; s._last_snap = time.monotonic(); s.snap(v)

    def snap(s, v):                                            # page strip under the bars -> overlay backdrop
        if not s._html_ready: return
        pm = v.grab(QRect(0, 0, v.width(), s.H))
        if pm.isNull(): return
        small = pm.scaledToWidth(max(320, v.width() // 3), Qt.TransformationMode.SmoothTransformation)      # it ends up blurred anyway
        lum = small.toImage().scaled(1, 1, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).pixelColor(0, 0).lightness()
        ba = QByteArray(); b = QBuffer(ba); b.open(QIODevice.OpenModeFlag.WriteOnly); small.save(b, "JPG", 72)
        s.page().runJavaScript(f"B('data:image/jpeg;base64,{bytes(ba.toBase64()).decode()}',{lum})")
