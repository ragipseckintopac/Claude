"""Uygulamanın açık, butik teması (Windows koyu modunda da açık kalır)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

COLORS = {
    "bg": "#F7F3EE",
    "card": "#FFFFFF",
    "soft": "#FBF9F6",
    "ink": "#1C1917",
    "muted": "#8A8178",
    "line": "#E9E2D9",
    "dash": "#D6CBBE",
    "accent": "#8C2F39",
    "accent_hover": "#A23A45",
    "accent_soft": "#F3E7E8",
    "ok": "#2F7D5B",
}

C = COLORS
STYLESHEET = f"""
QWidget {{ color: {C['ink']}; font-size: 13px; }}
QMainWindow, QDialog, #root {{ background: {C['bg']}; }}
#card {{ background: {C['card']}; border: 1px solid {C['line']}; border-radius: 16px; }}
#sectionLabel {{ color: {C['muted']}; font-size: 11px; font-weight: 600; letter-spacing: 1px; }}
#muted {{ color: {C['muted']}; font-size: 12px; }}
#brandTitle {{ font-family: Georgia, 'Times New Roman', serif; font-size: 22px; font-weight: 600; }}
#logo {{ background: {C['accent']}; color: white; border-radius: 12px;
         font-family: Georgia, serif; font-size: 22px; font-weight: 600; }}
#chip {{ background: {C['card']}; border: 1px solid {C['line']}; border-radius: 17px; padding: 6px 14px; }}
#iconButton {{ background: {C['card']}; border: 1px solid {C['line']}; border-radius: 10px;
               min-width: 36px; min-height: 36px; font-size: 16px; }}
#iconButton:hover {{ border-color: {C['dash']}; }}
#dropZone {{ background: {C['soft']}; border: 2px dashed {C['dash']}; border-radius: 12px; }}
#dropZone[dragActive="true"] {{ border-color: {C['accent']}; background: {C['accent_soft']}; }}
#dropIcon {{ background: {C['accent_soft']}; color: {C['accent']}; border-radius: 12px; font-size: 20px; }}
#darkButton {{ background: {C['ink']}; color: white; border: none; border-radius: 10px;
               padding: 10px 18px; font-weight: 600; }}
#darkButton:disabled {{ background: {C['dash']}; }}
#shareButton {{ background: {C['accent']}; color: white; border: none; border-radius: 12px;
                padding: 13px 34px; font-size: 15px; font-weight: 600; }}
#shareButton:hover {{ background: {C['accent_hover']}; }}
#shareButton:disabled {{ background: {C['dash']}; color: {C['card']}; }}
#thumb {{ background: {C['soft']}; border: 1px solid {C['line']}; border-radius: 10px; }}
#thumb[selected="true"] {{ border: 2px solid {C['accent']}; }}
#thumbNumber {{ background: rgba(28,25,23,190); color: white; border-radius: 6px;
                font-size: 11px; font-weight: 600; }}
#remove_button {{ background: white; border: none; border-radius: 11px; font-size: 11px; }}
#addTile {{ background: transparent; border: 2px dashed {C['dash']}; border-radius: 10px;
            color: {C['muted']}; font-size: 26px; }}
QPlainTextEdit {{ background: {C['soft']}; border: 1px solid {C['line']}; border-radius: 12px;
                  padding: 10px; font-size: 14px; selection-background-color: {C['accent_soft']};
                  selection-color: {C['ink']}; }}
QPlainTextEdit:focus {{ border-color: {C['dash']}; }}
#phone {{ background: white; border: 1px solid {C['line']}; border-radius: 22px; }}
#stepCircle {{ border: 2px solid {C['dash']}; border-radius: 11px; color: {C['muted']}; font-size: 11px; }}
#stepCircle[state="now"] {{ border-color: {C['accent']}; color: {C['accent']}; }}
#stepCircle[state="done"] {{ border-color: {C['ok']}; background: {C['ok']}; color: white; }}
#stepText {{ color: {C['muted']}; }}
#stepText[state="now"] {{ color: {C['ink']}; font-weight: 600; }}
#stepLine {{ background: {C['line']}; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QLineEdit {{ background: {C['soft']}; border: 1px solid {C['line']}; border-radius: 8px; padding: 7px; }}
QToolTip {{ background: {C['ink']}; color: white; border: none; padding: 4px 8px; }}
"""


def apply_theme(app: QApplication) -> None:
    try:  # Windows/Mac koyu modda olsa bile açık renk düzeni iste
        app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    except AttributeError:
        pass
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
        (QPalette.Light, "card"),
        (QPalette.Midlight, "soft"),
        (QPalette.Mid, "line"),
        (QPalette.Dark, "dash"),
        (QPalette.Shadow, "muted"),
        (QPalette.Link, "accent"),
        (QPalette.ToolTipBase, "ink"),
        (QPalette.BrightText, "card"),
    ):
        pal.setColor(role, QColor(COLORS[key]))
    pal.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
    pal.setColor(QPalette.ToolTipText, QColor("#FFFFFF"))
    for role in (QPalette.Text, QPalette.ButtonText, QPalette.WindowText):
        pal.setColor(QPalette.Disabled, role, QColor(COLORS["muted"]))
    app.setPalette(pal)
    app.setStyleSheet(STYLESHEET)
