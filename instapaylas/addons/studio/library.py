"""Sol sütun: seçilen klasördeki fotoğraflar, hazırlananlar ve şablonlar."""
from __future__ import annotations

import os
from collections import OrderedDict
from pathlib import Path

from PySide6.QtCore import (
    QAbstractListModel, QFileSystemWatcher, QModelIndex, QObject, QPoint, QRect, QRectF, QRunnable, QSize,
    Qt, QThreadPool, QTimer, Signal,
)
from PySide6.QtGui import (
    QColor, QFont, QImage, QImageReader, QLinearGradient, QPainter, QPainterPath, QPen,
)
from PySide6.QtWidgets import (
    QButtonGroup, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListView, QMenu, QPushButton,
    QScrollArea, QStackedWidget, QStyledItemDelegate, QVBoxLayout, QWidget,
)

from ...captions import tr_fold
from ...storage import data_dir, read_json, write_json
from ...ui.theme import COLORS, theme_notifier
from .store import StudioStore

PHOTOS = (".jpg", ".jpeg", ".png", ".webp")
IPHONE = (".heic", ".heif")
THUMB = 220
CACHE = 400
TILE = QSize(94, 122)
PATH, MARKED, BROKEN = Qt.UserRole + 1, Qt.UserRole + 2, Qt.UserRole + 3


def _prefs():
    return data_dir() / "prefs.json"


def load_folder() -> Path | None:
    data, _ = read_json(_prefs(), {})
    value = data.get("folder")
    return Path(value) if isinstance(value, str) and value else None


def save_folder(folder: Path) -> None:
    data, _ = read_json(_prefs(), {})
    data["folder"] = str(folder)
    write_json(_prefs(), data)


def scan(folder: Path, query: str = "") -> tuple[list[Path], int]:
    """(fotoğraflar, açılamayan iPhone fotoğrafı sayısı). Alt klasörlere girmez."""
    stamps, iphone = _scan(folder, query)
    return list(stamps), iphone


def _scan(folder: Path, query: str = "") -> tuple[dict[Path, tuple], int]:
    """Yeniden eskiye sıralı {fotoğraf: (zaman, boyut)}: değişen dosyanın küçük resmi yenilenir."""
    q, found, iphone = tr_fold(query.strip()), [], 0
    with os.scandir(folder) as items:
        for item in items:
            suffix = os.path.splitext(item.name)[1].lower()
            if item.name.startswith(".") or suffix not in PHOTOS + IPHONE:
                continue
            try:
                if not item.is_file():
                    continue
                stat = item.stat()
            except OSError:
                continue
            if suffix in IPHONE:
                iphone += 1
            elif q in tr_fold(item.name):
                found.append((-stat.st_mtime_ns, item.name, Path(item.path), stat.st_size))
    return {p: (-when, size) for when, _, p, size in sorted(found)}, iphone


class _Signals(QObject):
    done = Signal(object, QImage)


class _ThumbJob(QRunnable):
    def __init__(self, path: Path) -> None:
        super().__init__()
        self.path, self.signals = path, _Signals()

    def run(self) -> None:
        reader = QImageReader(str(self.path))
        reader.setAutoTransform(True)
        size = reader.size()
        if size.isValid() and max(size.width(), size.height()) > THUMB:
            reader.setScaledSize(size.scaled(THUMB, THUMB, Qt.KeepAspectRatio).expandedTo(QSize(1, 1)))
        self.signals.done.emit(self.path, reader.read())


class PhotoModel(QAbstractListModel):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._paths: list[Path] = []
        self._rows: dict[Path, int] = {}
        self._marks: set[Path] = set()
        self.titles: dict[Path, str] = {}  # dosya adı yerine gösterilecek ad
        self._images: OrderedDict[Path, QImage] = OrderedDict()
        self._jobs: dict[Path, _ThumbJob] = {}
        self._stamps: dict[Path, tuple] = {}
        self._stale: set[Path] = set()
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(2)
        self.requested = self.loaded = 0

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._paths)

    def paths(self) -> list[Path]:
        return list(self._paths)

    def set_photos(self, stamps: dict[Path, tuple]) -> None:
        changed = [p for p, stamp in stamps.items() if self._stamps.get(p, stamp) != stamp]
        self._stamps.update(stamps)
        self.set_paths(list(stamps))
        for path in changed:
            self._images.pop(path, None)
            if path in self._jobs:
                self._stale.add(path)
            index = self.index(self._rows[path])
            self.dataChanged.emit(index, index, [Qt.DecorationRole])

    def set_paths(self, paths: list[Path]) -> None:
        if paths == self._paths:
            return
        self.beginResetModel()
        self._paths = list(paths)
        self._rows = {p: i for i, p in enumerate(self._paths)}
        self.endResetModel()

    def set_marks(self, marks: set[Path]) -> None:
        if marks != self._marks:
            self._marks = set(marks)
            if self._paths:
                self.dataChanged.emit(self.index(0), self.index(len(self._paths) - 1), [MARKED])

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or index.row() >= len(self._paths):
            return None
        path = self._paths[index.row()]
        if role in (Qt.DisplayRole, Qt.ToolTipRole):
            return self.titles.get(path, path.name)
        if role == PATH:
            return path
        if role == MARKED:
            return path in self._marks
        if role in (Qt.DecorationRole, BROKEN):
            image = self._images.get(path)
            if image is None:
                self._request(path)
            else:
                self._images.move_to_end(path)
            if role == BROKEN:
                return image is not None and image.isNull()
            return image
        return None

    def _request(self, path: Path) -> None:
        if path in self._jobs:
            return
        job = _ThumbJob(path)
        job.setAutoDelete(False)
        job.signals.done.connect(self._done)
        self._jobs[path] = job
        self.requested += 1
        self._pool.start(job)

    def _done(self, path: Path, image: QImage) -> None:
        self._jobs.pop(path, None)
        if path in self._stale:  # okunurken dosya değişti
            self._stale.discard(path)
            self._request(path)
            return
        self.loaded += 1
        self._images[path] = image
        while len(self._images) > CACHE:
            self._images.popitem(last=False)
        row = self._rows.get(path)
        if row is not None:
            self.dataChanged.emit(self.index(row), self.index(row), [Qt.DecorationRole])

    def shutdown(self) -> None:
        self._pool.clear()
        self._pool.waitForDone(3000)


def circle_rect(tile: QRect) -> QRect:
    return QRect(tile.right() - 27, tile.top() + 6, 22, 22)


class _TileDelegate(QStyledItemDelegate):
    current: Path | None = None

    def sizeHint(self, option, index) -> QSize:
        return TILE

    def paint(self, p: QPainter, option, index) -> None:
        c, tile = COLORS, option.rect.adjusted(3, 3, -3, -3)
        p.save()
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(tile), 10, 10)
        p.setClipPath(shape)
        p.fillRect(tile, QColor(c["soft"]))
        image = index.data(Qt.DecorationRole)
        if image is not None and image.isNull():
            p.setPen(QColor(c["danger"]))
            p.drawText(tile, Qt.AlignCenter | Qt.TextWordWrap, "⚠\nAçılamadı")
        elif image is not None:
            size = image.size().scaled(tile.size(), Qt.KeepAspectRatioByExpanding)
            target = QRect(tile.x() + (tile.width() - size.width()) // 2,
                           tile.y() + (tile.height() - size.height()) // 2, size.width(), size.height())
            p.drawImage(target, image)
        shade = QLinearGradient(0, tile.bottom() - 34, 0, tile.bottom())
        shade.setColorAt(0, QColor(0, 0, 0, 0))
        shade.setColorAt(1, QColor(0, 0, 0, 180))
        p.fillRect(tile.adjusted(0, tile.height() - 34, 0, 0), shade)
        font = QFont(option.font)
        font.setPixelSize(10)
        p.setFont(font)
        p.setPen(Qt.white)
        name = p.fontMetrics().elidedText(index.data(), Qt.ElideMiddle, tile.width() - 10)
        p.drawText(tile.adjusted(5, 0, -5, -4), Qt.AlignBottom | Qt.AlignLeft, name)
        p.setClipping(False)
        circle, marked = circle_rect(option.rect), index.data(MARKED)
        p.setPen(QPen(Qt.white, 2))
        p.setBrush(QColor(c["accent"]) if marked else QColor(0, 0, 0, 70))
        p.drawEllipse(circle.adjusted(1, 1, -1, -1))
        if marked:
            p.setPen(QPen(QColor(c["on_accent"]), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            m = circle.center()
            p.drawPolyline([m + d for d in (QPoint(-4, 1), QPoint(-1, 4), QPoint(5, -3))])
        if index.data(PATH) == self.current:
            p.setPen(QPen(QColor(c["accent"]), 3))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(tile).adjusted(-.5, -.5, .5, .5), 10, 10)
        p.restore()


class PhotoGrid(QListView):
    opened = Signal(object)
    toggled = Signal(object)
    delete_requested = Signal(object)

    def __init__(self, deletable: bool = False) -> None:
        super().__init__()
        self.setObjectName("photoGrid")
        self.setModel(PhotoModel(self))
        self._delegate = _TileDelegate(self)
        self.setItemDelegate(self._delegate)
        self.setViewMode(QListView.IconMode)
        self.setMovement(QListView.Static)
        self.setResizeMode(QListView.Adjust)
        self.setUniformItemSizes(True)
        self.setGridSize(TILE)
        self.setSelectionMode(QListView.NoSelection)
        self.setVerticalScrollMode(QListView.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setFrameShape(QFrame.NoFrame)
        self.setMouseTracking(True)
        self._deletable = deletable
        theme_notifier().changed.connect(self._repaint)

    def _repaint(self, *_) -> None:
        self.viewport().update()

    def set_current(self, path: Path | None) -> None:
        self._delegate.current = path
        self.viewport().update()

    def mouseMoveEvent(self, event) -> None:
        inside = self.indexAt(event.position().toPoint()).isValid()
        self.viewport().setCursor(Qt.PointingHandCursor if inside else Qt.ArrowCursor)

    def mousePressEvent(self, event) -> None:
        pos = event.position().toPoint()
        index = self.indexAt(pos)
        if index.isValid() and event.button() == Qt.LeftButton:
            hit = circle_rect(self.visualRect(index)).adjusted(-4, -4, 4, 4)
            (self.toggled if hit.contains(pos) else self.opened).emit(index.data(PATH))

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and self.currentIndex().isValid():
            self.opened.emit(self.currentIndex().data(PATH))
            return
        super().keyPressEvent(event)

    def contextMenuEvent(self, event) -> None:
        index = self.indexAt(event.pos())
        if not self._deletable or not index.isValid():
            return
        path = index.data(PATH)
        menu = QMenu(self)
        delete = menu.addAction("Sil")
        if menu.exec(event.globalPos()) is delete:
            self.delete_requested.emit(path)


class LibraryPanel(QWidget):
    opened = Signal(object)
    toggled = Signal(object)
    delete_requested = Signal(object)
    template_chosen = Signal(str)
    template_delete = Signal(str)
    template_save = Signal()

    def __init__(self, store: StudioStore) -> None:
        super().__init__()
        self.store = store
        self.folder = load_folder()
        self.folder_grid, self.made_grid = PhotoGrid(), PhotoGrid(deletable=True)
        for grid in (self.folder_grid, self.made_grid):
            grid.opened.connect(self.opened)
            grid.toggled.connect(self.toggled)
        self.made_grid.delete_requested.connect(self.delete_requested)

        title = QLabel("Fotoğraflar")
        title.setObjectName("studioTitle")
        self.pick_button = QPushButton("+ Ekle")
        self.pick_button.setObjectName("outlineButton")
        self.pick_button.setCursor(Qt.PointingHandCursor)
        menu = QMenu(self.pick_button)
        menu.addAction("Klasör seç…").triggered.connect(self._choose_folder)
        menu.addAction("Tek fotoğraf aç…").triggered.connect(self._choose_photo)
        self.pick_button.setMenu(menu)
        head = QHBoxLayout()
        head.addWidget(title, 1)
        head.addWidget(self.pick_button)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Dosya adında ara…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._reload_folder)

        self.stack = QStackedWidget()
        self.tabs: dict[str, QPushButton] = {}
        self._group = QButtonGroup(self)
        bar = QFrame()
        bar.setObjectName("segment")
        row = QHBoxLayout(bar)
        row.setContentsMargins(3, 3, 3, 3)
        row.setSpacing(2)
        for i, (key, text) in enumerate((("folder", "Klasörüm"), ("made", "Hazırladıklarım"),
                                         ("templates", "Şablonlar"))):
            button = QPushButton(text)
            button.setObjectName("segmentButton")
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            self._group.addButton(button, i)
            row.addWidget(button, 1)
            self.tabs[key] = button
        self._group.idClicked.connect(self._show_tab)

        self.message = QLabel()
        self.message.setObjectName("muted")
        self.message.setWordWrap(True)
        self.made_message = QLabel("Henüz bir görsel hazırlamadın. Bir fotoğraf aç, düzenle ve gönderiye ekle.")
        self.made_message.setObjectName("muted")
        self.made_message.setWordWrap(True)
        self.stack.addWidget(self._page(self.search, self.message, self.folder_grid))
        self.stack.addWidget(self._page(self.made_message, self.made_grid))
        self.stack.addWidget(self._templates_page())

        col = QVBoxLayout(self)
        col.setContentsMargins(16, 14, 10, 12)
        col.setSpacing(10)
        col.addLayout(head)
        col.addWidget(bar)
        col.addWidget(self.stack, 1)

        self._watcher = QFileSystemWatcher(self)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(400)
        self._timer.timeout.connect(self._reload_folder)
        self._watcher.directoryChanged.connect(self._folder_changed)
        self.tabs["folder"].setChecked(True)
        self.refresh()

    def _page(self, *widgets) -> QWidget:
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(8)
        for w in widgets:
            col.addWidget(w, 1 if isinstance(w, PhotoGrid) else 0)
        return page

    def _show_tab(self, index: int) -> None:
        self.stack.setCurrentIndex(index)

    # --- klasör ---
    def _choose_folder(self, *_) -> None:
        start = str(self.folder) if self.folder else ""
        chosen = QFileDialog.getExistingDirectory(self, "Fotoğraf klasörünü seç", start)
        if chosen:
            self.set_folder(Path(chosen))

    def _choose_photo(self, *_) -> None:
        name, _ = QFileDialog.getOpenFileName(self, "Fotoğraf aç", str(self.folder or ""),
                                              "Görseller (*.jpg *.jpeg *.png *.webp)")
        if name:
            self.opened.emit(Path(name))

    def set_folder(self, folder: Path) -> None:
        self.folder = Path(folder)
        try:
            save_folder(self.folder)
        except OSError:
            pass  # bu oturumda yine çalışır
        self.tabs["folder"].click()
        self.search.clear()
        self.refresh()

    def _folder_changed(self, *_) -> None:
        self._timer.start()

    def _reload_folder(self, *_) -> None:
        paths, iphone, message = {}, 0, ""
        if self.folder is None:
            message = "Fotoğraflarının olduğu klasörü seç: + Ekle"
        else:
            try:
                paths, iphone = _scan(self.folder, self.search.text())
                if str(self.folder) not in self._watcher.directories():
                    self._watcher.addPath(str(self.folder))
            except OSError:
                message = "Klasör bulunamadı, yeniden seç."
        if self.folder is not None and not message:
            if iphone:
                message = f"{iphone} iPhone (HEIC) fotoğrafı bu sürümde açılamıyor."
            elif not paths:
                message = "Aramana uyan fotoğraf yok." if self.search.text().strip() \
                    else "Bu klasörde fotoğraf yok."
        self.folder_grid.model().set_photos(paths)
        self.message.setText(message)
        self.message.setVisible(bool(message))
        self.tabs["folder"].setText(f"Klasörüm ({len(paths)})" if paths else "Klasörüm")

    def refresh(self) -> None:
        self._reload_folder()
        made, titles = self.store.list(), self.made_grid.model().titles
        for path in made:
            if path not in titles:
                info = self.store.info(path)
                titles[path] = info[0].name if info else path.name
        self.made_grid.model().set_paths(made)
        self.made_message.setVisible(not made)

    def set_marks(self, marks: set[Path]) -> None:
        self.folder_grid.model().set_marks(marks)
        self.made_grid.model().set_marks(marks)

    def set_current(self, path: Path | None) -> None:
        self.folder_grid.set_current(path)
        self.made_grid.set_current(path)

    def shutdown(self) -> None:
        self.folder_grid.model().shutdown()
        self.made_grid.model().shutdown()

    # --- şablonlar ---
    def _templates_page(self) -> QWidget:
        self.template_buttons: dict[str, QPushButton] = {}
        self.template_delete_buttons: dict[str, QPushButton] = {}
        self._template_host = QWidget()
        self._template_col = QVBoxLayout(self._template_host)
        self._template_col.setContentsMargins(0, 0, 6, 0)
        self._template_col.setSpacing(8)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(self._template_host)
        hint = QLabel("Şablon; stili, ışığı, kırpma oranını ve yazıyı tek tıkla uygular.")
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        self.save_template_button = QPushButton("Şu anki düzeni şablon yap")
        self.save_template_button.setObjectName("outlineButton")
        self.save_template_button.setCursor(Qt.PointingHandCursor)
        self.save_template_button.clicked.connect(self.template_save)
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(8)
        col.addWidget(hint)
        col.addWidget(scroll, 1)
        col.addWidget(self.save_template_button)
        return page

    def set_templates(self, items: list[tuple[str, str, bool]]) -> None:
        while self._template_col.count():
            item = self._template_col.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        self.template_buttons, self.template_delete_buttons = {}, {}
        for tid, name, builtin in items:
            row = QWidget()
            line = QHBoxLayout(row)
            line.setContentsMargins(0, 0, 0, 0)
            line.setSpacing(6)
            button = QPushButton(name.replace("&", "&&"))
            button.setObjectName("templateButton")
            button.setProperty("template_id", tid)
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(self._template_clicked)
            line.addWidget(button, 1)
            self.template_buttons[tid] = button
            if not builtin:
                delete = QPushButton("×")
                delete.setObjectName("templateDelete")
                delete.setToolTip("Şablonu sil")
                delete.setProperty("template_id", tid)
                delete.clicked.connect(self._template_delete_clicked)
                line.addWidget(delete)
                self.template_delete_buttons[tid] = delete
            self._template_col.addWidget(row)
        self._template_col.addStretch(1)

    def _template_clicked(self) -> None:
        self.template_chosen.emit(self.sender().property("template_id"))

    def _template_delete_clicked(self) -> None:
        self.template_delete.emit(self.sender().property("template_id"))
