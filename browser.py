#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Real Browser — متصفح ويب حقيقي مستقل (standalone).

مبني على Qt WebEngine (Chromium) عبر PySide6 — ليس وكيلاً/بروكسي، ولا iframe.
يحمّل ويعرض أي موقع مباشرة بمحرك عرض Chromium حقيقي مع:

  - تبويبات (Tabs) قابلة للإغلاق والسحب، وفتح الروابط في تبويب جديد.
  - شريط عنوان + بحث (غير-URL → محرك بحث)، وزر «اذهب».
  - تنقّل: رجوع / تقدّم / تحديث / إيقاف / رئيسية.
  - شريط تقدّم التحميل + شريط حالة + عنوان الصفحة + الرابط عند التمرير.
  - اختصارات لوحة المفاتيح، وتكبير/تصغير الصفحة، وأدوات المطور (F12).
  - تنزيلات حقيقية إلى مجلد Downloads.
  - كوكيز/تخزين محلي/ذاكرة مؤقتة عبر ملف تعريف Qt WebEngine دائم.

التشغيل:
    python browser.py

متغيّرات بيئة اختيارية:
    REALBROWSER_SEARCH_URL   قالب محرك البحث ({query}) — افتراضي DuckDuckGo.
    REALBROWSER_HOME         الصفحة الرئيسية للتبويب الجديد (افتراضي: صفحة مدمجة).
    REALBROWSER_DOWNLOADS    مجلد التنزيلات (افتراضي ~/Downloads).
"""

from __future__ import annotations

import os
import re
import socket
import sys
import urllib.parse

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QStatusBar,
    QTabWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView

# --------------------------------------------------------------------------
# الإعدادات
# --------------------------------------------------------------------------

APP_NAME = "RealBrowser"
APP_TITLE = "متصفح حقيقي"
HOME_TITLE = "صفحة جديدة"
ABOUT_URL = "about:blank"

SEARCH_URL = os.environ.get("REALBROWSER_SEARCH_URL", "https://duckduckgo.com/?q={query}")
HOME_URL_ENV = os.environ.get("REALBROWSER_HOME", "").strip()
DOWNLOADS_DIR = os.environ.get(
    "REALBROWSER_DOWNLOADS", os.path.join(os.path.expanduser("~"), "Downloads")
)

# المخططات الصريحة (scheme:...) التي نمرّرها كما هي
SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.\-]*:")
# اسم نطاق (example.com، example.com:8080/path) أو localhost
DOMAIN_RE = re.compile(
    r"^(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}(?::\d+)?(?:[/?#].*)?$"
    r"|^localhost(?::\d+)?(?:[/?#].*)?$",
    re.I,
)
IP_RE = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?(?:[/?#].*)?$")
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1", "[::1]")

# --------------------------------------------------------------------------
# صفحة البداية (Home) المدمجة
# --------------------------------------------------------------------------

HOME_HTML = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>صفحة جديدة</title>
<style>
  :root { color-scheme: light dark; }
  * { box-sizing: border-box; }
  body { margin:0; min-height:100vh; display:flex; flex-direction:column;
         align-items:center; justify-content:center; gap:1.5rem;
         font-family:"Segoe UI", Tahoma, Arial, sans-serif;
         background:#0f172a; color:#e5e7eb; padding:2rem; }
  h1 { margin:0; font-size:2.2rem; font-weight:800; color:#93c5fd; }
  p.sub { margin:0; color:#94a3b8; }
  form { width:min(640px, 90vw); }
  input { width:100%; padding:.9rem 1.1rem; border-radius:999px; border:1px solid #334155;
          background:#1e293b; color:#f9fafb; font-size:1.05rem; outline:none; text-align:inherit; }
  input:focus { border-color:#2563eb; box-shadow:0 0 0 3px rgba(37,99,235,.35); }
  .links { display:flex; flex-wrap:wrap; gap:.5rem; justify-content:center; max-width:700px; }
  .links a { background:#1e293b; border:1px solid #334155; border-radius:999px; padding:.35rem .9rem;
             color:#cbd5e1; text-decoration:none; font-size:.9rem; }
  .links a:hover { border-color:#2563eb; color:#fff; }
  .hint { color:#64748b; font-size:.8rem; }
  kbd { background:#1e293b; border:1px solid #334155; border-radius:.3rem; padding:.1rem .4rem; }
</style>
</head>
<body>
  <h1>متصفح حقيقي</h1>
  <p class="sub">اكتب رابط موقع أو ابحث…</p>
  <form action="https://duckduckgo.com/" method="get" autocomplete="off">
    <input type="text" name="q" placeholder="ابحث أو أدخل عنوان موقع" autofocus dir="auto">
  </form>
  <div class="links">
    <a href="https://www.google.com">Google</a>
    <a href="https://www.wikipedia.org">Wikipedia</a>
    <a href="https://www.youtube.com">YouTube</a>
    <a href="https://github.com">GitHub</a>
    <a href="https://duckduckgo.com">DuckDuckGo</a>
  </div>
  <p class="hint">
    <kbd>Ctrl</kbd>+<kbd>T</kbd> تبويب جديد · <kbd>Ctrl</kbd>+<kbd>L</kbd> شريط العنوان ·
    <kbd>Ctrl</kbd>+<kbd>W</kbd> إغلاق · <kbd>F5</kbd> تحديث · <kbd>F12</kbd> أدوات المطور
  </p>
</body>
</html>
"""

# --------------------------------------------------------------------------
# تطبيع العناوين: رابط → رابط، أو استعلام بحث → محرك بحث
# --------------------------------------------------------------------------

def normalize_url(text: str) -> QUrl:
    """يحوّل مدخل المستخدم إلى QUrl صالح، أو استعلام بحث إلى محرك البحث."""
    t = (text or "").strip()
    if not t:
        return QUrl(ABOUT_URL)

    low = t.lower()

    # ملف محلي على القرص (Windows C:\... أو C:/... أو /path أو ./x)
    # (يُفحص قبل مخطط URL، لأن "C:" قد تُظنّ مخططًا)
    is_win_drive = bool(re.match(r"^[a-zA-Z]:[\\/]", t))
    if is_win_drive or os.path.exists(t) or t.startswith(("~/", "./", "../", "\\")):
        p = os.path.abspath(os.path.expanduser(t))
        return QUrl.fromLocalFile(p)

    # مخطط صريح (http://, https://, file://, about:, view-source:, data:, ...)
    if SCHEME_RE.match(t) or low.startswith("about:"):
        return QUrl(t)

    # نسبي بروتوكولي //example.com
    if t.startswith("//"):
        return QUrl("https:" + t)

    # www.example.com
    if low.startswith("www."):
        return QUrl("https://" + t)

    # اسم نطاق أو localhost
    if DOMAIN_RE.match(t):
        scheme = "http" if low.startswith(LOCAL_HOSTS) else "https"
        return QUrl(scheme + "://" + t)

    # عنوان IP (v4) — افتراضيًا http للشبكات المحلية
    if IP_RE.match(t):
        return QUrl("http://" + t)

    # localhost صريح بلا مخطط
    if low.startswith("localhost"):
        return QUrl("http://" + t)

    # وإلا: استعلام بحث
    query = urllib.parse.quote_plus(t)
    template = SEARCH_URL if "{query}" in SEARCH_URL else (SEARCH_URL + "{query}")
    return QUrl(template.replace("{query}", query))


def short_title(title: str, fallback: str = HOME_TITLE, limit: int = 32) -> str:
    t = (title or "").strip() or fallback
    return t if len(t) <= limit else t[: limit - 1].rstrip() + "…"


def _host_is_ip(host: str) -> bool:
    """هل اسم المضيف عنوان IP صريح (v4 أو v6)؟"""
    h = (host or "").strip().strip("[]")
    try:
        socket.inet_pton(socket.AF_INET, h)
        return True
    except OSError:
        pass
    try:
        socket.inet_pton(socket.AF_INET6, h)
        return True
    except OSError:
        return False


def url_to_ip(url: QUrl) -> QUrl:
    """
    يحوّل مضيف رابط http/https من اسم نطاق إلى عنوان IP (DNS)،
    مع الحفاظ على المخطط والمنفذ والمسار والاستعلام والجزء وبيانات المستخدم.
    عند تعذّر الحل أو كان المضيف IP صريحًا، يُرجع نسخة من الرابط كما هو.

    ملاحظة صادقة: التصفح عبر IP بدل النطاق قد يكسر شهادات TLS (الشهادة للاسم لا لـ IP)
    والمواقع التي تعتمد على virtual hosting (Host). هذا وضع اختياري.
    """
    if url.scheme().lower() not in ("http", "https"):
        return QUrl(url)
    host = url.host()
    if not host or _host_is_ip(host):
        return QUrl(url)

    scheme = url.scheme().lower()
    default_port = 443 if scheme == "https" else 80
    try:
        port = url.port()
    except Exception:
        port = -1
    query_port = port if (port and port > 0) else default_port

    try:
        infos = socket.getaddrinfo(host, query_port, proto=socket.IPPROTO_TCP)
    except OSError:
        return QUrl(url)

    ipv4 = [i[4][0] for i in infos if i[0] == socket.AF_INET]
    ipv6 = [i[4][0].split("%", 1)[0] for i in infos if i[0] == socket.AF_INET6]
    chosen = (ipv4 or ipv6 or [None])[0]
    if not chosen:
        return QUrl(url)

    new = QUrl(url)
    try:
        new.setHost(chosen)
    except Exception:
        return QUrl(url)
    return new


# --------------------------------------------------------------------------
# نافذة المتصفح
# --------------------------------------------------------------------------

class BrowserWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        self.resize(1280, 800)

        self._devtools_windows: list[QWebEngineView] = []

        # وضع «فتح المواقع عبر IP»: تحويل اسم النطاق إلى عنوان IP قبل التحميل.
        # افتراضيًا مُفعّل حسب الطلب؛ يمكن تعطيله بـ REALBROWSER_OPEN_BY_IP=0 أو Ctrl+Shift+I.
        self.open_by_ip = os.environ.get("REALBROWSER_OPEN_BY_IP", "1").lower() not in (
            "0", "false", "no", "off"
        )

        # ---- ملف تعريف دائم (كوكيز + تخزين محلي + كاش) ----
        self.profile = QWebEngineProfile(APP_NAME, self)
        storage = os.path.join(os.path.expanduser("~"), ".real_browser")
        try:
            os.makedirs(os.path.join(storage, "cache"), exist_ok=True)
            self.profile.setPersistentStoragePath(os.path.join(storage, "data"))
            self.profile.setCachePath(os.path.join(storage, "cache"))
            self.profile.setPersistentCookiesPolicy(
                QWebEngineProfile.PersistentCookiesPolicy.AllowPersistentCookies
            )
        except Exception:
            pass
        # ملف التعريف الافتراضي أيضًا يُستخدم لبعض الميزات؛ نوصّل التنزيلات له.
        try:
            QWebEngineProfile.defaultProfile().downloadRequested.connect(self._on_download)
        except Exception:
            pass
        try:
            self.profile.downloadRequested.connect(self._on_download)
        except Exception:
            pass

        self._build_ui()
        self._install_shortcuts()

        self.new_tab()

    # ------------------------------- الواجهة -------------------------------
    def _build_ui(self) -> None:
        central = QWidget(self)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # شريط الأدوات
        self.toolbar = QToolBar("التنقّل", self)
        self.toolbar.setMovable(False)
        self.addToolBar(self.toolbar)

        self.back_btn = self._button("←", "رجوع (Alt+Left)", self.go_back)
        self.fwd_btn = self._button("→", "تقدّم (Alt+Right)", self.go_forward)
        self.reload_btn = self._button("⟳", "تحديث (F5)", self.reload_or_stop)
        self.home_btn = self._button("⌂", "الصفحة الرئيسية", self.go_home)
        for b in (self.back_btn, self.fwd_btn, self.reload_btn, self.home_btn):
            self.toolbar.addWidget(b)

        # شريط العنوان + اذهب
        addr_box = QWidget(self)
        addr_layout = QHBoxLayout(addr_box)
        addr_layout.setContentsMargins(4, 4, 4, 4)
        addr_layout.setSpacing(4)

        self.address = QLineEdit(self)
        self.address.setPlaceholderText("اكتب رابط موقع أو ابحث… (مثال: example.com أو كلمة بحث)")
        self.address.setClearButtonEnabled(True)
        self.address.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.address.returnPressed.connect(self.navigate_to_address)

        self.go_btn = self._button("اذهب!", "فتح العنوان / بحث", self.navigate_to_address)

        addr_layout.addWidget(self.address, 1)
        addr_layout.addWidget(self.go_btn, 0)
        self.toolbar.addWidget(addr_box)

        # شريط تقدّم التحميل
        self.progress = QProgressBar(self)
        self.progress.setMaximumHeight(3)
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 100)
        self.progress.hide()
        progress_holder = QWidget(self)
        ph = QVBoxLayout(progress_holder)
        ph.setContentsMargins(0, 0, 0, 0)
        ph.addWidget(self.progress)

        # التبويبات
        self.tabs = QTabWidget(self)
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.setDocumentMode(True)
        self.tabs.setElideMode(Qt.TextElideMode.ElideRight)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self._on_current_tab_changed)

        plus = self._button("＋", "تبويب جديد (Ctrl+T)", self.new_tab)
        self.tabs.setCornerWidget(plus, Qt.Corner.TopRightCorner)

        root.addWidget(progress_holder)
        root.addWidget(self.tabs, 1)
        self.setCentralWidget(central)

        # شريط الحالة
        self.setStatusBar(QStatusBar(self))
        self.statusBar().showMessage("جاهز")

    def _button(self, text: str, tip: str, slot) -> QPushButton:
        b = QPushButton(text, self)
        b.setToolTip(tip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setFlat(True)
        b.clicked.connect(lambda _checked=False, s=slot: s())
        b.setMinimumWidth(34)
        return b

    def _install_shortcuts(self) -> None:
        def sc(seq: str, slot):
            QShortcut(QKeySequence(seq), self, slot)

        sc("Ctrl+T", self.new_tab)
        sc("Ctrl+W", self.close_current_tab)
        sc("Ctrl+L", self.focus_address)
        sc("Ctrl+K", self.focus_address)
        sc("Ctrl+Shift+I", self.toggle_open_by_ip)
        sc("Ctrl+R", self.reload_current)
        sc("F5", self.reload_current)
        sc("Esc", self.stop_current)
        sc("Alt+Left", self.go_back)
        sc("Alt+Right", self.go_forward)
        sc("Ctrl+Home", self.go_home)
        sc("Ctrl+Tab", self.next_tab)
        sc("Ctrl+Shift+Tab", self.prev_tab)
        sc("Ctrl+PgDown", self.next_tab)
        sc("Ctrl+PgUp", self.prev_tab)
        sc("F12", self.toggle_devtools)
        sc("Ctrl+0", self.zoom_reset)
        try:
            QShortcut(QKeySequence.StandardKey.ZoomIn, self, self.zoom_in)
            QShortcut(QKeySequence.StandardKey.ZoomOut, self, self.zoom_out)
        except Exception:
            sc("Ctrl+=", self.zoom_in)
            sc("Ctrl+-", self.zoom_out)

    # ------------------------------ التبويبات ------------------------------
    def make_view(self) -> QWebEngineView:
        view = QWebEngineView(self)

        # استخدم ملف التعريف الدائم لهذه الصفحة
        page = QWebEnginePage(self.profile, view)
        view.setPage(page)

        view.urlChanged.connect(lambda url, v=view: self._on_url_changed(v, url))
        view.titleChanged.connect(lambda title, v=view: self._on_title_changed(v, title))
        view.loadStarted.connect(lambda v=view: self._on_load_started(v))
        view.loadProgress.connect(lambda pct, v=view: self._on_load_progress(v, pct))
        view.loadFinished.connect(lambda ok, v=view: self._on_load_finished(v, ok))
        try:
            view.iconChanged.connect(lambda _icon, v=view: self._update_tab_title(v))
        except Exception:
            pass
        try:
            page.linkHovered.connect(self._on_link_hovered)
        except Exception:
            pass
        # فتح روابط target=_blank / window.open في تبويب جديد
        try:
            page.newWindowRequested.connect(self._on_new_window_requested)
        except Exception:
            pass
        try:
            page.windowCloseRequested.connect(lambda v=view: self._close_view(v))
        except Exception:
            pass
        return view

    def new_tab(self, url=None) -> QWebEngineView:
        view = self.make_view()
        index = self.tabs.addTab(view, HOME_TITLE)
        self.tabs.setCurrentIndex(index)

        if url is not None:
            target = url if isinstance(url, QUrl) else normalize_url(str(url))
            if self.open_by_ip:
                target = url_to_ip(target)
            view.setUrl(target)
        elif HOME_URL_ENV:
            view.setUrl(normalize_url(HOME_URL_ENV))
        else:
            view.setHtml(HOME_HTML, QUrl(ABOUT_URL))
            self._sync_chrome(view)
        return view

    def close_tab(self, index: int) -> None:
        widget = self.tabs.widget(index)
        if widget is None:
            return
        self.tabs.removeTab(index)
        widget.deleteLater()
        if self.tabs.count() == 0:
            self.new_tab()

    def close_current_tab(self) -> None:
        i = self.tabs.currentIndex()
        if i >= 0:
            self.close_tab(i)

    def _close_view(self, view: QWebEngineView) -> None:
        i = self.tabs.indexOf(view)
        if i >= 0:
            self.close_tab(i)

    def current_view(self) -> QWebEngineView | None:
        w = self.tabs.currentWidget()
        return w if isinstance(w, QWebEngineView) else None

    def _on_current_tab_changed(self, _index: int) -> None:
        view = self.current_view()
        if view is not None:
            self._sync_chrome(view)

    # --------------------------- التنقّل (Navigation) ----------------------
    def navigate_to_address(self) -> None:
        view = self.current_view()
        if view is None:
            view = self.new_tab()
        target = normalize_url(self.address.text())
        if self.open_by_ip:
            target = url_to_ip(target)
        view.setUrl(target)
        view.setFocus()

    def toggle_open_by_ip(self) -> None:
        self.open_by_ip = not self.open_by_ip
        state = "مُفعّل" if self.open_by_ip else "معطّل"
        self.statusBar().showMessage(f"فتح المواقع عبر IP: {state}", 4000)

    def go_back(self) -> None:
        v = self.current_view()
        if v is not None:
            v.back()

    def go_forward(self) -> None:
        v = self.current_view()
        if v is not None:
            v.forward()

    def reload_current(self) -> None:
        v = self.current_view()
        if v is not None:
            v.reload()

    def reload_or_stop(self) -> None:
        v = self.current_view()
        if v is None:
            return
        if v.isLoading():
            v.stop()
        else:
            v.reload()

    def stop_current(self) -> None:
        v = self.current_view()
        if v is not None:
            v.stop()

    def go_home(self) -> None:
        v = self.current_view()
        if v is None:
            self.new_tab()
            return
        if HOME_URL_ENV:
            v.setUrl(normalize_url(HOME_URL_ENV))
        else:
            v.setHtml(HOME_HTML, QUrl(ABOUT_URL))
            self.address.clear()
            self._sync_chrome(v)

    def focus_address(self) -> None:
        self.address.setFocus()
        self.address.selectAll()

    def next_tab(self) -> None:
        i = self.tabs.currentIndex()
        if self.tabs.count():
            self.tabs.setCurrentIndex((i + 1) % self.tabs.count())

    def prev_tab(self) -> None:
        i = self.tabs.currentIndex()
        if self.tabs.count():
            self.tabs.setCurrentIndex((i - 1) % self.tabs.count())

    # ------------------------------ التكبير --------------------------------
    def _zoom(self, delta: float) -> None:
        v = self.current_view()
        if v is not None:
            v.setZoomFactor(max(0.25, min(5.0, v.zoomFactor() + delta)))

    def zoom_in(self) -> None:
        self._zoom(+0.1)

    def zoom_out(self) -> None:
        self._zoom(-0.1)

    def zoom_reset(self) -> None:
        v = self.current_view()
        if v is not None:
            v.setZoomFactor(1.0)

    # ---------------------------- أدوات المطور -----------------------------
    def toggle_devtools(self) -> None:
        v = self.current_view()
        if v is None:
            return
        try:
            dev = QWebEngineView()
            dev.resize(1000, 700)
            dev.setWindowTitle("أدوات المطور — " + APP_TITLE)
            v.page().setDevToolsPage(dev.page())
            dev.show()
            self._devtools_windows.append(dev)
        except Exception as e:  # pragma: no cover
            self.statusBar().showMessage("أدوات المطور غير متاحة: " + str(e), 4000)

    # ------------------------------ التنزيلات ------------------------------
    def _on_download(self, download) -> None:  # QWebEngineDownloadRequest
        try:
            os.makedirs(DOWNLOADS_DIR, exist_ok=True)
            try:
                download.setDownloadDirectory(DOWNLOADS_DIR)
            except Exception:
                pass
            name = ""
            try:
                name = download.downloadFileName()
            except Exception:
                name = ""
            download.accept()
            self.statusBar().showMessage(
                "جارٍ التنزيل إلى " + os.path.join(DOWNLOADS_DIR, name), 5000
            )
        except Exception:
            try:
                download.accept()
            except Exception:
                pass

    # ---------------------- النوافذ الجديدة (window.open) -------------------
    def _on_new_window_requested(self, request) -> None:  # QWebEngineNewWindowRequest
        view = self.new_tab()
        opened = False
        try:
            request.openIn(view.page())
            opened = True
        except Exception:
            opened = False
        if not opened:
            try:
                url = request.requestedUrl
                if isinstance(url, QUrl) and url.isValid() and not url.isEmpty():
                    view.setUrl(url)
            except Exception:
                pass

    # ------------------------------ إشارات الصفحة --------------------------
    def _on_url_changed(self, view: QWebEngineView, url: QUrl) -> None:
        if view is self.current_view():
            if not self.address.hasFocus():
                text = "" if url.toString() == ABOUT_URL else url.toString()
                self.address.setText(text)
            self._update_nav_state(view)
            self._update_title(view)

    def _on_title_changed(self, view: QWebEngineView, _title: str) -> None:
        self._update_tab_title(view)
        if view is self.current_view():
            self._update_title(view)

    def _on_load_started(self, view: QWebEngineView) -> None:
        if view is self.current_view():
            self.progress.show()
            self.progress.setRange(0, 100)
            self.progress.setValue(0)
            self.reload_btn.setText("✕")
            self.reload_btn.setToolTip("إيقاف (Esc)")
            self.statusBar().showMessage("جارٍ التحميل…")
        self._update_nav_state(view)

    def _on_load_progress(self, view: QWebEngineView, pct: int) -> None:
        if view is self.current_view():
            self.progress.show()
            self.progress.setValue(pct)

    def _on_load_finished(self, view: QWebEngineView, ok: bool) -> None:
        if view is self.current_view():
            self.progress.hide()
            self.reload_btn.setText("⟳")
            self.reload_btn.setToolTip("تحديث (F5)")
            self.statusBar().showMessage("جاهز" if ok else "تعذّر تحميل الصفحة", 4000)
        self._update_nav_state(view)
        self._update_tab_title(view)

    def _on_link_hovered(self, url: str) -> None:
        self.statusBar().showMessage(url)

    # ------------------------------ مزامنة الواجهة -------------------------
    def _sync_chrome(self, view: QWebEngineView) -> None:
        url = view.url()
        if not self.address.hasFocus():
            self.address.setText("" if url.toString() == ABOUT_URL else url.toString())
        self._update_nav_state(view)
        self._update_title(view)
        self._update_tab_title(view)

    def _update_nav_state(self, view: QWebEngineView) -> None:
        if view is not self.current_view():
            return
        history = view.history()
        self.back_btn.setEnabled(history.canGoBack())
        self.fwd_btn.setEnabled(history.canGoForward())

    def _update_title(self, view: QWebEngineView) -> None:
        title = view.title().strip() or APP_TITLE
        self.setWindowTitle(f"{title} — {APP_TITLE}")

    def _update_tab_title(self, view: QWebEngineView) -> None:
        i = self.tabs.indexOf(view)
        if i < 0:
            return
        title = view.title().strip() or (view.url().host() or HOME_TITLE)
        self.tabs.setTabText(i, short_title(title))
        self.tabs.setTabToolTip(i, view.url().toString() or title)


# --------------------------------------------------------------------------
# نقطة الدخول
# --------------------------------------------------------------------------

def main() -> int:
    # أعلام مفيدة لـ Chromium داخل Qt WebEngine
    os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_TITLE)
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    try:
        app.setOrganizationName("RealBrowser")
    except Exception:
        pass

    window = BrowserWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
