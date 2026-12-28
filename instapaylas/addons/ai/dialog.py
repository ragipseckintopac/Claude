"""Yapay zekâ ile hazırla penceresi: sahne seç, hazırlat, aslıyla karşılaştır, kullan."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QProgressBar,
    QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

from ...ui.theme import COLORS, theme_notifier
from ..studio.session import to_qimage
from .accounts import FREE
from .accounts_dialog import AccountsDialog
from .cutout import MODEL_SIZE, AiCancelled, AiError
from .maker import AiMaker, Made, Request
from .scenes import SCENES
from .services import COST_TEXT, NAMES
from .worker import Task

SHORT_COST = {"google": " (≈5 sent)", "openai": " (≈5 sent)"}
SCENE_COLUMNS = 5
COMPARE = "Ürünün rengini ve desenini aslıyla karşılaştır."


def ask_download(parent) -> bool:
    box = QMessageBox(
        QMessageBox.Question, "Kesme aracı",
        f"Ürünü fotoğraftan ayıran araç bir kez indirilecek ({MODEL_SIZE // 1_000_000} MB). Sonra internet "
        "gerekmeden çalışır. İndirilsin mi?", parent=parent)
    yes = box.addButton("İndir", QMessageBox.AcceptRole)
    box.addButton("Vazgeç", QMessageBox.RejectRole)
    box.setDefaultButton(yes)
    box.exec()
    return box.clickedButton() is yes


class ImagePane(QWidget):
    def __init__(self, empty: str) -> None:
        super().__init__()
        self.image: QImage | None = None
        self._empty = empty
        self.setMinimumSize(200, 190)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        theme_notifier().changed.connect(self._repaint)

    def _repaint(self, *_) -> None:
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(340, 330)

    def set_image(self, image: QImage | None, empty: str | None = None) -> None:
        self.image = image
        if empty is not None:
            self._empty = empty
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 14, 14)
        p.fillPath(path, QColor(COLORS["soft"]))
        p.setPen(QColor(COLORS["line"]))
        p.drawPath(path)
        if self.image is None:
            p.setPen(QColor(COLORS["muted"]))
            p.drawText(self.rect().adjusted(16, 16, -16, -16), Qt.AlignCenter | Qt.TextWordWrap, self._empty)
            return
        ratio = self.devicePixelRatioF()
        fit = self.image.size().scaled(self.size(), Qt.KeepAspectRatio)
        scaled = self.image.scaled(fit * ratio, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        p.setClipPath(path)
        p.drawImage(QRectF((self.width() - fit.width()) / 2, (self.height() - fit.height()) / 2,
                           fit.width(), fit.height()), scaled)


def _button(text: str, name: str, action) -> QPushButton:
    b = QPushButton(text)
    b.setObjectName(name)
    b.setAutoDefault(False)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(action)
    return b


def _label(name: str = "muted") -> QLabel:
    label = QLabel()
    label.setObjectName(name)
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    return label


class AiDialog(QDialog):
    used = Signal(object)  # onaylanan görselin yolu (Hazırladıklarım'da)
    kept = Signal(object)  # kullanılmayan ama ücreti ödenmiş görselin yolu
    failed = Signal(str)  # pencere kapandıktan sonra gelen hata
    released = Signal()  # pencere kapandı ve süren iş yok

    def __init__(self, maker: AiMaker, photo: Path, turns: int, parent=None) -> None:
        super().__init__(parent)
        self.maker, self.photo, self.turns = maker, Path(photo), turns
        self.results: list[Made] = []
        self.index = -1
        self.stage = ""  # "", "indir", "hazırla", "kaydet"
        self.closed = self._photo_ok = False
        self.paying = False  # süren istek ücretli
        self._task: Task | None = None
        self.setWindowTitle("Yapay zekâ ile hazırla")
        self.setMinimumWidth(720)

        self.before = ImagePane("")
        self.after = ImagePane("Sonuç burada görünecek.")
        panes = QHBoxLayout()
        panes.setSpacing(12)
        for title, pane in (("Senin fotoğrafın", self.before), ("Sonuç", self.after)):
            head = _label()
            head.setText(title)
            col = QVBoxLayout()
            col.setSpacing(4)
            col.addWidget(head)
            col.addWidget(pane, 1)
            panes.addLayout(col, 1)

        self.previous_button = _button("‹", "ghostButton", self._previous)
        self.next_button = _button("›", "ghostButton", self._next)
        self.count_label = _label()
        self.count_label.setWordWrap(False)
        self.result_label = _label()
        self.result_row = QWidget()
        results = QHBoxLayout(self.result_row)
        results.setContentsMargins(0, 0, 0, 0)
        results.addWidget(self.result_label, 1)
        for w in (self.previous_button, self.count_label, self.next_button):
            results.addWidget(w)
        self.result_row.hide()

        self.scene_group, self.scene_buttons = QButtonGroup(self), {}
        scenes = QGridLayout()
        scenes.setSpacing(6)
        for i, scene in enumerate(SCENES):
            b = self._chip(scene.name, self.scene_group)
            self.scene_buttons[scene.key] = b
            scenes.addWidget(b, i // SCENE_COLUMNS, i % SCENE_COLUMNS)
        self.scene_buttons[SCENES[0].key].setChecked(True)
        self.ratio_group, self.ratio_buttons = QButtonGroup(self), {}
        ratios = QHBoxLayout()
        ratios.setSpacing(6)
        for ratio, tip in (("4:5", "Dikey gönderi"), ("1:1", "Kare gönderi"), ("9:16", "Hikâye")):
            b = self._chip(ratio, self.ratio_group)
            b.setToolTip(tip)
            self.ratio_buttons[ratio] = b
            ratios.addWidget(b)
        self.ratio_buttons["4:5"].setChecked(True)
        self.note_edit = QLineEdit()
        self.note_edit.setMaxLength(300)
        ratios.addWidget(self.note_edit, 1)

        self.provider_combo = QComboBox()
        self.provider_combo.setMinimumHeight(34)
        self.accounts_button = _button("Hesaplar…", "ghostButton", self._open_accounts)
        account = QHBoxLayout()
        account.addWidget(self.provider_combo, 1)
        account.addWidget(self.accounts_button)
        self.info_label = _label("planSummary")
        self.message_label = _label("aiMessage")
        self.message_label.hide()
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        self.progress.hide()

        self.cancel_button = _button("Vazgeç", "ghostButton", self.reject)
        self.make_button = _button("Hazırla", "accentButton", self.start)
        self.use_button = _button("Kullan", "accentButton", self._use)
        self.use_button.hide()
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        for b in (self.cancel_button, self.make_button, self.use_button):
            buttons.addWidget(b)

        col = QVBoxLayout(self)
        col.setContentsMargins(22, 16, 22, 16)
        col.setSpacing(10)
        col.addLayout(panes, 1)
        col.addWidget(self.result_row)
        col.addLayout(scenes)
        col.addLayout(ratios)
        col.addLayout(account)
        for w in (self.info_label, self.message_label, self.progress):
            col.addWidget(w)
        col.addLayout(buttons)

        self.scene_group.buttonClicked.connect(self._sync)
        self.accounts_changed()
        self.provider_combo.currentIndexChanged.connect(self._provider_chosen)
        theme_notifier().changed.connect(self._recolor)
        self._recolor()
        self._load_photo()
        self._sync()

    @staticmethod
    def _chip(text: str, group: QButtonGroup) -> QPushButton:
        b = QPushButton(text)
        b.setObjectName("ghostButton")
        b.setCheckable(True)
        b.setAutoDefault(False)
        b.setCursor(Qt.PointingHandCursor)
        group.addButton(b)
        return b

    def _recolor(self, *_) -> None:
        c = COLORS
        self.message_label.setStyleSheet(f"QLabel#aiMessage {{ color: {c['danger']}; }}")
        self.progress.setStyleSheet(
            f"QProgressBar {{ background: {c['soft']}; border: none; border-radius: 3px; }}"
            f"QProgressBar::chunk {{ background: {c['accent']}; border-radius: 3px; }}")

    # --- seçimler ---
    @property
    def busy(self) -> bool:
        return bool(self.stage)

    def scene(self):
        return next(s for s in SCENES if self.scene_buttons[s.key].isChecked())

    def ratio(self) -> str:
        return next(r for r, b in self.ratio_buttons.items() if b.isChecked())

    def provider(self) -> str:
        return self.provider_combo.currentData() or FREE

    def choose_provider(self, firm: str) -> None:
        self.provider_combo.setCurrentIndex(self.provider_combo.findData(firm))

    def _request(self) -> Request:
        return Request(self.photo, self.turns, self.scene(), self.ratio(), self.note_edit.text(), self.provider())

    def _load_photo(self) -> None:
        try:
            self.before.set_image(to_qimage(self.maker.sent_photo(self._request())))
            self._photo_ok = True
        except AiError as exc:
            self.show_error(str(exc))

    def accounts_changed(self, *_) -> None:
        wanted = self.maker.accounts.selected
        self.provider_combo.blockSignals(True)
        self.provider_combo.clear()
        self.provider_combo.addItem("Ücretsiz (hesap gerekmez)", FREE)
        for firm in self.maker.accounts.list():
            if firm != "cloudflare":  # o, ücretsiz yolun sahnelerini çizer
                self.provider_combo.addItem(NAMES[firm], firm)
        self.provider_combo.setCurrentIndex(max(0, self.provider_combo.findData(wanted)))
        self.provider_combo.blockSignals(False)
        self._sync()

    def _provider_chosen(self, *_) -> None:
        try:
            self.maker.accounts.selected = self.provider()
        except AiError:
            pass  # yalnızca son seçim hatırlanmaz
        self._sync()

    def _open_accounts(self, *_) -> None:
        missing = self.maker.needs(self.scene(), self.provider())
        dialog = AccountsDialog(self.maker.accounts, self.maker.session, self,
                                firm="cloudflare" if missing and self.provider() == FREE else None)
        dialog.exec()
        dialog.deleteLater()
        self.accounts_changed()

    def _sync(self, *_) -> None:
        firm, scene, idle = self.provider(), self.scene(), not self.busy
        missing = self.maker.needs(scene, firm)
        if missing:
            info = f"{missing} Hesaplar'a bas; stüdyo fonları hesapsız çalışır."
        elif firm != FREE:
            info = f"Fotoğraf şu firmaya gönderilecek: {NAMES[firm]}. {COST_TEXT[firm]}"
        elif scene.backdrop:
            info = "Ücretsiz. Fotoğraf bilgisayarından çıkmaz."
        else:
            info = ("Ücretsiz. Sahneyi Cloudflare çizer, ürünü program yerleştirir; "
                    "fotoğraf bilgisayarından çıkmaz.")
        self.info_label.setText(info)
        self.note_edit.setEnabled(idle and firm != FREE)
        self.note_edit.setPlaceholderText("Not (isteğe bağlı): yanına bir çanta koy…" if firm != FREE
                                          else "Not, yalnızca hesapla çalışırken kullanılır")
        for b in (*self.scene_buttons.values(), *self.ratio_buttons.values(), self.provider_combo,
                  self.accounts_button, self.use_button):
            b.setEnabled(idle)
        self.make_button.setEnabled(idle and self._photo_ok and not missing)
        self.make_button.setText(
            {"indir": "İndiriliyor…", "hazırla": "Hazırlanıyor…"}.get(self.stage)
            or ("Yeniden dene" if self.results else "Hazırla") + (SHORT_COST.get(firm, "") if self.results else ""))
        # Sonuç gelince asıl düğme Kullan'dır.
        name = "ghostButton" if self.results else "accentButton"
        if self.make_button.objectName() != name:
            self.make_button.setObjectName(name)
            self.make_button.style().unpolish(self.make_button)
            self.make_button.style().polish(self.make_button)
        self.use_button.setVisible(bool(self.results))
        self._sync_arrows()
        self.progress.setVisible(self.busy)

    def show_error(self, text: str) -> None:
        self.message_label.setText(text)
        self.message_label.setVisible(bool(text))

    # --- hazırlama ---
    def start(self, *_) -> None:
        """Bir basış bir istektir; hatada kendiliğinden yeniden denenmez."""
        if self.busy or self.closed or not self.make_button.isEnabled():
            return
        self.show_error("")
        if self.provider() == FREE and not self.maker.cut.ready():
            if ask_download(self) and not self.busy and not self.closed:
                self._download()
            return
        self._make()

    def _run(self, stage: str, work, done) -> None:
        self.stage = stage
        self.progress.setRange(0, 0)
        self._sync()
        self._task = Task(work)
        self._task.finished.connect(done)
        self._task.progress.connect(self._progressed)
        self._task.start()

    def _progressed(self, done: int, total: int) -> None:
        if self.stage == "indir":
            self.progress.setRange(0, 1000)
            self.progress.setValue(min(1000, done * 1000 // max(1, total)))

    def _download(self) -> None:
        self._run("indir", lambda: self.maker.cut.download(self._report, self._is_closed), self._downloaded)

    def _report(self, done: int, total: int) -> None:
        self._task.progress.emit(done, total)

    def _is_closed(self) -> bool:
        return self.closed

    def _downloaded(self, _, error) -> None:
        self.stage = ""
        self._sync()
        if self.closed:
            self._settle()
        elif error is not None:
            if not isinstance(error, AiCancelled):
                self.show_error(str(error))
        else:
            self._make()

    def _make(self) -> None:
        request, maker = self._request(), self.maker
        self.paying = request.provider != FREE
        self._run("hazırla", lambda: maker.make(request), self._made)

    def _made(self, made, error) -> None:
        self.stage = ""
        if error is not None:
            if self.closed:
                self.failed.emit(str(error))
                self._settle()
            else:
                self._sync()
                self.show_error(str(error))
            return
        self.results.append(made)
        if self.closed:
            self._settle()
            return
        self._show(len(self.results) - 1)
        self._sync()

    # --- sonuçlar ---
    def _show(self, index: int) -> None:
        self.index = index
        made = self.results[index]
        image = QImage(str(made.raw))
        self.after.set_image(None if image.isNull() else image, "Sonuç gösterilemedi.")
        cost = f"Ücret: {made.cost:.2f} dolar. ".replace(".", ",", 1) if made.cost is not None else ""
        self.result_label.setText(cost + COMPARE)
        many = len(self.results) > 1
        self.count_label.setText(f"{index + 1} / {len(self.results)}")
        for w in (self.previous_button, self.count_label, self.next_button):
            w.setVisible(many)
        self._sync_arrows()
        self.result_row.show()

    def _sync_arrows(self) -> None:
        saving = self.stage == "kaydet"
        self.previous_button.setEnabled(not saving and self.index > 0)
        self.next_button.setEnabled(not saving and self.index < len(self.results) - 1)

    def _previous(self, *_) -> None:
        if self.previous_button.isEnabled():
            self._show(self.index - 1)

    def _next(self, *_) -> None:
        if self.next_button.isEnabled():
            self._show(self.index + 1)

    def _use(self, *_) -> None:
        if self.busy or not self.results:
            return
        self.show_error("")
        maker, raw = self.maker, self.results[self.index].raw
        self._run("kaydet", lambda: maker.keep(raw), self._kept_chosen)

    def _kept_chosen(self, path, error) -> None:
        self.stage = ""
        if error is not None:
            if self.closed:
                self.failed.emit(str(error))
                self._settle()
            else:
                self._sync()
                self.show_error(str(error))
            return
        del self.results[self.index]
        self.used.emit(path)
        if self.closed:
            self._settle()
        else:
            self.accept()

    # --- kapanış ---
    def done(self, code: int) -> None:
        if self.closed:
            return
        self.closed = True
        super().done(code)
        if not self.busy:
            self._settle()

    def closeEvent(self, event) -> None:
        self.reject()
        event.accept()

    def _settle(self) -> None:
        """Kapandıktan sonra: ücreti ödenmiş sonuçlar saklanır, ücretsizler silinir."""
        paid = [m.raw for m in self.results if m.paid]
        for m in self.results:
            if not m.paid:
                self.maker.discard(m.raw)
        self.results = []
        if not paid:
            self.stage = ""
            self.released.emit()
            return
        maker = self.maker
        self._run("kaydet", lambda: [maker.keep(raw) for raw in paid], self._settled)

    def _settled(self, paths, error) -> None:
        self.stage = ""
        for path in paths or []:
            self.kept.emit(path)
        if error is not None:
            self.failed.emit(str(error))  # dosya durur, sonraki açılışta kurtarılır
        self.released.emit()
