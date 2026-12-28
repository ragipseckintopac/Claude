"""Stüdyo sayfası: üç sütunu birleştirir ve klasik pencereye bağlar.

Fotoğraf listesi ve açıklama klasik pencerenindir; burası onları gösterir. Paylaşım yalnızca
``window._share`` ile başlar, ikinci bir paylaşım yolu yoktur.
"""
from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, QObject, QRunnable, QSize, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QColor, QIcon, QKeySequence, QPainter, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLabel, QMenu, QMessageBox, QPlainTextEdit,
    QPushButton, QScrollArea, QToolButton, QVBoxLayout, QWidget,
)

from ...publisher import MAX_CAPTION, MAX_IMAGES
from ...ui import captions_panel as cp
from ...ui.imageutil import count_hashtags
from ...ui.main_window import MAX_HASHTAGS
from ...ui.theme import COLORS, current_mode, theme_notifier
from ...ui.widgets import ICONS, svg_pixmap
from .. import palettes
from ..profile_bar import handle, shorten
from ..tag_bar import TagBar
from .avatar import AvatarStore, active_account, apply_to_classic, round_avatar
from .canvas import Canvas, StylePanel, TextBar, ToolBar
from .edit import Crop, EditError, Recipe, open_photo, render, save_jpeg
from .library import LibraryPanel
from .preview import FeedPreview, PostStrip, StoryPreview
from .session import EditSession
from .store import StudioStore
from .templates import TemplateStore, apply as apply_template

log = logging.getLogger(__name__)

SOURCE_SIDE = 6000  # kaydederken fotoğraf en çok bu kadar büyük açılır
ORIGINAL = Recipe(feed=Crop("ozgun"))  # gönderiye olduğu gibi eklenmiş fotoğraf
CHECK = "Instagram'da kontrol et"  # bu uyarı duruyorsa üzerine yazılmaz
DONE = {"paylaş": "paylaşılsın", "planla": "planlansın"}
MADE_ONLY = " Hazırladıklarım bölümünden ekleyebilirsin."
LIMIT = f"Bir gönderide en fazla {MAX_IMAGES} görsel olabilir."

ICONS.setdefault(
    "palette",
    '<circle cx="13.5" cy="6.5" r="1"/><circle cx="17.5" cy="10.5" r="1"/><circle cx="8.5" cy="7.5" r="1"/>'
    '<circle cx="6.5" cy="12.5" r="1"/><path d="M12 2a10 10 0 0 0 0 20c1.1 0 1.7-.9 1.7-1.7 0-.5-.2-.8-.5-1.1'
    'a1.7 1.7 0 0 1 1.3-2.8h1.9A5.6 5.6 0 0 0 22 10.8C22 6 17.5 2 12 2z"/>')


def ask_unsaved(parent, can_skip: bool = True, verb: str = "paylaş") -> str:
    """"add" | "skip" | "cancel"."""
    box = QMessageBox(parent)
    box.setWindowTitle(verb.capitalize())
    box.setText("Ortada açık olan görselin bu hâli gönderiye eklenmedi." if can_skip else
                f"Gönderi boş. Ortada açık olan görsel eklenip {DONE[verb]} mı?")
    add = box.addButton(f"Ekle ve {verb}", QMessageBox.AcceptRole)
    skip = box.addButton(f"Eklemeden {verb}", QMessageBox.AcceptRole) if can_skip else None
    cancel = box.addButton("Vazgeç", QMessageBox.RejectRole)
    box.setDefaultButton(cancel)
    box.setEscapeButton(cancel)
    box.exec()
    clicked = box.clickedButton()
    return "add" if clicked is add else "skip" if skip is not None and clicked is skip else "cancel"


class _Signals(QObject):
    done = Signal(object, str)


class _Job(QRunnable):
    """Büyük görseli arka planda hazırlar."""

    def __init__(self, work) -> None:
        super().__init__()
        self.work, self.signals = work, _Signals()

    def run(self) -> None:
        try:
            result, error = self.work(), ""
        except EditError as exc:
            result, error = None, str(exc)
        except OSError:
            result, error = None, "Görsel kaydedilemedi; diskte yer olduğunu kontrol et."
        except Exception:
            log.exception("Görsel hazırlanamadı")
            result, error = None, "Görsel hazırlanamadı."
        self.signals.done.emit(result, error)


def _free_path(folder: Path, name: str) -> Path:
    path, i = folder / f"{name}.jpg", 2
    while path.exists():
        path, i = folder / f"{name}-{i}.jpg", i + 1
    return path


class _CaptionBox(QPlainTextEdit):
    def sizeHint(self) -> QSize:
        return QSize(200, 74)  # kalan yeri doldurur, sütunu gereksiz uzatmaz


class _FillArea(QWidget):
    """İçindekini kalan yere sığdırır; onun istediği yükseklik sütunu uzatmaz."""

    def __init__(self, inner: QWidget) -> None:
        super().__init__()
        self._inner = inner
        inner.setParent(self)
        self.setMinimumHeight(150)

    def sizeHint(self) -> QSize:
        return QSize(200, 150)

    def resizeEvent(self, event) -> None:
        self._inner.setGeometry(self.rect())


class StudioPage(QWidget):
    classic_requested = Signal()
    plan_requested = Signal()  # gönderi hazır, saati sorulabilir

    def __init__(self, window) -> None:
        super().__init__()
        self.setObjectName("studio")
        self.setAttribute(Qt.WA_StyledBackground)
        self.window_ = window
        self.session = EditSession(self)
        self.store = StudioStore()
        self.templates = TemplateStore()
        self.avatars = AvatarStore()
        self.rendering = False
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)
        self._job: _Job | None = None
        self.close_guards: list = []  # eklentilerin kapanış soruları: False dönen kapanışı durdurur
        self._after = ""  # görsel eklenince ne yapılacak: "paylaş" | "planla"
        self._approved = None  # "Ekle ve paylaş" denildiği andaki gönderi
        self._shared_from_here = False
        self._work: dict[Path, Recipe] = {}  # eklenmemiş düzenlemeler
        self._sources: dict[Path, Path | None] = {}
        self._tried: Path | None = None
        self._syncing = False
        self._export_folder = ""

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self._build_left())
        body.addWidget(self._build_middle(), 1)
        body.addWidget(self._build_right())
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        col.addWidget(self._build_top())
        col.addLayout(body, 1)

        self._draw = QTimer(self)
        self._draw.setSingleShot(True)
        self._draw.setInterval(70)
        self._draw.timeout.connect(self._draw_previews)
        self.session.changed.connect(self._session_changed)
        undo = QShortcut(QKeySequence.Undo, self)
        undo.activated.connect(self.session.undo)
        theme_notifier().changed.connect(self._recolor)
        window.busy_changed.connect(self._busy_changed)
        manager = getattr(window, "profile_manager", None)
        if manager is not None:
            manager.changed.connect(self._account_changed)
        self._load_templates()
        self._recolor()
        if self.templates.warning:
            self.say(self.templates.warning)

    # --- düzen ---
    def _icon_button(self, icon: str, tip: str) -> QToolButton:
        b = QToolButton()
        b.setObjectName("iconButton")
        b.setToolTip(tip)
        b.setCursor(Qt.PointingHandCursor)
        b.setIconSize(QSize(18, 18))
        b.setPopupMode(QToolButton.InstantPopup)
        b.setProperty("icon_name", icon)
        self._icons.append(b)
        return b

    def _build_top(self) -> QFrame:
        w = self.window_
        self._icons: list[QToolButton] = []
        bar = QFrame()
        bar.setObjectName("studioTop")
        self.avatar_button = QToolButton()
        self.avatar_button.setObjectName("avatarButton")
        self.avatar_button.setIconSize(QSize(42, 42))
        self.avatar_button.setCursor(Qt.PointingHandCursor)
        self.avatar_button.setToolTip("Profil fotoğrafı")
        self.avatar_button.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(self.avatar_button)
        menu.addAction("Profil fotoğrafı seç…").triggered.connect(self.choose_avatar)
        self._remove_avatar = menu.addAction("Profil fotoğrafını kaldır")
        self._remove_avatar.triggered.connect(self.remove_avatar)
        self.avatar_button.setMenu(menu)
        self.title = QLabel()
        self.title.setObjectName("studioBrand")
        self.title.setTextFormat(Qt.PlainText)
        self.user = QLabel()
        self.user.setObjectName("muted")
        self.user.setTextFormat(Qt.PlainText)
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(self.title)
        names.addWidget(self.user)

        here = QPushButton("Stüdyo")
        here.setObjectName("navButton")
        here.setCheckable(True)
        here.setChecked(True)
        here.setEnabled(False)
        self.history_button = QPushButton("Geçmiş")
        self.history_button.clicked.connect(w.open_history)
        self.plans_button = QPushButton("Planlananlar")  # ikisini de Planla eklentisi gösterir
        self.plans_button.hide()
        self.classic_button = QPushButton("Klasik görünüm")
        self.classic_button.clicked.connect(self.classic_requested)
        self.post_button = QPushButton("Paylaşım hazırla")  # marka eklentisi gösterir
        self.post_button.hide()
        for b in (self.post_button, self.history_button, self.plans_button, self.classic_button):
            b.setObjectName("navButton")
            b.setCursor(Qt.PointingHandCursor)

        self.account_button = self._icon_button("user", "Hesaplar")
        self.palette_button = self._icon_button("palette", "Renkler")
        self.theme_button = self._icon_button("sun", "Gece / gündüz")
        self.settings_button = self._icon_button("gear", "Hesaplar ve ayarlar")
        self.settings_button.clicked.connect(w.settings_button.click)
        self.theme_button.setMenu(w.theme_button.menu())
        self.account_button.setVisible(getattr(w, "profile_manager", None) is not None)
        colors = QMenu(self.palette_button)
        group = QActionGroup(colors)
        self.palette_actions: dict[str, QAction] = {}
        for key, name in palettes.NAMES.items():
            action = QAction(name, colors, checkable=True)
            action.setData(key)
            dot = QPixmap(28, 28)
            dot.fill(Qt.transparent)
            p = QPainter(dot)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(palettes.SETS[key]["light"]["accent"]))
            p.drawEllipse(2, 2, 24, 24)
            p.end()
            action.setIcon(QIcon(dot))
            action.triggered.connect(self._palette_chosen)
            group.addAction(action)
            colors.addAction(action)
            self.palette_actions[key] = action
        self.palette_actions[palettes.load_palette()].setChecked(True)
        self.palette_button.setMenu(colors)

        row = QHBoxLayout(bar)
        row.setContentsMargins(16, 8, 16, 8)
        row.setSpacing(8)
        row.addWidget(self.avatar_button)
        row.addLayout(names)
        row.addSpacing(22)
        for b in (here, self.post_button, self.history_button, self.plans_button, self.classic_button):
            row.addWidget(b)
        row.addStretch(1)
        for b in (self.account_button, self.palette_button, self.theme_button, self.settings_button):
            row.addWidget(b)
        return bar

    def _build_left(self) -> QFrame:
        side = QFrame()
        side.setObjectName("studioSide")
        side.setFixedWidth(326)
        self.library = LibraryPanel(self.store)
        self.library.opened.connect(self.open_path)
        self.library.toggled.connect(self.toggle)
        self.library.delete_requested.connect(self.delete_made)
        self.library.template_chosen.connect(self.use_template)
        self.library.template_delete.connect(self.delete_template)
        self.library.template_save.connect(self.save_template)
        col = QVBoxLayout(side)
        col.setContentsMargins(0, 0, 0, 0)
        col.addWidget(self.library)
        return side

    def _build_middle(self) -> QWidget:
        self.tools = ToolBar(self.session)
        self.text_bar = TextBar(self.session)
        self.text_bar.hide()
        self.canvas = Canvas(self.session)
        self.canvas.dropped.connect(self.open_path)
        self.style_panel = StylePanel(self.session)
        self.style_panel.add_clicked.connect(self.add_current)
        self.style_panel.compare_button.pressed.connect(self._compare_on)
        self.style_panel.compare_button.released.connect(self._compare_off)
        self.tools.text_button.toggled.connect(self._text_toggled)
        self.notice = QLabel()
        self.notice.setObjectName("warning")
        self.notice.setWordWrap(True)
        self.notice.hide()
        top = QHBoxLayout()
        top.addStretch(1)
        top.addWidget(self.tools)
        top.addStretch(1)
        middle = QWidget()
        col = QVBoxLayout(middle)
        col.setContentsMargins(16, 12, 16, 14)
        col.setSpacing(10)
        col.addLayout(top)
        col.addWidget(self.text_bar)
        col.addWidget(self.notice)
        col.addWidget(self.canvas, 1)
        col.addWidget(self.style_panel)
        return middle

    def _build_right(self) -> QFrame:
        w = self.window_
        title = QLabel("Canlı önizleme")
        title.setObjectName("studioTitle")
        self.kind = QLabel()
        self.kind.setObjectName("muted")
        head = QHBoxLayout()
        head.addWidget(title, 1)
        head.addWidget(self.kind)

        self.feed, self.story = FeedPreview(), StoryPreview()
        self.feed.clicked.connect(self._show_feed)
        self.story.clicked.connect(self._show_story)
        previews = QHBoxLayout()
        previews.setSpacing(12)
        for name, widget in (("Gönderi", self.feed), ("Hikâye (9:16)", self.story)):
            label = QLabel(name)
            label.setObjectName("muted")
            cell = QVBoxLayout()
            cell.setSpacing(4)
            cell.addWidget(label)
            cell.addWidget(widget)
            cell.addStretch(1)
            previews.addLayout(cell)
        previews.addStretch(1)
        self.strip = PostStrip()
        self.strip.selected.connect(self._strip_selected)
        self.strip.removed.connect(w._remove_image)
        self.strip.make_cover.connect(self._make_cover)

        caption_title = QLabel("Açıklama")
        caption_title.setObjectName("studioTitle")
        self.captions_button = QPushButton("Kayıtlı açıklamalar")
        self.captions_button.setObjectName("linkButton")
        self.captions_button.setCheckable(True)
        self.captions_button.setCursor(Qt.PointingHandCursor)
        self.captions_button.toggled.connect(self._toggle_captions)
        caption_head = QHBoxLayout()
        caption_head.addWidget(caption_title, 1)
        caption_head.addWidget(self.captions_button)
        self.caption_edit = _CaptionBox()
        self.caption_edit.setPlaceholderText("Gönderi açıklamasını yaz…")
        self.caption_edit.setMinimumHeight(74)
        self.caption_edit.textChanged.connect(self._caption_typed)
        self.captions_panel = cp.CaptionsPanel(w.captions, current_text=self.caption_edit.toPlainText)
        self.captions_panel.chosen.connect(self._caption_chosen)
        self.captions_area = _FillArea(self.captions_panel)
        self.captions_area.hide()
        shared = getattr(w, "_addons", {}).get("etiket_gruplari")
        self.tag_bar = TagBar(w, shared.store if shared is not None else None)
        self.tags, self.counter = QLabel(), QLabel()
        counts = QHBoxLayout()
        for label in (self.tags, self.counter):
            label.setObjectName("muted")
        counts.addWidget(self.tags, 1)
        counts.addWidget(self.counter)

        inner = QWidget()
        col = QVBoxLayout(inner)
        col.setContentsMargins(14, 14, 8, 8)
        col.setSpacing(8)
        col.addLayout(head)
        col.addLayout(previews)
        col.addWidget(self.strip)
        col.addLayout(caption_head)
        col.addWidget(self.captions_area, 1)
        col.addWidget(self.caption_edit, 1)
        col.addLayout(counts)
        col.addWidget(self.tag_bar)
        self.right_scroll = scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(inner)

        self.status = QLabel()
        self.status.setObjectName("studioStatus")
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.target_label = QLabel()
        self.target_label.setObjectName("studioTarget")
        self.target_label.setTextFormat(Qt.PlainText)
        self.save_button = QPushButton("Bilgisayara kaydet")
        self.save_button.setObjectName("plainButton")
        self.save_button.setCursor(Qt.PointingHandCursor)
        menu = QMenu(self.save_button)
        for kind, name in (("feed", "Gönderi görseli"), ("story", "Hikâye görseli"), ("both", "İkisi de")):
            action = menu.addAction(name)
            action.setData(kind)
            action.triggered.connect(self._export_chosen)
        self.save_button.setMenu(menu)
        self.share_button = QPushButton("Paylaş")
        self.share_button.setObjectName("studioShare")
        self.share_button.setCursor(Qt.PointingHandCursor)
        self.share_button.setIconSize(QSize(16, 16))
        self.share_button.clicked.connect(self.share)
        self.plan_button = QPushButton("Planla")
        self.plan_button.setObjectName("plainButton")
        self.plan_button.setCursor(Qt.PointingHandCursor)
        self.plan_button.clicked.connect(self.plan)
        self.plan_button.hide()
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addWidget(self.save_button)
        buttons.addWidget(self.plan_button)
        buttons.addWidget(self.share_button, 1)
        foot = QFrame()
        foot.setObjectName("studioFoot")
        end = QVBoxLayout(foot)
        end.setContentsMargins(14, 10, 14, 14)
        end.setSpacing(8)
        end.addWidget(self.status)
        end.addWidget(self.target_label)
        end.addLayout(buttons)

        side = QFrame()
        side.setObjectName("studioSideRight")
        side.setFixedWidth(398)
        col = QVBoxLayout(side)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        col.addWidget(scroll, 1)
        col.addWidget(foot)
        return side

    # --- görünüm ---
    def _recolor(self, *_) -> None:
        c = COLORS
        for b in self._icons:
            name = b.property("icon_name")
            if name == "sun" and current_mode() == "dark":
                name = "moon"
            b.setIcon(QIcon(svg_pixmap(name, 18)))
        self.share_button.setIcon(QIcon(svg_pixmap("send", 16, c["on_accent"])))
        self.setStyleSheet(f"""
QWidget#studio {{ background: {c['bg']}; }}
QFrame#studioTop {{ background: {c['card']}; border-bottom: 1px solid {c['line']}; }}
QFrame#studioSide {{ background: {c['card']}; border-right: 1px solid {c['line']}; }}
QFrame#studioSideRight {{ background: {c['card']}; border-left: 1px solid {c['line']}; }}
QFrame#studioFoot {{ background: {c['card']}; border-top: 1px solid {c['line']}; }}
QToolButton#avatarButton {{ border: none; background: transparent; padding: 0; }}
QToolButton#avatarButton::menu-indicator {{ image: none; width: 0; }}
QLabel#studioBrand {{ font-size: 16px; font-weight: 700; }}
QLabel#studioTitle {{ font-size: 14px; font-weight: 700; }}
QLabel#studioStatus {{ color: {c['ink']}; }}
QLabel#studioNote {{ color: {c['ink']}; background: {c['accent_soft']}; border-radius: 10px;
    padding: 8px 12px; }}
QLabel#studioTarget {{ color: {c['muted']}; font-weight: 600; }}
QPushButton#navButton {{ background: transparent; border: none; border-radius: 10px; padding: 8px 14px;
    color: {c['muted']}; font-weight: 600; }}
QPushButton#navButton:hover {{ background: {c['soft']}; color: {c['ink']}; }}
QPushButton#navButton:checked {{ background: {c['accent_soft']}; color: {c['accent']}; }}
QFrame#segment {{ background: {c['soft']}; border: 1px solid {c['line']}; border-radius: 11px; }}
QPushButton#segmentButton {{ background: transparent; border: none; border-radius: 8px; padding: 6px 4px;
    color: {c['muted']}; font-size: 12px; }}
QPushButton#segmentButton:checked {{ background: {c['card']}; color: {c['accent']}; font-weight: 600; }}
QListView#photoGrid {{ background: transparent; border: none; }}
QPushButton#outlineButton {{ background: {c['card']}; color: {c['accent']}; border: 1px solid {c['accent']};
    border-radius: 10px; padding: 7px 14px; font-weight: 600; }}
QPushButton#outlineButton:hover {{ background: {c['accent_soft']}; }}
QPushButton#outlineButton::menu-indicator {{ image: none; width: 0; }}
QPushButton#primaryButton, QPushButton#studioShare {{ background: {c['accent']}; color: {c['on_accent']};
    border: none; border-radius: 11px; padding: 10px 18px; font-weight: 700; }}
QPushButton#studioShare {{ padding: 12px 14px; font-size: 14px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {c['grad_start']}, stop:1 {c['grad_end']}); }}
QPushButton#primaryButton:hover, QPushButton#studioShare:hover {{ background: {c['accent_hover']}; }}
QPushButton#primaryButton:disabled, QPushButton#studioShare:disabled {{ background: {c['line']};
    color: {c['muted']}; }}
QPushButton#plainButton {{ background: {c['soft']}; color: {c['ink']}; border: 1px solid {c['line']};
    border-radius: 11px; padding: 9px 14px; }}
QPushButton#plainButton:hover {{ border-color: {c['accent']}; }}
QPushButton#plainButton:disabled {{ color: {c['muted']}; }}
QPushButton#plainButton::menu-indicator {{ image: none; width: 0; }}
QPushButton#linkButton {{ background: transparent; border: none; color: {c['accent']}; padding: 4px 6px;
    font-weight: 600; }}
QPushButton#linkButton:disabled {{ color: {c['muted']}; }}
QFrame#toolBar {{ background: {c['card']}; border: 1px solid {c['line']}; border-radius: 13px; }}
QPushButton#toolButton {{ background: transparent; border: none; border-radius: 9px; padding: 7px 12px; }}
QPushButton#toolButton[tight="true"] {{ padding: 7px 9px; }}
QPushButton#toolButton:hover {{ background: {c['soft']}; }}
QPushButton#toolButton:checked {{ background: {c['accent_soft']}; color: {c['accent']}; }}
QPushButton#toolButton:disabled {{ color: {c['muted']}; }}
QFrame#stylePanel {{ background: {c['card']}; border: 1px solid {c['line']}; border-radius: 16px; }}
QPushButton#templateButton {{ background: {c['soft']}; border: 1px solid {c['line']}; border-radius: 11px;
    padding: 12px; text-align: left; font-weight: 600; }}
QPushButton#templateButton:hover {{ border-color: {c['accent']}; }}
QPushButton#templateDelete {{ background: transparent; border: none; color: {c['muted']}; font-size: 18px;
    padding: 6px 10px; }}
QPushButton#templateDelete:hover {{ color: {c['danger']}; }}
QFrame#feedPreview {{ background: {c['card']}; border: 1px solid {c['line']}; border-radius: 12px; }}
QFrame#feedPreview[active="true"] {{ border: 2px solid {c['accent']}; }}
QLabel#previewUser {{ font-weight: 600; font-size: 12px; }}
QLabel#previewCaption {{ font-size: 11px; }}
QSlider::groove:horizontal {{ height: 4px; border-radius: 2px; background: {c['dash']}; }}
QSlider::sub-page:horizontal {{ height: 4px; border-radius: 2px; background: {c['accent']}; }}
QSlider::handle:horizontal {{ width: 16px; height: 16px; margin: -6px 0; border-radius: 8px;
    background: {c['accent']}; }}
QSlider::sub-page:horizontal:disabled, QSlider::handle:horizontal:disabled {{ background: {c['dash']}; }}
""")
        self._account_changed()

    def _palette_chosen(self, *_) -> None:
        name = self.sender().data()
        try:
            palettes.save_palette(name)
        except OSError:
            pass
        palettes.apply_palette(name)

    def say(self, text: str) -> None:
        """Alttaki durum satırı. "Kontrol et" uyarısı silinmesin: gönderi paylaşılmış olabilir."""
        if CHECK in self.window_.status_label.text():
            self._note(text if text != "Hazır" else "")
            return
        self.window_.status_label.setText(text)

    def show_status(self, text: str) -> None:
        self.status.setText(text)

    def _note(self, text: str, good: bool = False) -> None:
        self.notice.setObjectName("studioNote" if good else "warning")
        self.notice.style().unpolish(self.notice)
        self.notice.style().polish(self.notice)
        self.notice.setText(text)
        self.notice.setVisible(bool(text))

    # --- hesap ve profil fotoğrafı ---
    def _account_changed(self) -> None:
        w = self.window_
        profile_id, label, user = active_account(w)
        manager = getattr(w, "profile_manager", None)
        profile = manager.store.active() if manager else None
        name = handle(profile) if profile else f"@{user}"
        path = self.avatars.get(profile_id)
        self.avatar_button.setIcon(QIcon(round_avatar(path, label, 42)))
        self._remove_avatar.setEnabled(path is not None)
        self.title.setText(shorten(label))
        self.title.setToolTip(label)
        self.user.setText(name)
        self.target_label.setText(
            "Paylaşmak için önce hesabını ekle" if manager and profile is None
            else f"Gönderi {name} hesabına gidecek")
        plain = profile.username or shorten(label) if profile else user
        self.feed.set_account(plain, round_avatar(path, label, 28))
        self.story.set_account(plain, round_avatar(path, label, 24, ring=False))
        apply_to_classic(w, self.avatars)
        if manager is not None:
            self.account_button.setMenu(manager.button.menu())

    def choose_avatar(self, *_) -> None:
        name, _ = QFileDialog.getOpenFileName(self, "Profil fotoğrafı seç", "",
                                              "Görseller (*.jpg *.jpeg *.png *.webp)")
        if not name:
            return
        try:
            self.avatars.set(active_account(self.window_)[0], Path(name))
        except EditError as exc:
            self.say(str(exc))
        except OSError:
            self.say("Profil fotoğrafı kaydedilemedi.")
        self._account_changed()

    def remove_avatar(self, *_) -> None:
        try:
            self.avatars.remove(active_account(self.window_)[0])
        except OSError:
            self.say("Profil fotoğrafı kaldırılamadı.")
        self._account_changed()

    # --- klasik pencereyle eşitleme ---
    def _source(self, path: Path) -> Path | None:
        if path not in self._sources:
            info = self.store.info(path)
            self._sources[path] = info[0] if info else None
        return self._sources[path]

    def marks(self) -> set[Path]:
        paths = {Path(p) for p in self.window_.image_paths}
        return paths | {s for s in map(self._source, paths) if s is not None}

    def unsaved(self) -> bool:
        s = self.session
        return s.photo is not None and (s.dirty or s.saved not in self.window_.image_paths)

    def sync(self) -> None:
        """Klasik pencerede ne varsa burada da o görünür."""
        if self._syncing:
            return
        self._syncing = True
        try:
            self._sync()
        finally:
            self._syncing = False

    def _sync(self) -> None:
        w, s = self.window_, self.session
        paths = [Path(p) for p in w.image_paths]
        if self.rendering:
            w.share_button.setEnabled(False)  # eski görsel paylaşılmasın
        text = w.caption_edit.toPlainText()
        if self.caption_edit.toPlainText() != text:
            self.caption_edit.setPlainText(text)
        self.caption_edit.setReadOnly(w._busy)
        self.feed.set_caption(text)
        self.counter.setText(w.counter_label.text())
        self.tags.setText(w.hashtag_label.text())
        self.kind.setText("" if not paths else "1 görsel" if len(paths) == 1
                          else f"{len(paths)} görsel · kaydırmalı")

        before = [t.path for t in self.strip.tiles]
        if self._shared_from_here and not w._busy and not paths:
            # Paylaşıldı: aynı görsel yanlışlıkla ikinci kez paylaşılmasın.
            self._shared_from_here = False
            if s.photo is not None and not s.dirty and s.saved in before:
                s.close()
        elif paths and not self.rendering:
            first = paths[0]
            gone = s.saved in before and s.saved not in paths and not s.dirty
            if (s.photo is None or gone) and self._tried != first:
                self._tried = first
                self.open_path(first)
        if not paths:
            self._tried = None
        self.strip.set_items(paths, s.saved)
        self.strip.setVisible(bool(paths))
        marks = self.marks()
        self.library.set_marks(marks)
        self._sync_buttons()

    def _sync_buttons(self) -> None:
        w, s = self.window_, self.session
        idle = not w._busy and not self.rendering
        paths = w.image_paths
        self.style_panel.set_state(s.saved in paths and s.saved is not None, idle and self.unsaved())
        self.share_button.setEnabled(idle and (w.share_button.isEnabled() if paths
                                               else s.photo is not None and self._caption_fits()))
        self.plan_button.setEnabled(self.share_button.isEnabled())
        self.strip.set_locked(not idle)
        self.share_button.setText("Hazırlanıyor…" if self.rendering else
                                  "Paylaşılıyor…" if w._busy else "Paylaş")
        self.save_button.setEnabled(s.photo is not None and idle)
        self.tools.ai_button.setEnabled(s.photo is not None and idle)
        self.captions_button.setEnabled(not w._busy)
        self.settings_button.setEnabled(not w._busy)
        self.account_button.setEnabled(idle)
        self.library.save_template_button.setEnabled(s.photo is not None)
        if w._busy:
            self.captions_button.setChecked(False)
        self.library.set_current(s.saved if s.saved is not None and self.store.owns(s.saved)
                                 and self.library.tabs["made"].isChecked() else s.photo)

    def _caption_fits(self) -> bool:
        text = self.window_.caption_edit.toPlainText()
        return len(text) <= MAX_CAPTION and count_hashtags(text) <= MAX_HASHTAGS

    def _busy_changed(self, busy: bool) -> None:
        if busy:
            sharing = getattr(self.window_, "_sharing", None)
            self._shared_from_here = bool(sharing and sharing[2])
        else:
            # Başarıda liste hemen boşalır; boşalmadıysa paylaşım başarısızdır.
            QTimer.singleShot(0, self._forget_share)

    def _forget_share(self) -> None:
        if not self.window_._busy:
            self._shared_from_here = False

    def _session_changed(self) -> None:
        if not self._draw.isActive():
            self._draw.start()
        self.feed.set_active(self.session.target == "feed")
        self.story.set_active(self.session.target == "story")
        self._sync_buttons()

    def _draw_previews(self) -> None:
        has = self.session.photo is not None
        self.feed.set_image(self.session.preview("feed") if has else None)
        self.story.set_image(self.session.preview("story") if has else None)

    # --- fotoğraf açma ---
    def _remember(self) -> None:
        s = self.session
        if s.photo is None:
            return
        s.commit()
        key = s.saved or s.photo
        if s.dirty and (s.saved is not None or s.recipe != Recipe()):
            self._work[key] = s.recipe
        else:
            self._work.pop(key, None)

    def _in_post(self, path: Path) -> list[Path]:
        return [p for p in map(Path, self.window_.image_paths) if p == path or self._source(p) == path]

    def open_path(self, path) -> bool:
        path = Path(path)
        found = self._in_post(path)
        if found:
            path = found[0]
        source, recipe, saved = path, Recipe(), None
        info = self.store.info(path)
        if info and info[0].is_file():
            source, recipe = info
            saved = path
        elif found or self.store.owns(path):
            recipe, saved = ORIGINAL, path
        self._remember()
        try:
            self.session.open(source, recipe, saved)
        except EditError as exc:
            self.say(str(exc))
            return False
        self._note("")
        work = self._work.get(saved or source)
        if work is not None:
            self.session.set(**{f: getattr(work, f) for f in Recipe.__dataclass_fields__})
            self.session.commit()
        if self.session.text.text:
            self.tools.text_button.setChecked(True)
        self.strip.set_items([t.path for t in self.strip.tiles], self.session.saved)
        return True

    def _strip_selected(self, index: int) -> None:
        if 0 <= index < len(self.window_.image_paths):
            self.open_path(self.window_.image_paths[index])

    def _make_cover(self, index: int) -> None:
        if 0 < index < len(self.window_.image_paths):
            self.window_._move_image(index, 0)

    def toggle(self, path) -> None:
        """Yuvarlağa tıklandı: gönderideyse çıkarır, değilse ekler."""
        w, path = self.window_, Path(path)
        if w._busy or self.rendering:
            return
        found = self._in_post(path)
        if found:
            for item in found:
                w._remove_image([Path(p) for p in w.image_paths].index(item))
            return
        if self._work.get(path) is not None and path not in (self.session.photo, self.session.saved):
            if not self.open_path(path):
                return
        if path in (self.session.photo, self.session.saved):
            self.add_current()  # ekranda düzenlenmiş hâli eklenir
            return
        if len(w.image_paths) >= MAX_IMAGES:
            self.say(LIMIT)
            return
        try:
            open_photo(path, 200)
        except EditError as exc:
            self.say(str(exc))
            return
        w.add_images([path])

    # --- gönderiye ekleme ---
    def _start(self, work, done) -> None:
        self.rendering = True
        self._job = _Job(work)
        self._job.setAutoDelete(False)
        self._job.signals.done.connect(done)
        self.window_._refresh()
        self._pool.start(self._job)

    def _finished(self) -> None:
        self._job = None
        self.rendering = False
        self.window_._refresh()

    def add_current(self, *_) -> bool:
        w, s = self.window_, self.session
        if s.photo is None or w._busy or self.rendering or not self.unsaved():
            return False
        s.commit()
        paths = [Path(p) for p in w.image_paths]
        if s.saved not in paths and len(paths) >= MAX_IMAGES:
            self.say(LIMIT)
            return False
        if not s.dirty and s.saved.is_file():  # hazır görsel, yeniden üretmeye gerek yok
            self._place(s.saved, None)
            self._after_add()
            return True
        source, recipe = s.photo, s.recipe
        self._pending = (source, recipe, s.saved, paths)
        store = self.store
        self._note("")
        self._start(lambda: store.add(render(open_photo(source, SOURCE_SIDE), recipe, "feed"),
                                      source, recipe), self._added)
        return True

    def _place(self, path: Path, replace: Path | None) -> None:
        w = self.window_
        paths = [Path(p) for p in w.image_paths]
        if replace in paths:
            w.image_paths[paths.index(replace)] = path
        else:
            w.image_paths.append(path)
        w._images_changed()
        self.say("Hazır")

    def _added(self, path, error: str) -> None:
        source, recipe, replace, before = self._pending
        w, s = self.window_, self.session
        after, self._after = self._after, ""
        approved = after and self._content() == self._approved
        self.library.refresh()
        if error:
            self._finished()
            self._note(error)
            return
        if w._busy or [Path(p) for p in w.image_paths] != before:
            # Gönderi bu arada değişti: içine kendiliğinden bir şey katılmaz.
            self._finished()
            self._note("Görsel hazır ama gönderi bu arada değiştiği için eklenmedi." + MADE_ONLY)
            return
        # Önce tuval işaretlenir: liste değişince eşitleme eski dosyayı arar.
        self._work.pop(replace or source, None)
        if s.photo == source and s.saved == replace:
            s.mark_saved(path, recipe)
        self.rendering = False
        self._place(path, replace)
        self._finished()
        if after:
            if approved and not self.unsaved():
                self._go(after)  # başka bekleyen değişiklik varsa o da sorulur
            else:
                self._note("Görsel eklendi. Bu arada bir şey değiştiği için "
                           + ("paylaşılmadı; kontrol edip Paylaş'a bas." if after == "paylaş" else
                              "planlanmadı; kontrol edip Planla'ya bas."))

    def _after_add(self) -> None:
        after, self._after = self._after, ""
        if after:
            self._go(after)

    # --- paylaşma ve kaydetme ---
    def _content(self):
        """Kullanıcının onayladığı şey: açıklama ve hedef hesap. Görseller ayrıca karşılaştırılır."""
        w = self.window_
        return w.caption_edit.toPlainText(), w.config.account_id, active_account(w)[0]

    def _waiting_edit(self) -> Path | None:
        """Gönderide olup değiştirilen ama güncellenmeyen, ortada açık olmayan görsel."""
        return next((p for p in map(Path, self.window_.image_paths)
                     if p in self._work and p != self.session.saved), None)

    def share(self, *_) -> None:
        self._go("paylaş")

    def plan(self, *_) -> None:
        self._go("planla")

    def _go(self, verb: str) -> None:
        """Paylaş ve Planla aynı denetimlerden geçer; yalnızca son adım farklıdır."""
        w = self.window_
        if w._busy or self.rendering:
            return
        self.session.commit()
        if not self.unsaved():
            waiting = self._waiting_edit()
            if waiting is not None:
                self.open_path(waiting)  # neyin sorulduğu ortada görünsün
        if self.unsaved():
            choice = ask_unsaved(self, bool(w.image_paths), verb)
            if w._busy or self.rendering or choice == "cancel":
                return
            if choice == "add":
                self._after, self._approved = verb, self._content()
                if not self.add_current():
                    self._after = ""
                return
        w._refresh()
        if w.share_button.isEnabled():  # klasik ekranın sınırları burada da geçerli
            if verb == "planla":
                self.plan_requested.emit()
            else:
                w._share()

    def post_taken(self) -> None:
        """Gönderi plana alındı: ekran, paylaşımdan sonraki gibi temizlenir."""
        w = self.window_
        self._shared_from_here = True
        w.caption_edit.clear()
        w._clear_images()
        self._shared_from_here = False

    def _export_chosen(self, *_) -> None:
        self.export(self.sender().data())

    def export(self, kind: str) -> None:
        s = self.session
        if s.photo is None or self.rendering or self.window_._busy:
            return
        s.commit()
        chosen = QFileDialog.getExistingDirectory(self, "Nereye kaydedilsin?", self._export_folder)
        if not chosen or s.photo is None or self.rendering or self.window_._busy:
            return
        self._export_folder = chosen
        source, recipe, folder = s.photo, s.recipe, Path(chosen)
        targets = [("feed", "gonderi"), ("story", "hikaye")]

        def work():
            photo, written = open_photo(source, SOURCE_SIDE), []
            for target, name in targets:
                if kind in (target, "both"):
                    path = _free_path(folder, f"{source.stem}-{name}")
                    save_jpeg(render(photo, recipe, target), path)
                    written.append(path.name)
            return written

        self._note("Kaydediliyor…", good=True)
        self._start(work, self._exported)

    def _exported(self, names, error: str) -> None:
        self._finished()
        self._note(error or f"Bilgisayara kaydedildi: {', '.join(names)}", good=not error)

    def delete_made(self, path) -> None:
        w, path = self.window_, Path(path)
        if path in {Path(p) for p in w.paths_in_use()}:
            self.say("Bu görsel şu an gönderide. Önce gönderiden çıkar, sonra sil.")
            return
        if not cp.confirm_delete(self, "Bu görsel"):
            return
        self.store.delete(path)
        self._work.pop(path, None)
        if self.session.saved == path:
            self.session.mark_saved(None, None)
        self.library.refresh()
        self._sync_buttons()

    # --- açıklama ---
    def _caption_typed(self) -> None:
        if self._syncing:
            return
        text = self.caption_edit.toPlainText()
        if self.window_.caption_edit.toPlainText() != text:
            self.window_.caption_edit.setPlainText(text)

    def _toggle_captions(self, on: bool) -> None:
        if on:
            self.captions_panel.refresh()
        for widget in (self.caption_edit, self.tags, self.counter, self.tag_bar):
            widget.setVisible(not on)  # liste kutunun yerini alır, sütun taşmaz
        self.captions_area.setVisible(on)

    def _caption_chosen(self, cap_id: str) -> None:
        self.window_._choose_caption(cap_id)
        self.captions_button.setChecked(False)

    # --- şablonlar ---
    def _load_templates(self) -> None:
        self.library.set_templates([(t.id, t.name, t.builtin) for t in self.templates.list()])

    def use_template(self, template_id: str) -> None:
        template = self.templates.get(template_id)
        if template is None:
            return
        if self.session.photo is None:
            self.say("Şablonu uygulamak için önce bir fotoğraf aç.")
            return
        new = apply_template(template, self.session.recipe)
        self.session.commit()
        self.session.set(**{f: getattr(new, f) for f in Recipe.__dataclass_fields__})
        self.session.commit()
        if new.feed_text.text or new.story_text.text:
            self.tools.text_button.setChecked(True)

    def save_template(self) -> None:
        name, ok = QInputDialog.getText(self, "Şablon kaydet", "Şablonun adı:")
        if not ok:
            return
        try:
            self.templates.add(name, self.session.recipe)
        except ValueError as exc:
            self.say(str(exc))
        except OSError:
            self.say("Şablon kaydedilemedi.")
        self._load_templates()

    def delete_template(self, template_id: str) -> None:
        template = self.templates.get(template_id)
        if template is None or not cp.confirm_delete(self, f"“{template.name}” şablonu"):
            return
        try:
            self.templates.delete(template_id)
        except OSError:
            self.say("Şablon silinemedi.")
        self._load_templates()

    # --- küçük bağlantılar ---
    def _show_feed(self) -> None:
        self.session.set_target("feed")

    def _show_story(self) -> None:
        self.session.set_target("story")

    def _text_toggled(self, on: bool) -> None:
        self.text_bar.setVisible(on)
        if on:
            self.text_bar.edit.setFocus()

    def _compare_on(self) -> None:
        self.canvas.set_compare(True)

    def _compare_off(self) -> None:
        self.canvas.set_compare(False)

    def may_close(self) -> bool:
        if self._after:
            self.say("Görsel hazırlanıyor ve ardından "
                     + ("paylaşılacak" if self._after == "paylaş" else "planlanacak")
                     + ". Bitince pencereyi kapatabilirsin.")
            return False
        return all(guard() for guard in self.close_guards)

    def shutdown(self) -> None:
        self._after = ""  # pencere kapandıktan sonra hiçbir şey paylaşılmaz
        self._pool.waitForDone(10000)
        # Biten görselin sonucu şimdi işlenir; yoksa taslağa girmez.
        QCoreApplication.sendPostedEvents(self, QEvent.MetaCall)
        self.library.shutdown()


def attach(page: StudioPage) -> None:
    """Pencerenin iki noktasını sarar. Asıl işlev her zaman önce ve aynen çalışır."""
    window = page.window_
    refresh, set_text = window._refresh, window.status_label.setText

    def refresh_and_sync() -> None:
        refresh()
        try:
            page.sync()
        except Exception:  # stüdyodaki hata paylaşımı bozmamalı
            log.exception("Stüdyo eşitlenemedi")

    def set_text_both(text: str) -> None:
        set_text(text)
        try:
            page.show_status(text)
        except Exception:
            log.exception("Durum yazısı stüdyoda gösterilemedi")

    page.show_status(window.status_label.text())
    window._refresh = refresh_and_sync
    window.status_label.setText = set_text_both
    page.sync()
