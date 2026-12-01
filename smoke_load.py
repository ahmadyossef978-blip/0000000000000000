#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""اختبار تحميل صفحة حقيقية عبر Qt WebEngine (offscreen) دون شاشة."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")
os.environ.setdefault(
    "QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox --disable-gpu --disable-software-rasterizer"
)

from PySide6.QtCore import QTimer, QUrl  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from browser import BrowserWindow, normalize_url  # noqa: E402

url = sys.argv[1] if len(sys.argv) > 1 else "https://www.youtube.com"

app = QApplication(sys.argv)
win = BrowserWindow()
view = win.current_view()

state = {"ok": None}

def on_finished(ok: bool) -> None:
    state["ok"] = ok
    app.quit()

view.loadFinished.connect(on_finished)
target = normalize_url(url)
print("loading:", target.toString())
view.setUrl(target)
QTimer.singleShot(30000, app.quit)  # timeout
app.exec()

print("loadFinished ok =", state["ok"])
print("final url =", view.url().toString())
print("title =", view.title())
print("history back?", view.history().canGoBack())
print("LOAD-OK" if state["ok"] else "LOAD-FAILED")
