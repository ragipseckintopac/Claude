"""Stüdyoyu pencereye bağlar: klasik ekran bir yığına alınır, stüdyo yanına konur.

Önce stüdyo kurulur; kurulamazsa klasik ekrana hiç dokunulmaz.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QRect, Qt
from PySide6.QtWidgets import QPushButton, QStackedWidget

from ...storage import data_dir, read_json, write_json
from .page import StudioPage, attach

STUDIO_MIN = (1180, 660)  # 1366x768 dizüstünde başlık ve görev çubuğundan kalan yer
CLASSIC_MIN = (1060, 760)
STUDIO_SIZE = (1440, 880)


def _prefs():
    return data_dir() / "prefs.json"


def load_view() -> str:
    data, _ = read_json(_prefs(), {})
    return "classic" if data.get("view") == "classic" else "studio"


def save_view(view: str) -> None:
    data, _ = read_json(_prefs(), {})
    data["view"] = view
    write_json(_prefs(), data)


def screen_area(window) -> QRect:
    return window.screen().availableGeometry()


class ViewSwitcher(QObject):
    def __init__(self, window, stack: QStackedWidget, page: StudioPage) -> None:
        super().__init__(window)
        self.window_, self.stack, self.page = window, stack, page
        page.classic_requested.connect(self.to_classic)
        window.studio_button.clicked.connect(self.to_studio)
        window.installEventFilter(self)

    def show(self, view: str, refresh: bool = True) -> None:
        studio = view == "studio"
        self.window_.setMinimumSize(*(STUDIO_MIN if studio else CLASSIC_MIN))
        if studio:
            self.page.tag_bar.refresh()
            if refresh:
                self.page.library.refresh()
            self.stack.setCurrentWidget(self.page)
        else:
            classic_tags = getattr(self.window_, "_addons", {}).get("etiket_gruplari")
            if classic_tags is not None:
                classic_tags.refresh()
            self.stack.setCurrentIndex(0)

    def _switch(self, view: str) -> None:
        self.show(view)
        try:
            save_view(view)
        except OSError:
            pass

    def to_classic(self, *_) -> None:
        self._switch("classic")

    def to_studio(self, *_) -> None:
        self._switch("studio")

    def eventFilter(self, obj, event) -> bool:
        if obj is self.window_ and event.type() == QEvent.Close and not self.window_._busy:
            if not self.page.may_close():
                event.ignore()
                return True
            self.page.shutdown()
        return False


def install(window) -> StudioPage:
    page = StudioPage(window)
    classic = window.takeCentralWidget()
    stack = QStackedWidget()
    try:
        stack.addWidget(classic)
        stack.addWidget(page)
        window.setCentralWidget(stack)
        button = QPushButton("Stüdyo")
        button.setObjectName("ghostButton")
        button.setToolTip("Stüdyo görünümüne geç")
        button.setCursor(Qt.PointingHandCursor)
        window.studio_button = button
        header = classic.layout().itemAt(0).layout()
        header.insertWidget(header.indexOf(window.connection_chip), button)
        attach(page)
        switcher = ViewSwitcher(window, stack, page)
        window.studio_page = page
        area = screen_area(window)
        fits = area.width() >= STUDIO_MIN[0] and area.height() >= STUDIO_MIN[1] + 40
        switcher.show(load_view() if fits else "classic", refresh=False)
        if stack.currentWidget() is page:
            window.resize(max(STUDIO_MIN[0], min(STUDIO_SIZE[0], area.width() - 20)),
                          max(STUDIO_MIN[1], min(STUDIO_SIZE[1], area.height() - 40)))
    except Exception:
        stack.removeWidget(classic)
        classic.setParent(None)
        window.setCentralWidget(classic)
        classic.show()
        if hasattr(window, "studio_button"):
            window.studio_button.hide()
        window.setMinimumSize(*CLASSIC_MIN)
        raise
    return page
