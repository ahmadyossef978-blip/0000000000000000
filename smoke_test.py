#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""اختبار تشغيل سريع (offscreen) للتحقق من الواجهة والـ APIs دون شاشة."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox")

from PySide6.QtWidgets import QApplication  # noqa: E402
from PySide6.QtWebEngineCore import (  # noqa: E402
    QWebEngineDownloadRequest,
    QWebEngineNewWindowRequest,
    QWebEnginePage,
    QWebEngineProfile,
)

app = QApplication(sys.argv)

page_attrs = [a for a in dir(QWebEnginePage) if "indow" in a or "ewWindow" in a or "evTool" in a]
print("QWebEnginePage window-related:", page_attrs)
print("has newWindowRequested:", hasattr(QWebEnginePage, "newWindowRequested"))
print("has windowCloseRequested:", hasattr(QWebEnginePage, "windowCloseRequested"))
print("has setDevToolsPage:", hasattr(QWebEnginePage, "setDevToolsPage"))
print("has linkHovered:", hasattr(QWebEnginePage, "linkHovered"))
print("has isLoading:", hasattr(QWebEnginePage, "isLoading"))
prof_attrs = [a for a in dir(QWebEngineProfile) if "ownload" in a or "ookie" in a or "ath" in a]
print("QWebEngineProfile:", prof_attrs)
print("DownloadRequest methods:", [a for a in dir(QWebEngineDownloadRequest) if not a.startswith("_")][:60])
print("QWebEngineNewWindowRequest:", [a for a in dir(QWebEngineNewWindowRequest) if not a.startswith("_")])

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from browser import BrowserWindow, normalize_url  # noqa: E402

win = BrowserWindow()
win.new_tab()
app.processEvents()
print("tabs:", win.tabs.count())
print("current view type:", type(win.current_view()).__name__)

# اختبار تطبيع العناوين
for sample in [
    "example.com", "www.example.com", "https://example.com/x", "http://localhost:8000",
    "localhost", "127.0.0.1:9000", "C:\\Temp\\x.html", "كلمة بحث", "hello world",
    "about:blank", "file:///C:/x.html", "//example.com", "192.168.0.1",
]:
    print(repr(sample), "->", normalize_url(sample).toString())

print("SMOKE-OK")
