"""Ana pencere: görsel seç, açıklama yaz, paylaş."""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import QObject, QThread, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..config import Config, save_config
from ..publisher import MAX_CAPTION, MAX_IMAGES, PublishError, publish, validate
from ..windsor import WindsorClient
from .settings_dialog import SettingsDialog

THUMB = 120


def _post_id(result) -> str | None:
    if isinstance(result, dict):
        for key in ("id", "media_id"):
            if isinstance(result.get(key), (str, int)):
                return str(result[key])
        for value in result.values():
            found = _post_id(value)
            if found:
                return found
    return None


def _default_client_factory(cfg: Config):
    return WindsorClient(cfg.api_key, cfg.account_id)


class _Worker(QObject):
    progress = Signal(str)
    succeeded = Signal(object)
    failed = Signal(str)
    finished = Signal()

    def __init__(self, paths: list[Path], caption: str, client) -> None:
        super().__init__()
        self.paths, self.caption, self.client = paths, caption, client

    def run(self) -> None:
        try:
            result = publish(self.paths, self.caption, self.client, self.progress.emit)
            self.succeeded.emit(result)
        except PublishError as exc:
            self.failed.emit(str(exc))
        except Exception as exc:  # beklenmeyen hata arayüzü kilitlemesin
            self.failed.emit(f"Beklenmeyen hata: {exc}")
        finally:
            self.finished.emit()


class _Thumbnail(QFrame):
    removed = Signal(object)

    def __init__(self, path: Path) -> None:
        super().__init__()
        self.path = path
        self.setFixedSize(THUMB, THUMB)
        self.setFrameShape(QFrame.StyledPanel)
        image = QLabel(self)
        image.setGeometry(0, 0, THUMB, THUMB)
        image.setAlignment(Qt.AlignCenter)
        pix = QPixmap(str(path))
        if pix.isNull():
            image.setText(path.name)
            image.setWordWrap(True)
        else:
            image.setPixmap(pix.scaled(THUMB, THUMB, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        image.setToolTip(path.name)
        remove = QToolButton(self)
        remove.setObjectName("remove_button")
        remove.setText("✕")
        remove.setToolTip("Kaldır")
        remove.move(THUMB - 26, 2)
        remove.clicked.connect(lambda: self.removed.emit(self))


class MainWindow(QMainWindow):
    def __init__(
        self,
        config: Config,
        client_factory: Callable[[Config], object] = _default_client_factory,
    ) -> None:
        super().__init__()
        self.config = config
        self.client_factory = client_factory
        self.image_paths: list[Path] = []
        self._busy = False
        self._thread: QThread | None = None

        self.setWindowTitle("Instagram Paylaş — seckinbutika")
        self.resize(640, 520)

        self.upload_button = QPushButton("Görsel Yükle")
        self.upload_button.clicked.connect(self._choose_images)
        self.count_label = QLabel("Henüz görsel seçilmedi")
        settings_button = QToolButton()
        settings_button.setText("⚙")
        settings_button.setToolTip("Ayarlar")
        settings_button.clicked.connect(self._open_settings)
        self.settings_button = settings_button

        top = QHBoxLayout()
        top.addWidget(self.upload_button)
        top.addWidget(self.count_label, 1)
        top.addWidget(settings_button)

        self._strip = QWidget()
        self._strip_layout = QHBoxLayout(self._strip)
        self._strip_layout.setAlignment(Qt.AlignLeft)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFixedHeight(THUMB + 30)
        scroll.setWidget(self._strip)

        self.caption_edit = QPlainTextEdit()
        self.caption_edit.setPlaceholderText("Gönderi açıklamasını yaz…")
        self.caption_edit.textChanged.connect(self._refresh)
        self.counter_label = QLabel(f"0 / {MAX_CAPTION}")
        self.counter_label.setAlignment(Qt.AlignRight)

        self.share_button = QPushButton("Paylaş")
        self.share_button.setMinimumHeight(36)
        self.share_button.clicked.connect(self._share)
        self.status_label = QLabel("Hazır")
        self.status_label.setWordWrap(True)
        self.status_label.setTextInteractionFlags(Qt.TextSelectableByMouse)

        bottom = QHBoxLayout()
        bottom.addStretch(1)
        bottom.addWidget(self.share_button)

        layout = QVBoxLayout()
        layout.addLayout(top)
        layout.addWidget(scroll)
        layout.addWidget(QLabel("Açıklama:"))
        layout.addWidget(self.caption_edit, 1)
        layout.addWidget(self.counter_label)
        layout.addLayout(bottom)
        layout.addWidget(self.status_label)
        central = QWidget()
        central.setLayout(layout)
        self.setCentralWidget(central)
        self._refresh()

    # --- görseller ---
    def _choose_images(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self, "Görsel seç", "", "Görseller (*.jpg *.jpeg *.png *.webp)"
        )
        if files:
            self.add_images([Path(f) for f in files])

    def add_images(self, paths: list[Path]) -> None:
        for path in paths:
            path = Path(path)
            self.image_paths.append(path)
            thumb = _Thumbnail(path)
            thumb.removed.connect(self._remove_thumbnail)
            self._strip_layout.addWidget(thumb)
        self.status_label.setText("Hazır")
        self._refresh()

    def _remove_thumbnail(self, thumb: _Thumbnail) -> None:
        if self._busy:
            return
        index = self._strip_layout.indexOf(thumb)
        if index >= 0:
            del self.image_paths[index]
        self._strip_layout.removeWidget(thumb)
        thumb.deleteLater()
        self.status_label.setText("Hazır")
        self._refresh()

    def _clear_images(self) -> None:
        while self._strip_layout.count():
            item = self._strip_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.image_paths = []

    # --- durum ---
    def _refresh(self) -> None:
        caption = self.caption_edit.toPlainText()
        self.counter_label.setText(f"{len(caption)} / {MAX_CAPTION}")
        n = len(self.image_paths)
        self.count_label.setText(f"{n} görsel seçildi" if n else "Henüz görsel seçilmedi")
        problem = None
        if n > MAX_IMAGES:
            problem = f"Bir gönderide en fazla {MAX_IMAGES} görsel olabilir. Fazlasını kaldır."
        elif len(caption) > MAX_CAPTION:
            problem = f"Açıklama en fazla {MAX_CAPTION} karakter olabilir."
        if problem:
            self.status_label.setText(problem)
        self.share_button.setEnabled(not self._busy and 1 <= n <= MAX_IMAGES and problem is None)
        self.upload_button.setEnabled(not self._busy)
        self.caption_edit.setReadOnly(self._busy)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self._refresh()

    # --- ayarlar ---
    def _open_settings(self) -> bool:
        dialog = SettingsDialog(self.config, self)
        if dialog.exec():
            self.config = dialog.result_config()
            save_config(self.config)
            return True
        return False

    # --- paylaşım ---
    def _share(self) -> None:
        if self._busy:
            return
        caption = self.caption_edit.toPlainText()
        try:
            validate(self.image_paths, caption)
        except PublishError as exc:
            self.status_label.setText(str(exc))
            return
        if not self.config.api_key:
            self.status_label.setText("Önce Windsor API anahtarını gir.")
            if not self._open_settings() or not self.config.api_key:
                return
        client = self.client_factory(self.config)
        self._set_busy(True)
        self.status_label.setText("Başlıyor…")

        self._thread = QThread(self)
        self._worker = _Worker(list(self.image_paths), caption, client)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self.status_label.setText)
        self._worker.succeeded.connect(self._on_success)
        self._worker.failed.connect(self._on_failure)
        self._worker.finished.connect(self._thread.quit)
        self._thread.finished.connect(self._on_thread_finished)
        self._thread.start()

    def _on_thread_finished(self) -> None:
        if self._thread is not None:
            self._thread.deleteLater()
            self._thread = None

    def _on_success(self, result) -> None:
        self._clear_images()
        self.caption_edit.clear()
        self._set_busy(False)
        post_id = _post_id(result)
        self.status_label.setText(
            f"Paylaşıldı ✓ (gönderi ID: {post_id})" if post_id else "Paylaşıldı ✓"
        )

    def _on_failure(self, message: str) -> None:
        self._set_busy(False)
        self.status_label.setText(f"Paylaşılamadı: {message}")

    def closeEvent(self, event) -> None:
        if self._thread is not None and self._thread.isRunning():
            self._thread.quit()
            self._thread.wait(3000)
        super().closeEvent(event)
