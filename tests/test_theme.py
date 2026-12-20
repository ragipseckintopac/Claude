import pytest
from PySide6.QtGui import QAction, QPalette
from PySide6.QtWidgets import QApplication

from instapaylas import prefs
from instapaylas.config import Config
from instapaylas.ui.main_window import MainWindow
from instapaylas.ui.theme import (
    COLORS,
    PALETTES,
    apply_theme,
    contrast,
    current_mode,
    theme_notifier,
)
from instapaylas.ui.widgets import svg_pixmap


@pytest.fixture(autouse=True)
def back_to_light(qtbot):
    yield
    apply_theme(QApplication.instance(), "light")


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_palette_text_contrast(mode):
    c = PALETTES[mode]
    for fg in ("ink", "muted", "ok", "danger"):
        for bg in ("bg", "card"):
            assert contrast(c[fg], c[bg]) >= 4.5, (fg, bg)
    for bg in ("accent", "accent_hover", "grad_start", "grad_end"):
        assert contrast(c["on_accent"], c[bg]) >= 4.5, bg


def test_user_palette_values():
    assert PALETTES["light"]["bg"] == "#FBF4EC" and PALETTES["light"]["accent"] == "#4F6BA6"
    assert PALETTES["light"]["ok_soft"] == "#86C5AE"
    assert PALETTES["dark"]["bg"] == "#101018" and PALETTES["dark"]["accent"] == "#8689B8"


def test_apply_dark_updates_colors_in_place_and_signals(qtbot):
    app = QApplication.instance()
    same = COLORS
    with qtbot.waitSignal(theme_notifier().changed) as sig:
        assert apply_theme(app, "dark") == "dark"
    assert sig.args == ["dark"] and same is COLORS and COLORS["bg"] == "#101018"
    assert app.palette().color(QPalette.Window).name().upper() == "#101018"
    assert current_mode() == "dark"


def test_icons_follow_theme(qtbot):
    apply_theme(QApplication.instance(), "dark")
    img = svg_pixmap("gear", 18).toImage()
    lit = [img.pixelColor(x, y) for x in range(img.width()) for y in range(img.height())
           if img.pixelColor(x, y).alpha() > 200]
    assert lit and min(c.lightness() for c in lit) > 150


def test_theme_menu_saves_and_applies(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("INSTAPAYLAS_CONFIG", str(tmp_path / "c.json"))
    w = MainWindow(Config(api_key="K"))
    qtbot.addWidget(w)
    w.findChild(QAction, "theme_dark").trigger()
    assert prefs.load_theme() == "dark" and current_mode() == "dark"
    w.findChild(QAction, "theme_light").trigger()
    assert prefs.load_theme() == "light" and current_mode() == "light"


def test_preview_and_chip_recolor_on_theme_change(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("INSTAPAYLAS_CONFIG", str(tmp_path / "c.json"))
    w = MainWindow(Config(api_key="K"))
    qtbot.addWidget(w)
    apply_theme(QApplication.instance(), "dark")
    assert PALETTES["dark"]["ok"].lower() in w.connection_chip.text().lower()
    assert PALETTES["dark"]["muted"].lower() in w.preview.caption_label.text().lower()
