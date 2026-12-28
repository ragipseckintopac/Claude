"""Paylaşım hazırla penceresi: mesajı yaz, dört tasarımdan birini seç, kullan."""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageOps
from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QLineEdit, QProgressBar, QVBoxLayout,
    QWidget,
)

from ...storage import data_dir, new_id
from ...ui.theme import COLORS, theme_notifier
from ..ai.accounts_dialog import AccountsDialog
from ..ai.cutout import AiCancelled, AiError, cut_out
from ..ai.dialog import SHORT_COST, ImagePane, _button, _label, ask_download
from ..ai.services import NAMES
from ..ai.worker import Task
from ..studio.edit import Crop, EditError, Recipe, open_photo, save_jpeg, turned
from ..studio.store import StudioStore
from . import fonts
from .backdrop import Backdrops
from .kit import Brand
from .layouts import LOGO_PLACES, Layout, Post, choices, draw
from .message import TOPICS, Lines, split
from .paint import STORY, DoesNotFit, plain, to_pil

PHOTO_SIDE = 1600
PREVIEW = 900  # önizleme görselinin yüksekliği
FRAMED = "Fotoğraf çerçeve içinde kullanılıyor."
SAVE_ERROR = "Görsel kaydedilemedi; diskte yer olduğunu kontrol et."
FILES = "Fotoğraflar (*.jpg *.jpeg *.png *.webp)"


def sources_dir() -> Path:
    return data_dir() / "brand_posts"


@dataclass(frozen=True)
class _Drawn:
    number: int
    tiles: dict[str, QImage | None]  # sığmayan tasarımda None
    story: QImage | None


def plain_spaces(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def _small(key: str, brand: Brand, post: Post, kind: str) -> QImage | None:
    try:
        image = draw(key, brand, post, kind).image
    except DoesNotFit:
        return None
    return image.scaledToHeight(PREVIEW, Qt.TransformationMode.SmoothTransformation)


class DesignTile(QWidget):
    clicked = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.key, self.title, self.image, self.chosen = "", "", None, False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(108, 160)
        theme_notifier().changed.connect(self._repaint)

    def _repaint(self, *_) -> None:
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(150, 206)

    def show_design(self, layout: Layout, image: QImage | None, chosen: bool) -> None:
        self.key, self.title, self.image, self.chosen = layout.key, layout.name, image, chosen
        self.setAccessibleName(layout.name)
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.clicked.emit()
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        room = QRectF(self.rect()).adjusted(4, 4, -4, -24)
        w = min(room.width(), room.height() * 0.8)
        box = QRectF(room.center().x() - w / 2, room.top(), w, w / 0.8)
        if self.image is None:
            p.fillRect(box, QColor(COLORS["soft"]))
            p.setPen(QColor(COLORS["muted"]))
            p.drawText(box, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, "Yazı\nsığmadı")
        else:
            size = (box.size() * self.devicePixelRatioF()).toSize()
            p.drawImage(box, self.image.scaled(size, Qt.AspectRatioMode.IgnoreAspectRatio,
                                               Qt.TransformationMode.SmoothTransformation))
        if self.chosen or self.hasFocus():
            p.setPen(QPen(QColor(COLORS["accent" if self.chosen else "dash"]), 3 if self.chosen else 1.5))
            p.drawRoundedRect(box.adjusted(-2, -2, 2, 2), 4, 4)
        p.setPen(QColor(COLORS["ink" if self.chosen else "muted"]))
        p.drawText(QRectF(0, box.bottom() + 3, self.width(), 20), Qt.AlignmentFlag.AlignCenter, self.title)


class PostDialog(QDialog):
    used = Signal(object)  # kaydedilen görselin yolu (Hazırladıklarım'da)
    failed = Signal(str)  # pencere kapandıktan sonra gelen hata
    brand_requested = Signal()
    released = Signal()  # pencere kapandı ve süren iş yok

    def __init__(self, brand: Brand, store: StudioStore, cut, backdrops: Backdrops, photo: Path | None = None,
                 turns: int = 0, parent=None) -> None:
        super().__init__(parent)
        fonts.load()
        self.brand, self.store, self.cut, self.backdrops = brand, store, cut, backdrops
        self.closed = self.painted_late = self._paid = False
        self.jobs: dict[str, Task] = {}  # sürenler: çiz, foto, kes, indir, zemin, kaydet, hikâye
        self._number = 0  # son istenen çizim
        self._chosen = ""
        self._swap = 0
        self._photo_number = 0  # seçilen fotoğraf değişince eskisinin sonucu atılır
        self._next_photo: tuple[Path, int] | None = None
        self._photo: Image.Image | None = None
        self._cut_photo: Image.Image | None = None
        self._cut_wanted = False
        self._backdrop: Image.Image | None = None
        self._fits = self._story_fits = False
        self._sample: str | None = None
        self._hint = ""  # çizimden sonra yazılan uyarı
        self.setWindowTitle("Paylaşım hazırla")
        self._build()
        self.timer = QTimer(self, singleShot=True, interval=200)
        self.timer.timeout.connect(self.redraw)
        self.topic_buttons[TOPICS[0].key].setChecked(True)
        self._fill_sample()
        self._fill_backdrops()
        self._fill_firms()
        theme_notifier().changed.connect(self._recolor)
        self._recolor()
        if photo is not None:
            self.load_photo(photo, turns)
        self._sync()
        self.redraw()

    # --- kurulum ---
    def _build(self) -> None:
        def edit(hint: str, most: int) -> QLineEdit:
            e = QLineEdit()
            e.setPlaceholderText(hint)
            e.setMaxLength(most)
            e.textChanged.connect(self._changed)
            return e
        self.topic_group, self.topic_buttons = QButtonGroup(self), {}
        topics = QGridLayout()
        topics.setSpacing(6)
        for i, topic in enumerate(TOPICS):
            b = _button(topic.name, "ghostButton", self._topic_clicked)
            b.setCheckable(True)
            self.topic_group.addButton(b)
            self.topic_buttons[topic.key] = b
            topics.addWidget(b, i // 3, i % 3)
        self.message_edit = QLineEdit()
        self.message_edit.setMaxLength(160)
        self.message_edit.setPlaceholderText("Örnek: Kışlıklarda %30 indirim")
        self.message_edit.textChanged.connect(self._message_changed)
        self.line_edits = [edit(h, 100) for h in ("Üst satır", "Vurgu", "Alt satır")]
        self.price_edit = edit("749 ₺", 20)
        self.note_edit = edit("31 Ocak'a kadar", 80)
        self.photo_button = _button("Fotoğraf seç…", "ghostButton", self._choose_photo)
        self.remove_button = _button("Kaldır", "ghostButton", self._remove_photo)
        self.cut_button = _button("Fonundan ayır…", "ghostButton", self._cut_clicked)
        self.logo_combo = QComboBox()
        for key, name in LOGO_PLACES.items():
            self.logo_combo.addItem(name, key)
        self.logo_combo.currentIndexChanged.connect(self._changed)
        self.colors_button = _button("Renkleri değiştir", "ghostButton", self._swap_colors)
        self.backdrop_combo, self.firm_combo = QComboBox(), QComboBox()
        self.backdrop_combo.currentIndexChanged.connect(self._backdrop_chosen)
        self.firm_combo.currentIndexChanged.connect(self._sync)
        self.paint_button = _button("Çizdir", "ghostButton", self._paint)
        self.accounts_button = _button("Hesaplar…", "ghostButton", self._open_accounts)
        for combo in (self.logo_combo, self.backdrop_combo, self.firm_combo):
            combo.setMinimumHeight(34)

        def row(*widgets) -> QHBoxLayout:
            box = QHBoxLayout()
            box.setSpacing(6)
            for w in widgets:
                box.addWidget(w, 1 if isinstance(w, (QLineEdit, QComboBox)) else 0)
            return box
        form = QVBoxLayout()
        form.setSpacing(5)
        for title, item in (("Konu", topics), ("Mesajın", row(self.message_edit)),
                            ("Yanlış bölündüyse düzelt", row(*self.line_edits)),
                            ("Fiyat ve ek bilgi (isteğe bağlı)", row(self.price_edit, self.note_edit)),
                            ("Ürün fotoğrafı (isteğe bağlı)",
                             row(self.photo_button, self.remove_button, self.cut_button)),
                            ("Logo yeri ve renkler", row(self.logo_combo, self.colors_button)),
                            ("Arka plan", row(self.backdrop_combo)),
                            ("Yapay zekâya arka plan çizdir",
                             row(self.firm_combo, self.paint_button, self.accounts_button))):
            head = _label()
            head.setText(title)
            self.paint_title = head  # sonuncusu
            form.addWidget(head)
            form.addLayout(item)
            form.addSpacing(3)
        self.info_label = _label("planSummary")
        form.addWidget(self.info_label)
        form.addStretch(1)
        left = QWidget()
        left.setFixedWidth(372)
        form.setContentsMargins(0, 0, 0, 0)
        left.setLayout(form)

        self.tiles = [DesignTile() for _ in range(4)]
        tiles = QHBoxLayout()
        tiles.setSpacing(8)
        for tile in self.tiles:
            tile.clicked.connect(self._tile_clicked)
            tiles.addWidget(tile, 1)
        self.feed_pane, self.story_pane = ImagePane("Hazırlanıyor…"), ImagePane("Hazırlanıyor…")
        panes = QHBoxLayout()
        panes.setSpacing(12)
        for title, pane in (("Gönderi", self.feed_pane), ("Hikâye", self.story_pane)):
            head = _label()
            head.setText(title)
            col = QVBoxLayout()
            col.setSpacing(3)
            col.addWidget(head)
            col.addWidget(pane, 1)
            panes.addLayout(col, 1)
        right = QVBoxLayout()
        right.setSpacing(8)
        right.addLayout(tiles, 2)
        right.addLayout(panes, 3)
        main = QHBoxLayout()
        main.setSpacing(20)
        main.addWidget(left)
        main.addLayout(right, 1)

        self.message_label = _label("aiMessage")
        self.message_label.hide()
        self.note_label = _label("brandNote")
        self.note_label.hide()
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        self.progress.hide()
        self.brand_button = _button("Marka…", "ghostButton", self._brand_clicked)
        self.cancel_button = _button("Vazgeç", "ghostButton", self.reject)
        self.story_button = _button("Hikâyeyi bilgisayara kaydet…", "ghostButton", self._save_story)
        self.use_button = _button("Kullan", "accentButton", self._use)
        buttons = row(self.brand_button)
        buttons.addStretch(1)
        for b in (self.cancel_button, self.story_button, self.use_button):
            buttons.addWidget(b)
        col = QVBoxLayout(self)
        col.setContentsMargins(20, 14, 20, 14)
        col.setSpacing(8)
        col.addLayout(main, 1)
        for w in (self.message_label, self.note_label, self.progress):
            col.addWidget(w)
        col.addLayout(buttons)
        self.resize(1080, 650)

    def _recolor(self, *_) -> None:
        c = COLORS
        self.message_label.setStyleSheet(f"QLabel#aiMessage {{ color: {c['danger']}; }}")
        self.note_label.setStyleSheet(f"QLabel#brandNote {{ color: {c['ink']}; }}")
        self.progress.setStyleSheet(
            f"QProgressBar {{ background: {c['soft']}; border: none; border-radius: 3px; }}"
            f"QProgressBar::chunk {{ background: {c['accent']}; border-radius: 3px; }}")

    # --- ekrandaki seçimler ---
    @property
    def busy(self) -> bool:
        return bool(self.jobs)

    @property
    def paying(self) -> bool:
        """Ücreti olan bir istek sürüyor."""
        return self.painting and self._paid

    @property
    def painting(self) -> bool:
        return "zemin" in self.jobs

    def topic(self):
        return next(t for t in TOPICS if self.topic_buttons[t.key].isChecked())

    def post(self) -> Post:
        cut = self._cut_photo is not None
        return Post(self.topic().key, Lines(*(" ".join(e.text().split()) for e in self.line_edits)),
                    note=self.note_edit.text().strip(), price=self.price_edit.text().strip(),
                    product=self._cut_photo if cut else self._photo, cut=cut,
                    logo_place=self.logo_combo.currentData(), swap=self._swap, backdrop=self._backdrop)

    def layout_key(self) -> str:
        keys = [x.key for x in choices(self.post())]
        return self._chosen if self._chosen in keys else keys[0]

    def _written(self) -> bool:
        return self.post().written()

    def _drops(self) -> bool:
        """Yazılanın bir kısmı (emoji gibi) görsele konamıyor."""
        return any(plain(e.text()) != plain_spaces(e.text())
                   for e in (*self.line_edits, self.price_edit, self.note_edit))

    def set_brand(self, brand: Brand) -> None:
        self.brand = brand
        self.redraw()

    def show_error(self, text: str) -> None:
        self.message_label.setText(text)
        self.message_label.setVisible(bool(text))
        if text:
            self.show_note("")

    def show_note(self, text: str) -> None:
        self.note_label.setText(text)
        self.note_label.setVisible(bool(text))

    def _sync(self, *_) -> None:
        jobs, photo = self.jobs, self._photo is not None
        product = {"foto": "Fotoğraf açılıyor…", "kes": "Ürün fonundan ayrılıyor…",
                   "indir": "Kesme aracı indiriliyor…"}
        saving = "kaydet" in jobs or "hikâye" in jobs
        self.photo_button.setEnabled(not saving)
        self.remove_button.setVisible(photo or "foto" in jobs)
        self.cut_button.setVisible(photo and self._cut_photo is None and not self.cut.ready())
        self.cut_button.setEnabled("indir" not in jobs)
        firm = self.firm_combo.currentData()
        self.firm_combo.setVisible(firm is not None)
        self.paint_button.setVisible(firm is not None)
        self.paint_button.setEnabled(not self.painting)
        self.firm_combo.setEnabled(not self.painting)
        self.accounts_button.setEnabled(not self.painting)
        for w in (self.accounts_button, self.paint_title):
            w.setVisible(self.backdrops.accounts is not None)
        self.paint_button.setText("Çiziliyor…" if self.painting else "Çizdir" + SHORT_COST.get(firm, ""))
        waiting = next((text for key, text in product.items() if key in jobs), "")
        if self.painting:
            self.info_label.setText("Arka plan çiziliyor; yazmaya devam edebilirsin.")
        else:
            self.info_label.setText(waiting or "Firmaya yalnızca konu ve renklerin gider; mesajın, logon ve ürünün "
                                    "gitmez. Bir kez çizilen arka plan yeniden kullanılır.")
        # Kullan, ekrandaki son yazıyı kendisi çizer; bekleyen önizleme onu durdurmaz.
        ready = self._written() and not saving and not {"foto", "kes", "indir"} & set(jobs)
        self.use_button.setEnabled(ready and self._fits)
        self.story_button.setEnabled(ready and self._story_fits)
        self.use_button.setText("Kaydediliyor…" if "kaydet" in jobs else "Kullan")
        self.progress.setVisible(bool(set(jobs) - {"çiz"}))

    # --- yazı ---
    def _fill_sample(self) -> None:
        lines = self.topic().sample
        self._sample = " ".join(x for x in (lines.top, lines.big, lines.bottom) if x)
        self.message_edit.setText(self._sample)
        self._set_lines(lines)

    def _set_lines(self, lines: Lines) -> None:
        for e, text in zip(self.line_edits, (lines.top, lines.big, lines.bottom)):
            e.setText(text)

    def _topic_clicked(self, *_) -> None:
        if self.message_edit.text().strip() in ("", self._sample):
            self._fill_sample()
        self._changed()

    def _message_changed(self, text: str) -> None:
        self._set_lines(split(text))
        self._changed()

    def _changed(self, *_) -> None:
        self._fits = self._story_fits = True  # yeni yazı daha denenmedi
        self._number += 1
        self.timer.start()
        self._sync()

    def _swap_colors(self, *_) -> None:
        self._swap = (self._swap + 1) % 3
        self.redraw()

    def _brand_clicked(self, *_) -> None:
        self.brand_requested.emit()

    # --- arka planda iş ---
    def _run(self, name: str, work, done) -> None:
        task = Task(work)
        self.jobs[name] = task
        task.finished.connect(done)
        if name != "çiz":
            self.progress.setRange(0, 0)
        self._sync()
        task.start()

    def _end(self, name: str) -> bool:
        """İşi listeden düşer; pencere açıksa True."""
        self.jobs.pop(name, None)
        if self.closed:
            return False
        self._sync()
        return True

    def _settle(self) -> None:
        if self.closed and not self.jobs:
            self.released.emit()

    # --- çizim ---
    def redraw(self, *_) -> None:
        self.timer.stop()
        self._number += 1
        if self.closed or "çiz" in self.jobs:
            return  # süren çizim bitince yenisi başlar
        number, brand, post, key = self._number, self.brand, self.post(), self.layout_key()

        def work() -> _Drawn:
            tiles = {x.key: _small(x.key, brand, post, "feed") for x in choices(post)}
            return _Drawn(number, tiles, _small(key, brand, post, "story"))
        self._run("çiz", work, self._drawn)

    def _drawn(self, drawn: _Drawn | None, error) -> None:
        if not self._end("çiz"):
            self._settle()
            return
        if error is not None:
            self.show_error("Tasarım çizilemedi. Marka penceresinden logoyu yeniden seç.")
            return
        if drawn.number != self._number:
            if not self.timer.isActive():
                self.redraw()
            return
        layouts, key = choices(self.post()), self.layout_key()
        for tile, layout in zip(self.tiles, layouts):
            tile.show_design(layout, drawn.tiles.get(layout.key), layout.key == key)
        feed = drawn.tiles.get(key)
        self._fits, self._story_fits = feed is not None, drawn.story is not None
        shorten = "Yazı sığmadı. Mesajı kısalt."
        self.feed_pane.set_image(feed, shorten)
        self.story_pane.set_image(drawn.story, shorten)
        hint = ("Mesajını yaz." if not self._written() else shorten if not self._fits
                else "Yazı hikâyeye sığmadı. Mesajı kısalt." if not self._story_fits
                else "Emoji ve özel işaretler görsele konmaz; açıklamana yazabilirsin." if self._drops() else "")
        if hint or self.note_label.text() == self._hint:
            self.show_note(hint)
        self._hint = hint
        self._sync()

    def _tile_clicked(self) -> None:
        self._chosen = self.sender().key
        self.redraw()

    # --- ürün ---
    def _choose_photo(self, *_) -> None:
        path, _filter = QFileDialog.getOpenFileName(self, "Ürün fotoğrafı seç", "", FILES)
        if path:
            self.load_photo(path, 0)

    def load_photo(self, path, turns: int) -> None:
        self.show_error("")
        self.show_note("")
        self._photo_number += 1
        self._next_photo = (Path(path), turns)
        self._open_next()

    def _open_next(self) -> None:
        if self._next_photo is None or "foto" in self.jobs:
            return
        (path, turns), self._next_photo, number = self._next_photo, None, self._photo_number
        self._run("foto", lambda: (number, *self._opened(path, turns)), self._photo_opened)

    @staticmethod
    def _opened(path: Path, turns: int):
        try:
            return turned(open_photo(path, PHOTO_SIDE), turns), ""
        except EditError as exc:
            return None, str(exc)

    def _photo_opened(self, result, error) -> None:
        if not self._end("foto"):
            self._settle()
            return
        number, photo, text = result if result is not None else (self._photo_number, None, str(error))
        if number != self._photo_number:  # bu arada kaldırıldı ya da başkası seçildi
            self._open_next()
            return
        if photo is None:
            self.show_error(text)
            return
        self._photo, self._cut_photo = photo, None
        self._cut_wanted = self.cut.ready()
        self._start_cut()
        self._sync()
        self.redraw()

    def _remove_photo(self, *_) -> None:
        self._photo_number += 1
        self._next_photo = None
        self._photo = self._cut_photo = None
        self._cut_wanted = False
        self.show_note("")
        self._sync()
        self.redraw()

    def _start_cut(self) -> None:
        if not self._cut_wanted or self._photo is None or "kes" in self.jobs or self.closed:
            return
        self._cut_wanted = False
        photo, number, cut = self._photo, self._photo_number, self.cut

        def work():
            try:
                return number, cut_out(photo, cut.mask(photo)), ""
            except AiError as exc:
                return number, None, str(exc)
        self._run("kes", work, self._cut_done)

    def _cut_done(self, result, error) -> None:
        if not self._end("kes"):
            self._settle()
            return
        number, image, text = result if result is not None else (self._photo_number, None, "Ürün ayrılamadı.")
        if number == self._photo_number:
            self._cut_photo = image
            if not self.cut.ready():
                text = "Kesme aracının dosyası bozulmuş. Fonundan ayır'a basınca yeniden indirilir."
            if image is None:
                self.show_note(f"{text} {FRAMED}")
            self._sync()
            self.redraw()
        self._start_cut()

    def _cut_clicked(self, *_) -> None:
        if "indir" in self.jobs or not ask_download(self) or self.closed:
            return
        self.show_error("")
        self._run("indir", lambda: self.cut.download(self._report, self._is_closed), self._downloaded)
        self.jobs["indir"].progress.connect(self._progressed)

    def _is_closed(self) -> bool:
        return self.closed

    def _report(self, done: int, total: int) -> None:
        task = self.jobs.get("indir")
        if task is not None:
            task.progress.emit(done, total)

    def _progressed(self, done: int, total: int) -> None:
        if "indir" in self.jobs:
            self.progress.setRange(0, 1000)
            self.progress.setValue(min(1000, done * 1000 // max(1, total)))

    def _downloaded(self, _result, error) -> None:
        if not self._end("indir"):
            self._settle()
            return
        if error is not None:
            if not isinstance(error, AiCancelled):
                self.show_error(str(error))
            return
        self._cut_wanted = True
        self._start_cut()

    # --- arka plan görseli ---
    def _fill_firms(self) -> None:
        self.firm_combo.blockSignals(True)
        self.firm_combo.clear()
        for firm in self.backdrops.firms():
            self.firm_combo.addItem(NAMES[firm] + (" (ücretsiz)" if firm == "cloudflare" else ""), firm)
        self.firm_combo.blockSignals(False)

    def _fill_backdrops(self, chosen: Path | None = None) -> None:
        combo = self.backdrop_combo
        combo.blockSignals(True)
        combo.clear()
        combo.addItem("Düz renk", None)
        for path in self.backdrops.list():
            try:
                when = datetime.fromtimestamp(path.stat().st_mtime)
            except OSError:
                continue
            combo.addItem(f"Çizilen: {when:%d.%m.%Y %H.%M}", str(path))
        combo.setCurrentIndex(max(0, combo.findData(str(chosen))) if chosen else 0)
        combo.blockSignals(False)

    def _backdrop_chosen(self, *_) -> None:
        path = self.backdrop_combo.currentData()
        self._backdrop = None
        if path is not None:
            self.show_error("")
            try:
                self._backdrop = ImageOps.fit(open_photo(Path(path)), STORY, Image.Resampling.LANCZOS)
            except EditError as exc:
                self.show_error(str(exc))
        self.redraw()

    def _open_accounts(self, *_) -> None:
        dialog = AccountsDialog(self.backdrops.accounts, self.backdrops.session, self)
        dialog.exec()
        dialog.deleteLater()
        self._fill_firms()
        self._sync()

    def _paint(self, *_) -> None:
        """Bir basış bir istektir; hatada kendiliğinden yeniden denenmez."""
        firm = self.firm_combo.currentData()
        if self.painting or self.closed or firm is None:
            return
        self.show_error("")
        topic, brand, backdrops = self.topic(), self.brand, self.backdrops
        self._paid = firm != "cloudflare"
        self._run("zemin", lambda: backdrops.make(topic, brand, firm), self._painted)

    def _painted(self, made, error) -> None:
        if not self._end("zemin"):
            self.painted_late = error is None
            if error is not None:
                self.failed.emit(str(error))
            self._settle()  # çizilen görsel diskte; sonraki açılışta listede
            return
        if error is not None:
            self.show_error(str(error))
            return
        self._fill_backdrops(made.path)
        self._backdrop_chosen()
        if made.cost is not None:
            cost = f"{made.cost:.2f}".replace(".", ",")
            self.show_note(f"Arka plan hazır. Ücret: {cost} dolar.")

    # --- kayıt ---
    def _use(self, *_) -> None:
        if not self.use_button.isEnabled() or "kaydet" in self.jobs or self.closed:
            return
        self.show_error("")
        store, brand, post, key = self.store, self.brand, self.post(), self.layout_key()

        def work() -> Path:
            image = to_pil(draw(key, brand, post, "feed").image)
            source = sources_dir() / f"{new_id()}.jpg"
            save_jpeg(image, source)
            try:
                return store.add(image, source, Recipe(feed=Crop("4:5")))
            except OSError:
                source.unlink(missing_ok=True)
                raise
        self._run("kaydet", _told(work), self._saved)

    def _saved(self, path, error) -> None:
        still_open = self._end("kaydet")
        if error is None:
            self.used.emit(path)
        elif still_open:
            self.show_error(str(error))
        else:
            self.failed.emit(str(error))
        if still_open and error is None:
            self.accept()
        else:
            self._settle()

    def _save_story(self, *_) -> None:
        if not self.story_button.isEnabled() or "hikâye" in self.jobs:
            return
        name, _filter = QFileDialog.getSaveFileName(self, "Hikâyeyi kaydet", f"hikaye-{datetime.now():%d-%m-%Y}.jpg",
                                                    "JPEG (*.jpg)")
        if not name or self.closed:
            return
        path = Path(name)
        if path.suffix.lower() not in (".jpg", ".jpeg"):
            path = path.with_name(path.name + ".jpg")
        self.show_error("")
        brand, post, key = self.brand, self.post(), self.layout_key()

        def work() -> Path:
            save_jpeg(to_pil(draw(key, brand, post, "story").image), path)
            return path
        self._run("hikâye", _told(work), self._story_saved)

    def _story_saved(self, path, error) -> None:
        if not self._end("hikâye"):
            if error is not None:
                self.failed.emit(str(error))
            self._settle()
        elif error is not None:
            self.show_error(str(error))
        else:
            self.show_note(f"Hikâye kaydedildi: {path.name}. Telefonuna atıp paylaşabilirsin.")

    # --- kapanış ---
    def done(self, code: int) -> None:
        if self.closed:
            return
        self.closed = True
        self.timer.stop()
        super().done(code)
        self._settle()

    def closeEvent(self, event) -> None:
        self.reject()
        event.accept()


def _told(work):
    """Kayıt hatalarını kullanıcıya söylenecek hataya çevirir."""
    def run():
        try:
            return work()
        except OSError:
            raise AiError(SAVE_ERROR) from None
        except DoesNotFit as exc:
            raise AiError(str(exc)) from None
    return run
