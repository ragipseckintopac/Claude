from pathlib import Path

from PIL import Image
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication

from instapaylas.ui.imageutil import count_hashtags, load_pixmap
from instapaylas.ui.theme import COLORS, apply_theme


def test_apply_theme_forces_light_palette(qtbot):
    app = QApplication.instance()
    apply_theme(app)
    assert app.palette().color(QPalette.Window).name().upper() == COLORS["bg"].upper()
    assert COLORS["bg"].upper() == "#F7F3EE"


def test_load_pixmap_applies_exif(tmp_path, qtbot):
    exif = Image.Exif()
    exif[0x0112] = 6
    p = tmp_path / "r.jpg"
    Image.new("RGB", (400, 300), "red").save(p, exif=exif)
    pix = load_pixmap(p, 200)
    assert not pix.isNull()
    assert pix.height() > pix.width()
    assert max(pix.width(), pix.height()) <= 200


def test_load_pixmap_bad_file_is_null(tmp_path, qtbot):
    p = tmp_path / "x.jpg"
    p.write_bytes(b"x")
    assert load_pixmap(p, 100).isNull()


def test_count_hashtags():
    assert count_hashtags("#a #b c#d #a") == 3
    assert count_hashtags("# yalnız") == 0
    assert count_hashtags("#yenisezon #çok_güzel") == 2
