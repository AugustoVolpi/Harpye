# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Augusto Volpi
"""Harpye developer mode (password gate) - RAM / GPU stress tools + live system RAM.
Loaded lazily (only when opened), so it costs nothing at startup. The password is only a UI gate, not security."""
import gc, sys, time, hmac, hashlib, ctypes
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QFormLayout, QLabel, QPushButton, QSpinBox, QInputDialog,
                             QLineEdit, QMessageBox, QProgressBar)

_HASH = "0cf4b3fbdcb84810dfb47fa2f6e8b28ce2c852130b2d2795b5e4daf061a44244"      # sha256 of the password
HOLD = []             # memory deliberately held by the RAM test (64 MB blocks)
_fail = [0, 0.0]      # wrong-password counter / lockout deadline

GPU_HTML = r"""<!doctype html><title>Harpye GPU stress</title><meta name=color-scheme content=dark>
<style>html,body{margin:0;background:#0f1115;color:#e7e9ee;font:14px system-ui}canvas{position:fixed;inset:0;width:100%;height:100%}
#h{position:fixed;left:16px;top:16px;z-index:2;padding:10px 14px;border-radius:12px;background:rgba(0,0,0,.65);font-variant-numeric:tabular-nums}</style>
<canvas id=c></canvas><div id=h>iniciando...</div><script>
const LV=@LV@,SECS=@SECS@,N=300,c=document.getElementById('c'),h=document.getElementById('h');
c.width=Math.min(innerWidth,1280);c.height=Math.min(innerHeight,720);
const gl=c.getContext('webgl');if(!gl){h.textContent='WebGL indisponivel (GPU desativada nas configuracoes?)';throw 0}
const sh=(t,s)=>{const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);return o},pr=gl.createProgram();
gl.attachShader(pr,sh(gl.VERTEX_SHADER,'attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}'));
gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,`precision highp float;uniform float t;uniform vec2 r;void main(){vec2 z=gl_FragCoord.xy/r*3.-1.5;float a=0.;for(int i=0;i<${N};i++){z=vec2(z.x*z.x-z.y*z.y,2.*z.x*z.y)+vec2(.285+.01*sin(t),.01);a+=exp(-length(z));}gl_FragColor=vec4(sin(a*.1+t),sin(a*.13),cos(a*.07),1.);}`));
gl.linkProgram(pr);gl.useProgram(pr);
const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,-1,1,1,1]),gl.STATIC_DRAW);
const L=gl.getAttribLocation(pr,'a');gl.enableVertexAttribArray(L);gl.vertexAttribPointer(L,2,gl.FLOAT,false,0,0);
const T=gl.getUniformLocation(pr,'t');gl.uniform2f(gl.getUniformLocation(pr,'r'),c.width,c.height);
let t0=performance.now(),last=t0,f0=t0,fr=0,run=true;const px=new Uint8Array(4);
function loop(now){if(!run)return;const dt=now-last;last=now;
 if(dt>1500){run=false;h.textContent='PARADO: um quadro levou '+Math.round(dt)+' ms (protecao contra travamento da GPU)';return}
 for(let i=0;i<LV;i++){gl.uniform1f(T,(now+i*7)/1000);gl.drawArrays(gl.TRIANGLE_STRIP,0,4)}
 gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,px);fr++;
 if(now-f0>500){h.textContent=`GPU stress | nivel ${LV} (${LV} passes) | ${(fr*1000/(now-f0)).toFixed(1)} FPS | ${((now-t0)/1000).toFixed(0)}/${SECS}s`;fr=0;f0=now}
 if((now-t0)/1000>=SECS){run=false;h.textContent+=' | concluido';return}
 requestAnimationFrame(loop)}
requestAnimationFrame(loop);</script>"""

RAM_HTML = r"""<!doctype html><title>Harpye RAM stress</title><meta name=color-scheme content=dark>
<body style="margin:0;display:grid;place-items:center;height:100vh;background:#0f1115;color:#e7e9ee;font:16px system-ui"><div id=h></div><script>
const MB=@MB@,a=[];let n=0;const h=document.getElementById('h');
(function step(){if(n>=MB){h.textContent='Alocado '+n+' MB nesta aba (mantido). Feche a aba para liberar.';return}
 const b=new Uint8Array(32<<20);for(let i=0;i<b.length;i+=4096)b[i]=1;a.push(b);n+=32;h.textContent='Alocando... '+n+' / '+MB+' MB';setTimeout(step,30)})()</script>"""


def sysmem():
    """(used_mb, total_mb, avail_mb) of physical RAM, or None."""
    try:
        if sys.platform == "win32":
            class MS(ctypes.Structure):
                _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("tot", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong),
                            ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong), ("tv", ctypes.c_ulonglong),
                            ("av2", ctypes.c_ulonglong), ("ae", ctypes.c_ulonglong)]
            m = MS(); m.l = ctypes.sizeof(m); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); tot, av = m.tot, m.av
        else:
            d = dict(l.split(":") for l in open("/proc/meminfo"))
            tot, av = int(d["MemTotal"].split()[0]) * 1024, int(d["MemAvailable"].split()[0]) * 1024
        return (tot - av) >> 20, tot >> 20, av >> 20
    except Exception:
        return None


def cap():                                        # never use more than 60% of what is free right now
    m = sysmem()
    return max(64, (m[2] * 6 // 10) // 64 * 64) if m else 1024


class Dev(QDialog):
    def __init__(s, win):
        super().__init__(win); s.win, s.todo = win, 0
        s.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose); s.setWindowTitle("Modo desenvolvedor"); s.resize(460, 440)
        f = QFormLayout(); lay = QVBoxLayout(s); lay.addLayout(f)
        s.sys = QLabel(); s.bar = QProgressBar(textVisible=False, maximum=100)
        s.bar.setStyleSheet("QProgressBar{min-height:10px;max-height:10px;border-radius:5px;background:rgba(128,128,128,70)}"
                            "QProgressBar::chunk{border-radius:5px;background:#8b7bff}")
        f.addRow("RAM do sistema", s.sys); f.addRow("", s.bar)
        f.addRow(QLabel("<b>Estresse de RAM</b>"))
        s.ram = QSpinBox(); s.ram.setRange(64, cap()); s.ram.setSingleStep(64); s.ram.setValue(min(512, cap())); s.ram.setSuffix(" MB")
        f.addRow("Quantidade", s.ram)
        b1 = QPushButton("Alocar no Harpye (Python)"); b1.clicked.connect(s.alloc); f.addRow(b1)
        b2 = QPushButton("Abrir aba que consome RAM (navegador)"); b2.clicked.connect(s.ram_tab); f.addRow(b2)
        b3 = QPushButton("Liberar memória retida"); b3.clicked.connect(s.free); f.addRow(b3)
        s.held = QLabel(); f.addRow("Retido", s.held)
        f.addRow(QLabel("<b>Estresse de GPU</b>"))
        s.lv = QSpinBox(); s.lv.setRange(1, 10); s.lv.setValue(3); f.addRow("Nível (1-10)", s.lv)
        s.secs = QSpinBox(); s.secs.setRange(5, 300); s.secs.setValue(30); s.secs.setSuffix(" s"); f.addRow("Duração", s.secs)
        b4 = QPushButton("Iniciar teste de GPU (nova aba)"); b4.clicked.connect(s.gpu); f.addRow(b4)
        b5 = QPushButton("Abrir diagnóstico de vídeo (chrome://gpu)"); b5.clicked.connect(lambda: win.tab("chrome://gpu")); f.addRow(b5)
        w = QLabel("Testes de estresse podem deixar o PC lento ou travar. Salve seu trabalho antes.\n"
                   "Proteções: sempre sobra 1 GB livre, RAM limitada a 60% do livre, GPU para sozinha.")
        w.setWordWrap(True); lay.addWidget(w)
        c = QPushButton("Fechar"); c.clicked.connect(s.close); lay.addWidget(c)
        s.t = QTimer(s); s.t.timeout.connect(s.tick); s.t.start(1000); s.tick()

    def tick(s):
        m = sysmem(); s.held.setText(f"{len(HOLD) * 64} MB")
        if m: s.sys.setText(f"{m[0] / 1024:.1f} / {m[1] / 1024:.1f} GB ({100 * m[0] // m[1]}%)"); s.bar.setValue(100 * m[0] // m[1])
        else: s.sys.setText("indisponível")

    def alloc(s):
        s.todo = min(s.ram.value(), cap()) // 64; s.chunk_t = QTimer(s); s.chunk_t.timeout.connect(s.chunk); s.chunk_t.start(20)

    def chunk(s):
        m = sysmem()
        if s.todo <= 0 or (m and m[2] < 1024): s.chunk_t.stop(); return          # keep 1 GB free no matter what
        s.todo -= 1; HOLD.append(bytearray([0xA5]) * (64 << 20)); s.tick()

    def free(s): HOLD.clear(); gc.collect(); s.tick()

    def ram_tab(s):
        s.win.tab("about:blank").setHtml(RAM_HTML.replace("@MB@", str(min(s.ram.value(), cap()) // 32 * 32)))

    def gpu(s):
        s.win.tab("about:blank").setHtml(GPU_HTML.replace("@LV@", str(s.lv.value())).replace("@SECS@", str(s.secs.value())))


def open_dev(win):
    d = getattr(win, "_dev", None)
    if d is not None and d.isVisible(): d.raise_(); return
    if time.time() < _fail[1]: QMessageBox.warning(win, "Modo desenvolvedor", "Muitas tentativas. Aguarde 1 minuto."); return
    pw, ok = QInputDialog.getText(win, "Modo desenvolvedor", "Senha:", QLineEdit.EchoMode.Password)
    if not ok: return
    if not hmac.compare_digest(hashlib.sha256(pw.encode()).hexdigest(), _HASH):
        _fail[0] += 1
        if _fail[0] >= 3: _fail[0], _fail[1] = 0, time.time() + 60
        QMessageBox.warning(win, "Modo desenvolvedor", "Senha incorreta."); return
    win._dev = Dev(win); win._dev.show()
