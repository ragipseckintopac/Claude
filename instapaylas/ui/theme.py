"""Gündüz ve gece temaları (kullanıcının paletlerinden), anında geçiş."""
from __future__ import annotations

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

PALETTES: dict[str, dict[str, str]] = {
    "light": {
        "bg": "#FBF4EC", "card": "#FFFFFF", "soft": "#F6F0F8", "ink": "#2E2A36",
        "muted": "#67606E", "line": "#ECE3EE", "dash": "#D9CBE0",
        "accent": "#4F6BA6", "accent_hover": "#44609A", "accent_soft": "#E9ECF7",
        "lilac": "#E4D3E8", "peri": "#B3AFD6",
        "ok": "#37725D", "ok_soft": "#86C5AE", "danger": "#B4475A", "danger_soft": "#F6E3E7",
        "on_accent": "#FFFFFF", "grad_start": "#5A70AE", "grad_end": "#4F6BA6",
    },
    "dark": {
        "bg": "#101018", "card": "#1A1D2B", "soft": "#22263A", "ink": "#ECE8F2",
        "muted": "#A49FB8", "line": "#2C3150", "dash": "#3F4670",
        "accent": "#8689B8", "accent_hover": "#9A9DCA", "accent_soft": "#1A2350",
        "lilac": "#C7B0C4", "peri": "#3F5A8C",
        "ok": "#7CC4A8", "ok_soft": "#1E3A33", "danger": "#E08A9A", "danger_soft": "#3A1F28",
        "on_accent": "#101018", "grad_start": "#8689B8", "grad_end": "#C7B0C4",
    },
}

COLORS: dict[str, str] = dict(PALETTES["light"])
_state = {"mode": "light"}


class ThemeNotifier(QObject):
    changed = Signal(str)


_notifier: ThemeNotifier | None = None


def theme_notifier() -> ThemeNotifier:
    global _notifier
    if _notifier is None:
        _notifier = ThemeNotifier()
    return _notifier


def _lum(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def current_mode() -> str:
    return _state["mode"]


def resolve_mode(mode: str) -> str:
    if mode in ("light", "dark"):
        return mode
    app = QApplication.instance()
    try:
        if app is not None and app.styleHints().colorScheme() == Qt.ColorScheme.Dark:
            return "dark"
    except AttributeError:
        pass
    return "light"


def stylesheet(c: dict) -> str:
    return f"""
QWidget {{ color: {c['ink']}; font-size: 13px; }}
QMainWindow, QDialog, #root {{ background: {c['bg']}; }}
#card {{ background: {c['card']}; border: 1px solid {c['line']}; border-radius: 18px; }}
#historyCard {{ background: {c['card']}; border: 1px solid {c['line']}; border-radius: 16px; }}
#historyCard:hover {{ border-color: {c['dash']}; }}
#sectionLabel {{ color: {c['muted']}; font-size: 11px; font-weight: 600; letter-spacing: 1px; }}
#muted {{ color: {c['muted']}; font-size: 12px; }}
#warning {{ color: {c['danger']}; background: {c['danger_soft']}; border-radius: 10px; padding: 8px 12px; }}
#brandTitle {{ font-family: Georgia, 'Times New Roman', serif; font-size: 22px; font-weight: 600; }}
#logo {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {c['lilac']}, stop:1 {c['peri']});
         color: {c['ink']}; border-radius: 14px; font-family: Georgia, serif; font-size: 22px; font-weight: 600; }}
#chip {{ background: {c['card']}; border: 1px solid {c['line']}; border-radius: 17px; padding: 6px 14px; }}
#iconButton {{ background: {c['card']}; border: 1px solid {c['line']}; border-radius: 12px;
               min-width: 36px; min-height: 36px; font-size: 16px; }}
#iconButton:hover {{ border-color: {c['dash']}; background: {c['soft']}; }}
#iconButton::menu-indicator {{ image: none; width: 0; }}
#dropZone {{ background: {c['soft']}; border: 2px dashed {c['dash']}; border-radius: 14px; }}
#dropZone[dragActive="true"] {{ border-color: {c['accent']}; background: {c['accent_soft']}; }}
#dropIcon {{ background: {c['accent_soft']}; color: {c['accent']}; border-radius: 12px; font-size: 20px; }}
#darkButton {{ background: {c['ink']}; color: {c['bg']}; border: none; border-radius: 12px;
               padding: 10px 18px; font-weight: 600; }}
#darkButton:disabled {{ background: {c['dash']}; }}
#ghostButton {{ background: transparent; color: {c['muted']}; border: 1px solid {c['line']};
                border-radius: 12px; padding: 7px 14px; }}
#ghostButton:hover {{ color: {c['ink']}; border-color: {c['dash']}; background: {c['soft']}; }}
#ghostButton:checked {{ color: {c['accent']}; border-color: {c['accent']}; background: {c['accent_soft']}; }}
#ghostButton:disabled {{ color: {c['dash']}; }}
#dangerButton {{ background: {c['danger_soft']}; color: {c['danger']}; border: none; border-radius: 12px;
                 padding: 7px 14px; font-weight: 600; }}
#accentButton {{ background: {c['accent']}; color: {c['on_accent']}; border: none; border-radius: 12px;
                 padding: 8px 16px; font-weight: 600; }}
#accentButton:hover {{ background: {c['accent_hover']}; }}
#accentButton:disabled {{ background: {c['dash']}; color: {c['muted']}; }}
#shareButton {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {c['grad_start']}, stop:1 {c['grad_end']});
                color: {c['on_accent']}; border: none; border-radius: 14px;
                padding: 13px 34px; font-size: 15px; font-weight: 600; }}
#shareButton:hover {{ background: {c['accent_hover']}; }}
#shareButton:disabled {{ background: {c['dash']}; color: {c['muted']}; }}
#thumb {{ background: {c['soft']}; border: 1px solid {c['line']}; border-radius: 12px; }}
#thumb[selected="true"] {{ border: 2px solid {c['accent']}; }}
#thumbNumber {{ background: rgba(16,16,24,190); color: white; border-radius: 6px;
                font-size: 11px; font-weight: 600; }}
#remove_button {{ background: {c['card']}; color: {c['ink']}; border: none; border-radius: 11px; font-size: 11px; }}
#addTile {{ background: transparent; border: 2px dashed {c['dash']}; border-radius: 12px;
            color: {c['muted']}; font-size: 26px; }}
QPlainTextEdit {{ background: {c['soft']}; border: 1px solid {c['line']}; border-radius: 14px;
                  padding: 10px; font-size: 14px; selection-background-color: {c['accent_soft']};
                  selection-color: {c['ink']}; }}
QPlainTextEdit:focus {{ border-color: {c['dash']}; }}
#phone {{ background: {c['card']}; border: 1px solid {c['line']}; border-radius: 24px; }}
#stepCircle {{ border: 2px solid {c['dash']}; border-radius: 11px; color: {c['muted']}; font-size: 11px; }}
#stepCircle[state="now"] {{ border-color: {c['accent']}; color: {c['accent']}; }}
#stepCircle[state="done"] {{ border-color: {c['ok_soft']}; background: {c['ok_soft']}; color: #101018; }}
#stepText {{ color: {c['muted']}; }}
#stepText[state="now"] {{ color: {c['ink']}; font-weight: 600; }}
#stepLine {{ background: {c['line']}; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QListWidget {{ background: {c['card']}; border: 1px solid {c['dash']}; border-radius: 12px; padding: 4px;
               outline: none; }}
QListWidget::item {{ border-radius: 10px; padding: 8px; margin: 2px; }}
QListWidget::item:hover {{ background: {c['accent_soft']}; }}
QListWidget::item:selected {{ background: {c['accent_soft']}; color: {c['ink']}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {c['dash']}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {c['muted']}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {c['dash']}; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QLineEdit {{ background: {c['soft']}; border: 1px solid {c['line']}; border-radius: 10px; padding: 7px; }}
QLineEdit:focus {{ border-color: {c['dash']}; }}
QMenu {{ background: {c['card']}; border: 1px solid {c['line']}; border-radius: 10px; padding: 6px; }}
QMenu::item {{ padding: 7px 18px; border-radius: 8px; }}
QMenu::item:selected {{ background: {c['accent_soft']}; color: {c['ink']}; }}
QPushButton {{ border-radius: 10px; }}
QToolTip {{ background: {c['ink']}; color: {c['bg']}; border: none; padding: 4px 8px; }}
"""


def apply_theme(app: QApplication, mode: str = "light") -> str:
    scheme = {"light": "Light", "dark": "Dark"}.get(mode, "Unknown")
    try:
        app.styleHints().setColorScheme(getattr(Qt.ColorScheme, scheme))
    except AttributeError:
        pass
    resolved = resolve_mode(mode)
    COLORS.clear()
    COLORS.update(PALETTES[resolved])
    _state["mode"] = resolved
    app.setStyle("Fusion")
    pal = QPalette()
    for role, key in (
        (QPalette.Window, "bg"),
        (QPalette.Base, "soft"),
        (QPalette.AlternateBase, "card"),
        (QPalette.Button, "card"),
        (QPalette.WindowText, "ink"),
        (QPalette.Text, "ink"),
        (QPalette.ButtonText, "ink"),
        (QPalette.PlaceholderText, "muted"),
        (QPalette.Highlight, "accent"),
        (QPalette.HighlightedText, "on_accent"),
        (QPalette.Light, "card"),
        (QPalette.Midlight, "soft"),
        (QPalette.Mid, "line"),
        (QPalette.Dark, "dash"),
        (QPalette.Shadow, "muted"),
        (QPalette.Link, "accent"),
        (QPalette.ToolTipBase, "ink"),
        (QPalette.ToolTipText, "bg"),
        (QPalette.BrightText, "card"),
    ):
        pal.setColor(role, QColor(COLORS[key]))
    for role in (QPalette.Text, QPalette.ButtonText, QPalette.WindowText):
        pal.setColor(QPalette.Disabled, role, QColor(COLORS["muted"]))
    app.setPalette(pal)
    app.setStyleSheet(stylesheet(COLORS))
    theme_notifier().changed.emit(resolved)
    return resolved
