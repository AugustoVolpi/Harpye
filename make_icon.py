# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Augusto Volpi
"""Renders the Harpye logo (taken from harpye.py) into harpye.ico for the .exe."""
import os, ast
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from pathlib import Path
from PyQt6.QtCore import Qt, QByteArray, QRectF
from PyQt6.QtGui import QGuiApplication, QImage, QPainter, QColor
from PyQt6.QtSvg import QSvgRenderer

src = ast.parse(Path(__file__).with_name("harpye.py").read_text(encoding="utf-8"))
logo = next(ast.literal_eval(n.value) for n in src.body
            if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "LOGO")
app = QGuiApplication([])
img = QImage(256, 256, QImage.Format.Format_ARGB32); img.fill(0)
p = QPainter(img); p.setRenderHint(QPainter.RenderHint.Antialiasing)
p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor("#0f1115")); p.drawRoundedRect(0, 0, 256, 256, 56, 56)
QSvgRenderer(QByteArray(logo.encode())).render(p, QRectF(36, 36, 184, 184)); p.end()
if not img.save("harpye.ico"): raise SystemExit("Could not write harpye.ico")
print("harpye.ico created")

# ---- installer wizard artwork (left banner + small header image) ----
from PyQt6.QtGui import QLinearGradient, QBrush, QFont
def wiz(w, h, path, banner=True):
    im = QImage(w, h, QImage.Format.Format_RGB32); p = QPainter(im)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    g = QLinearGradient(0, 0, 0, h); g.setColorAt(0, QColor("#2a2150")); g.setColorAt(1, QColor("#0f1115"))
    p.fillRect(0, 0, w, h, QBrush(g)); r = QSvgRenderer(QByteArray(logo.encode()))
    if banner:
        s = w * 0.58; top = h * 0.26; r.render(p, QRectF((w - s) / 2, top, s, s))
        f = QFont("Segoe UI", max(8, int(w * 0.085))); f.setWeight(QFont.Weight.Light)
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, w * 0.035); p.setFont(f); p.setPen(QColor("#e7e9ee"))
        p.drawText(QRectF(0, top + s + h * 0.03, w, h * 0.09), Qt.AlignmentFlag.AlignCenter, "HARPYE")
    else:
        s = min(w, h) * 0.8; r.render(p, QRectF((w - s) / 2, (h - s) / 2, s, s))
    p.end(); im.convertToFormat(QImage.Format.Format_RGB888).save(path)
for n, (a, b) in {"wizard.bmp": (164, 314), "wizard_2x.bmp": (328, 604)}.items(): wiz(a, b, n)
for n, (a, b) in {"wizard_small.bmp": (55, 55), "wizard_small_2x.bmp": (110, 106)}.items(): wiz(a, b, n, False)
print("wizard images created")
