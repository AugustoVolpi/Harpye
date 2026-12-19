"""Offline smoke test for transparent QWebEngineView input and scrolling."""
import os
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox --disable-gpu")

from PyQt6.QtCore import QCoreApplication, QEventLoop, QPoint, QPointF, Qt, QTimer
from PyQt6.QtGui import QColor, QWheelEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication
from PyQt6.QtWebEngineWidgets import QWebEngineView


def js_value(page, script, timeout_ms=8000):
    loop = QEventLoop()
    result = {"value": None}
    page.runJavaScript(script, lambda value: (result.update(value=value), loop.quit()))
    QTimer.singleShot(timeout_ms, loop.quit)
    loop.exec()
    return result["value"]


def main():
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts, True)
    print("[interaction] create QApplication", flush=True)
    app = QApplication([])
    print("[interaction] create QWebEngineView", flush=True)
    view = QWebEngineView()
    view.page().renderProcessTerminated.connect(lambda status, code: print(f"[interaction] renderer terminated: {status} {code}", flush=True))
    view.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    view.setStyleSheet("background:transparent;border:0")
    view.page().setBackgroundColor(QColor(Qt.GlobalColor.transparent))
    html = """<!doctype html><meta charset=utf-8>
    <html><body style='margin:0;height:2600px;font:16px sans-serif'>
      <input id='probe' style='margin:16px;width:280px;height:34px' />
      <div id='scroller' style='margin:16px;width:300px;height:140px;overflow:auto;border:1px solid'>
        <div style='height:1100px;background:linear-gradient(white,lightblue)'>Scroll test</div>
      </div>
      <div style='height:1400px'>Page scroll target</div>
    </body></html>"""
    view.resize(640, 480)
    view.show()
    loaded = {"ok": False}
    loop = QEventLoop()
    view.loadFinished.connect(lambda ok: (loaded.update(ok=bool(ok)), loop.quit()))
    print("[interaction] load local HTML", flush=True)
    view.setHtml(html)
    QTimer.singleShot(15000, loop.quit)
    loop.exec()
    print(f"[interaction] loadFinished={loaded['ok']}", flush=True)
    assert loaded["ok"], "QWebEngine test page did not load"

    print("[interaction] mouse click input", flush=True)
    QTest.mouseClick(view, Qt.MouseButton.LeftButton, pos=QPoint(70, 34))
    QTest.keyClicks(view, "glass-ok")
    QTest.qWait(350)
    print("[interaction] inspect focus and typed value", flush=True)
    focus = js_value(view.page(), "document.activeElement.id")
    value = js_value(view.page(), "document.getElementById('probe').value")
    assert focus == "probe", f"Mouse click did not focus the HTML input (active={focus!r})"
    assert value == "glass-ok", f"Keyboard input was not delivered (value={value!r})"

    print("[interaction] dispatch mouse wheel", flush=True)
    point = QPoint(180, 110)
    global_point = view.mapToGlobal(point)
    wheel = QWheelEvent(
        QPointF(point), QPointF(global_point), QPoint(0, 0), QPoint(0, -120),
        Qt.MouseButtons(), Qt.KeyboardModifiers(), Qt.ScrollPhase.ScrollUpdate, False
    )
    QApplication.sendEvent(view.viewport(), wheel)
    QTest.qWait(350)
    scrolled = js_value(view.page(), "document.getElementById('scroller').scrollTop")
    page_scroll = js_value(view.page(), "window.scrollY")
    assert (scrolled or 0) > 0 or (page_scroll or 0) > 0, "Mouse wheel did not scroll the web content"

    print("[interaction] verify transparent page background", flush=True)
    assert view.page().backgroundColor().alpha() == 0, "QWebEngine page background is not transparent"
    view.close()
    app.processEvents()
    print("QWebEngine transparent background, click, focus, keyboard and wheel-scroll OK", flush=True)


if __name__ == "__main__":
    main()
