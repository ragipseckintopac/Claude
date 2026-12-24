"""Ana pencere: görsel seç, sırala, açıklama yaz, önizle, paylaş."""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import QObject, QRunnable, QThread, QThreadPool, Qt, Signal
from PySide6.QtGui import QAction, QActionGroup, QIcon
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QApplication,
    QLabel,
    QMainWindow,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .. import prefs
from ..captions import CaptionStore
from ..config import Config, save_config
from ..history import HistoryStore
from ..publisher import MAX_CAPTION, MAX_IMAGES, PublishError, publish, validate
from ..windsor import WindsorClient
from . import captions_panel as cp
from . import motion
from .imageutil import count_hashtags, tr_upper
from .settings_dialog import SettingsDialog
from .theme import COLORS, apply_theme, current_mode, theme_notifier
from .widgets import (
    THUMB_H,
    DropZone,
    PostPreview,
    StepIndicator,
    ThumbnailStrip,
    section_label,
    svg_pixmap,
)

MAX_HASHTAGS = 30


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


class _RecordSignals(QObject):
    done = Signal(str, str)  # (kayıt id, hata mesajı)


class _RecordJob(QRunnable):
    def __init__(self, store: HistoryStore, paths, caption, account_id, post_id) -> None:
        super().__init__()
        self.signals = _RecordSignals()
        self.args = (store, list(paths), caption, account_id, post_id)

    def run(self) -> None:
        store, paths, caption, account_id, post_id = self.args
        try:
            entry = store.record(paths, caption, account_id, post_id)
            self.signals.done.emit(entry.id, "")
        except Exception as exc:  # geçmiş kaydı paylaşımı bozmamalı
            self.signals.done.emit("", str(exc) or "bilinmeyen hata")


def _card() -> tuple[QFrame, QVBoxLayout]:
    card = QFrame()
    card.setObjectName("card")
    layout = QVBoxLayout(card)
    layout.setContentsMargins(20, 18, 20, 18)
    layout.setSpacing(12)
    return card, layout


def _label_row(left: QLabel, right: QLabel) -> QHBoxLayout:
    row = QHBoxLayout()
    row.addWidget(left)
    row.addStretch(1)
    row.addWidget(right)
    return row


class MainWindow(QMainWindow):
    history_saved = Signal(str)
    busy_changed = Signal(bool)

    def __init__(
        self,
        config: Config,
        client_factory: Callable[[Config], object] = _default_client_factory,
    ) -> None:
        super().__init__()
        self.config = config
        self.client_factory = client_factory
        self.image_paths: list[Path] = []
        self._selected = 0
        self._busy = False
        self._thread: QThread | None = None
        self.captions = CaptionStore()
        self.history = HistoryStore()
        self._pool = QThreadPool(self)
        self._jobs: list[_RecordJob] = []
        self._sharing: tuple[list[Path], str, bool] | None = None

        self.setWindowTitle("Instagram Paylaş — seckinbutika")
        self.resize(1200, 820)
        self.setMinimumSize(1060, 760)

        root = QWidget()
        root.setObjectName("root")
        outer = QVBoxLayout(root)
        outer.setContentsMargins(32, 26, 32, 26)
        outer.setSpacing(20)
        outer.addLayout(self._build_header())

        body = QHBoxLayout()
        body.setSpacing(24)
        body.addLayout(self._build_left(), 1)
        body.addLayout(self._build_right())
        outer.addLayout(body, 1)
        outer.addWidget(self._build_bottom_bar())
        self.setCentralWidget(root)
        self._images_changed()
        self._recolor()
        theme_notifier().changed.connect(self._recolor)
        warnings = [w for w in (self.captions.warning, self.history.warning) if w]
        if warnings:
            self.status_label.setText(" ".join(warnings))

    # --- tema ---
    def _recolor(self, *_) -> None:
        self.settings_button.setIcon(QIcon(svg_pixmap("gear", 18)))
        self.history_button.setIcon(QIcon(svg_pixmap("clock", 18)))
        self.theme_button.setIcon(QIcon(svg_pixmap("moon" if current_mode() == "dark" else "sun", 18)))
        self.share_button.setIcon(QIcon(svg_pixmap("send", 16, COLORS["on_accent"])))
        self._update_chip()

    def set_theme_mode(self, mode: str) -> None:
        try:
            prefs.save_theme(mode)
        except OSError:
            pass
        action = self.findChild(QAction, f"theme_{mode}")
        if action:
            action.setChecked(True)
        motion.crossfade(self, lambda: apply_theme(QApplication.instance(), mode))

    # --- düzen ---
    def _build_header(self) -> QHBoxLayout:
        logo = QLabel("S")
        logo.setObjectName("logo")
        logo.setFixedSize(44, 44)
        logo.setAlignment(Qt.AlignCenter)
        title = QLabel("seckinbutika")
        title.setObjectName("brandTitle")
        subtitle = QLabel("Instagram'da paylaş")
        subtitle.setObjectName("muted")
        texts = QVBoxLayout()
        texts.setSpacing(0)
        texts.addWidget(title)
        texts.addWidget(subtitle)

        self.connection_chip = QLabel()
        self.connection_chip.setObjectName("chip")
        self.connection_chip.setTextFormat(Qt.RichText)
        self.settings_button = QToolButton()
        self.settings_button.setObjectName("iconButton")
        self.settings_button.setToolTip("Ayarlar")
        self.settings_button.setCursor(Qt.PointingHandCursor)
        self.settings_button.clicked.connect(self._open_settings)
        self.history_button = QToolButton()
        self.history_button.setObjectName("iconButton")
        self.history_button.setToolTip("Geçmiş")
        self.history_button.setCursor(Qt.PointingHandCursor)
        self.history_button.clicked.connect(self.open_history)
        self._history_dialog = None
        self._update_chip()

        self.theme_button = QToolButton()
        self.theme_button.setObjectName("iconButton")
        self.theme_button.setToolTip("Gece / gündüz")
        self.theme_button.setCursor(Qt.PointingHandCursor)
        self.theme_button.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(self.theme_button)
        group = QActionGroup(menu)
        saved = prefs.load_theme()
        for mode, label in (("light", "Gündüz"), ("dark", "Gece"), ("system", "Sistemle aynı")):
            action = QAction(label, menu, checkable=True)
            action.setObjectName(f"theme_{mode}")
            action.setChecked(mode == saved)
            action.triggered.connect(lambda _=False, m=mode: self.set_theme_mode(m))
            group.addAction(action)
            menu.addAction(action)
        self.theme_button.setMenu(menu)

        header = QHBoxLayout()
        header.setSpacing(14)
        header.addWidget(logo)
        header.addLayout(texts)
        header.addStretch(1)
        header.addWidget(self.connection_chip)
        header.addWidget(self.history_button)
        header.addWidget(self.theme_button)
        header.addWidget(self.settings_button)
        return header

    def _build_left(self) -> QVBoxLayout:
        images_card, images = _card()
        self.count_label = QLabel()
        self.count_label.setObjectName("sectionLabel")
        images.addLayout(_label_row(section_label("Görseller"), self.count_label))
        self.drop_zone = DropZone()
        self.drop_zone.files_dropped.connect(self.add_images)
        self.upload_button = self.drop_zone.button
        self.upload_button.clicked.connect(self._choose_images)
        images.addWidget(self.drop_zone)

        self.thumbs = ThumbnailStrip()
        self.thumbs.removed.connect(self._remove_image)
        self.thumbs.moved.connect(self._move_image)
        self.thumbs.selected.connect(self._select_image)
        self.thumbs.add_clicked.connect(self._choose_images)
        scroll = QScrollArea()
        scroll.setWidget(self.thumbs)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFixedHeight(THUMB_H + 16)
        images.addWidget(scroll)
        hint = QLabel("Sırayı değiştirmek için görselleri sürükle. İlk görsel kapak olur.")
        hint.setObjectName("muted")
        images.addWidget(hint)

        caption_card, caption = _card()
        self.captions_button = QPushButton("Kayıtlı açıklamalar")
        self.captions_button.setObjectName("ghostButton")
        self.captions_button.setCheckable(True)
        self.captions_button.setCursor(Qt.PointingHandCursor)
        self.captions_button.toggled.connect(self._toggle_captions)
        head = QHBoxLayout()
        head.addWidget(section_label("Açıklama"))
        head.addStretch(1)
        head.addWidget(self.captions_button)
        caption.addLayout(head)
        self.captions_panel = cp.CaptionsPanel(
            self.captions, current_text=lambda: self.caption_edit.toPlainText()
        )
        self.captions_panel.chosen.connect(self._choose_caption)
        self.captions_panel.hide()
        self.caption_edit = QPlainTextEdit()
        self.caption_edit.setPlaceholderText("Gönderi açıklamasını yaz…")
        self.caption_edit.setMinimumHeight(96)
        self.caption_edit.textChanged.connect(self._caption_changed)
        split = QHBoxLayout()
        split.setSpacing(14)
        split.addWidget(self.captions_panel, 1)
        split.addWidget(self.caption_edit, 1)
        caption.addLayout(split, 1)
        self.hashtag_label = QLabel()
        self.hashtag_label.setObjectName("muted")
        self.counter_label = QLabel()
        self.counter_label.setObjectName("muted")
        caption.addLayout(_label_row(self.hashtag_label, self.counter_label))

        col = QVBoxLayout()
        col.setSpacing(20)
        col.addWidget(images_card)
        col.addWidget(caption_card, 1)
        return col

    def _build_right(self) -> QVBoxLayout:
        self.post_kind_label = QLabel()
        self.post_kind_label.setObjectName("sectionLabel")
        self.preview = PostPreview()
        col = QVBoxLayout()
        col.setSpacing(12)
        col.addLayout(_label_row(section_label("Önizleme"), self.post_kind_label))
        col.addWidget(self.preview)
        col.addStretch(1)
        return col

    def _build_bottom_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("card")
        row = QHBoxLayout(bar)
        row.setContentsMargins(18, 14, 18, 14)
        row.setSpacing(18)
        self.steps = StepIndicator()
        self.status_label = QLabel("Hazır")
        self.status_label.setWordWrap(True)
        self.status_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.share_button = QPushButton("Paylaş")
        self.share_button.setObjectName("shareButton")
        self.share_button.setCursor(Qt.PointingHandCursor)
        self.share_button.clicked.connect(self._share)
        row.addWidget(self.steps)
        row.addWidget(self.status_label, 1)
        row.addWidget(self.share_button)
        return bar

    # --- görseller ---
    def _choose_images(self) -> None:
        if self._busy:
            return
        files, _ = QFileDialog.getOpenFileNames(
            self, "Görsel seç", "", "Görseller (*.jpg *.jpeg *.png *.webp)"
        )
        if files:
            self.add_images([Path(f) for f in files])

    def add_images(self, paths: list[Path]) -> None:
        if self._busy:
            return
        self.image_paths.extend(Path(p) for p in paths)
        self.status_label.setText("Hazır")
        self._images_changed()

    def _remove_image(self, index: int) -> None:
        if self._busy or not (0 <= index < len(self.image_paths)):
            return
        del self.image_paths[index]
        if self._selected >= index and self._selected > 0:
            self._selected -= 1
        self.status_label.setText("Hazır")
        self._images_changed()

    def _move_image(self, src: int, dst: int) -> None:
        if self._busy:
            return
        self.image_paths.insert(dst, self.image_paths.pop(src))
        self._selected = dst
        self._images_changed()

    def _select_image(self, index: int) -> None:
        if 0 <= index < len(self.image_paths):
            self._selected = index
            self.thumbs.set_selected(index)
            self._update_preview()

    def _clear_images(self) -> None:
        self.image_paths = []
        self._selected = 0
        self._images_changed()

    def _images_changed(self) -> None:
        self._selected = max(0, min(self._selected, len(self.image_paths) - 1))
        self.thumbs.set_images(self.image_paths, self._selected)
        n = len(self.image_paths)
        self.count_label.setText(f"{n} / {MAX_IMAGES}")
        self.post_kind_label.setText(
            "" if n == 0 else tr_upper("Tekli gönderi" if n == 1 else "Kaydırmalı gönderi")
        )
        self._update_preview()
        self._refresh()

    def _caption_changed(self) -> None:
        self._update_preview()
        self._refresh()

    def _update_preview(self) -> None:
        self.preview.show_post(self.image_paths, self._selected, self.caption_edit.toPlainText())

    # --- kayıtlı açıklamalar ---
    def _toggle_captions(self, on: bool) -> None:
        if on and not self._busy:
            self.captions_panel.refresh()
            self.captions_panel.show()
            motion.fade_in(self.captions_panel)
        else:
            self.captions_panel.hide()

    def _choose_caption(self, cap_id: str) -> None:
        cap = next((c for c in self.captions.list() if c.id == cap_id), None)
        if cap is None or self._busy:
            return
        if self.apply_caption(cap.text):
            self.captions.touch(cap_id)
            self.captions_panel.refresh()

    def apply_caption(self, text: str) -> bool:
        current = self.caption_edit.toPlainText()
        if current.strip():
            answer = cp.ask_replace_or_append(self)
            if answer == cp.REPLACE:
                self.caption_edit.setPlainText(text)
            elif answer == cp.APPEND:
                self.caption_edit.setPlainText(current.rstrip() + "\n\n" + text)
            else:
                return False
        else:
            self.caption_edit.setPlainText(text)
        return True

    def wait_for_background(self, ms: int = 5000) -> None:
        """Arka plandaki geçmiş kayıtlarının bitmesini bekler ve sonuçlarını işler."""
        self._pool.waitForDone(ms)
        QApplication.processEvents()

    # --- geçmiş ---
    def open_history(self):
        from .history_dialog import HistoryDialog
        if self._history_dialog is None:
            self._history_dialog = HistoryDialog(self.history, self)
        else:
            self._history_dialog.refresh()
        first_show = not self._history_dialog.isVisible()
        self._history_dialog.show()
        if first_show:
            motion.fade_in(self._history_dialog.content)
        self._history_dialog.raise_()
        self._history_dialog.activateWindow()
        return self._history_dialog

    # --- içerik ---
    def paths_in_use(self) -> list[Path]:
        """Ekranda, paylaşılmakta ya da geçmişe kopyalanmakta olan görseller."""
        paths = list(self.image_paths)
        if self._sharing:
            paths += self._sharing[0]
        for job in self._jobs:
            paths += job.args[1]
        return paths

    def has_draft(self) -> bool:
        return bool(self.image_paths) or bool(self.caption_edit.toPlainText().strip())

    def load_post(self, paths: list[Path], caption: str) -> None:
        if self._busy:
            return
        self.image_paths = [Path(p) for p in paths]
        self._selected = 0
        self.caption_edit.setPlainText(caption)
        self.status_label.setText("Hazır")
        self._images_changed()

    # --- durum ---
    def _update_chip(self) -> None:
        if self.config.api_key:
            dot, text = COLORS["ok"], f"@{getattr(self, 'brand_user', 'seckinbutika')} · hazır"
        else:
            dot, text = COLORS["muted"], "API anahtarı gerekli"
        self.connection_chip.setText(f"<span style='color:{dot}'>●</span>&nbsp; {text}")

    def _refresh(self) -> None:
        caption = self.caption_edit.toPlainText()
        tags = count_hashtags(caption)
        self.counter_label.setText(f"{len(caption)} / {MAX_CAPTION}")
        self.hashtag_label.setText(f"Etiketler: {tags} / {MAX_HASHTAGS}")
        n = len(self.image_paths)
        problem = None
        if n > MAX_IMAGES:
            problem = f"Bir gönderide en fazla {MAX_IMAGES} görsel olabilir. Fazlasını kaldır."
        elif len(caption) > MAX_CAPTION:
            problem = f"Açıklama en fazla {MAX_CAPTION} karakter olabilir."
        elif tags > MAX_HASHTAGS:
            problem = f"Instagram en fazla {MAX_HASHTAGS} etikete izin verir."
        if problem:
            self.status_label.setText(problem)
        self.share_button.setEnabled(not self._busy and 1 <= n <= MAX_IMAGES and problem is None)
        self.drop_zone.set_enabled_for_drop(not self._busy)
        self.thumbs.set_locked(self._busy)
        self.caption_edit.setReadOnly(self._busy)
        self.settings_button.setEnabled(not self._busy)
        self.captions_button.setEnabled(not self._busy)
        if self._busy:
            self.captions_button.setChecked(False)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self._refresh()
        self.busy_changed.emit(busy)

    # --- ayarlar ---
    def _open_settings(self) -> bool:
        dialog = SettingsDialog(self.config, self)
        if dialog.exec():
            self.config = dialog.result_config()
            try:
                save_config(self.config)
            except OSError:
                self.status_label.setText(
                    "Ayarlar kaydedilemedi; bu oturumda geçerli, bir sonraki açılışta tekrar girmen gerekecek."
                )
            self._update_chip()
            return True
        return False

    # --- paylaşım ---
    def _share(self) -> None:
        self.start_share(list(self.image_paths), self.caption_edit.toPlainText(), from_main=True)

    def start_share(self, paths: list[Path], caption: str, from_main: bool) -> bool:
        """Paylaşımı başlatır. from_main=False: geçmişten; ana ekrandaki içerik korunur."""
        if self._busy:
            return False
        paths = [Path(p) for p in paths]
        try:
            validate(paths, caption)
        except PublishError as exc:
            self.status_label.setText(str(exc))
            return False
        if not self.config.api_key:
            self.status_label.setText("Önce Windsor API anahtarını gir.")
            if not self._open_settings() or not self.config.api_key:
                return False
        client = self.client_factory(self.config)
        self._sharing = (paths, caption, from_main)
        self._set_busy(True)
        self.steps.set_stage(1)
        self.status_label.setText("Başlıyor…")

        self._thread = QThread(self)
        self._worker = _Worker(list(paths), caption, client)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.succeeded.connect(self._on_success)
        self._worker.failed.connect(self._on_failure)
        self._worker.finished.connect(self._thread.quit)
        self._thread.finished.connect(self._on_thread_finished)
        self._thread.start()
        return True

    def _on_progress(self, message: str) -> None:
        self.status_label.setText(message)
        stage = StepIndicator.stage_for_message(message)
        if stage:
            self.steps.set_stage(stage)

    def _on_thread_finished(self) -> None:
        if self._thread is not None:
            self._thread.deleteLater()
            self._thread = None

    def _on_success(self, result) -> None:
        paths, caption, from_main = self._sharing or ([], "", True)
        self._sharing = None
        try:
            self.captions.add(caption)
            self.captions_panel.refresh()
        except OSError:
            pass
        if from_main:
            self.caption_edit.clear()
        self._set_busy(False)
        if from_main:
            self._clear_images()
        self.steps.set_stage(4)
        post_id = _post_id(result)
        self.status_label.setText(
            f"Paylaşıldı ✓ (gönderi ID: {post_id})" if post_id else "Paylaşıldı ✓"
        )
        job = _RecordJob(self.history, paths, caption, self.config.account_id, post_id)
        job.setAutoDelete(False)
        job.signals.done.connect(self._on_recorded)
        self._jobs.append(job)
        self._pool.start(job)

    def _on_recorded(self, entry_id: str, error: str) -> None:
        self._jobs = [j for j in self._jobs if j.signals is not self.sender()]
        if error:
            self.status_label.setText(self.status_label.text() + " · geçmişe kaydedilemedi")
            return
        self.history_saved.emit(entry_id)

    def _on_failure(self, message: str) -> None:
        self._sharing = None
        self._set_busy(False)
        self.steps.set_stage(0)
        self.status_label.setText(f"Paylaşılamadı: {message}")

    def closeEvent(self, event) -> None:
        if self._busy:
            event.ignore()
            self.status_label.setText(
                "Paylaşım sürüyor. Bitince pencereyi kapatabilirsin; şimdi kapatırsan "
                "gönderinin paylaşılıp paylaşılmadığını göremezsin."
            )
            return
        if self._thread is not None and self._thread.isRunning():
            self._thread.wait(3000)
        self._pool.waitForDone(5000)
        super().closeEvent(event)
