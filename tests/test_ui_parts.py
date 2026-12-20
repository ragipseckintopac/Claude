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


# --- Task 2: bileşenler ---
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl  # noqa: E402
from PySide6.QtGui import QDropEvent  # noqa: E402
from PySide6.QtWidgets import QLabel, QToolButton  # noqa: E402

from instapaylas.ui.widgets import DropZone, PostPreview, StepIndicator, ThumbnailStrip  # noqa: E402


def _imgs(tmp_path, n):
    out = []
    for i in range(n):
        p = tmp_path / f"i{i}.jpg"
        Image.new("RGB", (40, 50), "red").save(p)
        out.append(p)
    return out


def test_dropzone_filters_files(qtbot, tmp_path):
    z = DropZone()
    qtbot.addWidget(z)
    jpg = _imgs(tmp_path, 1)[0]
    pdf = tmp_path / "a.pdf"
    pdf.write_bytes(b"%PDF")
    got = []
    z.files_dropped.connect(got.append)
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(p)) for p in (jpg, pdf, tmp_path)])
    ev = QDropEvent(QPointF(5, 5), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier)
    z.dropEvent(ev)
    assert got == [[jpg]]
    assert z.button.text() == "Görsel Yükle"


def test_strip_numbers_and_remove(qtbot, tmp_path):
    s = ThumbnailStrip()
    qtbot.addWidget(s)
    s.set_images(_imgs(tmp_path, 3))
    numbers = [l.text() for l in s.findChildren(QLabel, "thumbNumber")]
    assert numbers == ["1", "2", "3"]
    got = []
    s.removed.connect(got.append)
    qtbot.mouseClick(s.findChildren(QToolButton, "remove_button")[1], Qt.LeftButton)
    assert got == [1]


def test_strip_move_emits_signal(qtbot, tmp_path):
    s = ThumbnailStrip()
    qtbot.addWidget(s)
    s.set_images(_imgs(tmp_path, 3))
    got = []
    s.moved.connect(lambda a, b: got.append((a, b)))
    s.move_item(0, 2)
    assert got == [(0, 2)]


def test_strip_locked_ignores_remove(qtbot, tmp_path):
    s = ThumbnailStrip()
    qtbot.addWidget(s)
    s.set_images(_imgs(tmp_path, 2))
    s.set_locked(True)
    got = []
    s.removed.connect(got.append)
    s.moved.connect(lambda a, b: got.append((a, b)))
    qtbot.mouseClick(s.findChildren(QToolButton, "remove_button")[0], Qt.LeftButton)
    s.move_item(0, 1)
    assert got == []


def test_preview_empty_and_badge(qtbot, tmp_path):
    p = PostPreview()
    qtbot.addWidget(p)
    p.show_post([], 0, "")
    assert "Görsel seçilmedi" in p.image_label.text()
    assert p.page_badge.isHidden()
    p.show_post(_imgs(tmp_path, 3), 1, "merhaba #a")
    assert p.page_badge.text() == "2/3"
    assert "merhaba" in p.caption_label.text()


def test_step_stage_for_message():
    assert StepIndicator.stage_for_message("Hazırlanıyor (1/3)…") == 1
    assert StepIndicator.stage_for_message("Yükleniyor…") == 2
    assert StepIndicator.stage_for_message("Paylaşılıyor…") == 3
    assert StepIndicator.stage_for_message("başka") == 0


# --- gözden geçirme düzeltmeleri ---
from PySide6.QtGui import QPixmap  # noqa: E402

from instapaylas.ui import widgets as W  # noqa: E402


def test_drop_target_adjusts_forward_moves():
    assert W.drop_target(0, 2, 4) == 1   # A, B|C arasına → [B,A,C,D]
    assert W.drop_target(3, 1, 4) == 1   # D, A|B arasına → [A,D,B,C]
    assert W.drop_target(0, 4, 4) == 3   # sona
    assert W.drop_target(1, 0, 4) == 0   # başa


def test_strip_drop_between_thumbs_moves_to_gap(qtbot, tmp_path):
    s = ThumbnailStrip()
    qtbot.addWidget(s)
    s.resize(800, 140)
    s.set_images(_imgs(tmp_path, 4))
    s.show()
    qtbot.waitExposed(s)
    t = s._thumbs
    x = (t[1].geometry().right() + t[2].geometry().left()) / 2
    got = []
    s.moved.connect(lambda a, b: got.append((a, b)))
    mime = QMimeData()
    mime.setData(W._DRAG_MIME, b"0")
    ev = QDropEvent(QPointF(x, 50), Qt.MoveAction, mime, Qt.LeftButton, Qt.NoModifier)
    s.dropEvent(ev)
    qtbot.waitUntil(lambda: got == [(0, 1)], timeout=2000)


def test_cover_is_hidpi_sharp():
    pix = QPixmap(400, 500)
    pix.fill(Qt.red)
    out = W._cover(pix, 100, 120, 2.0)
    assert out.width() == 200 and out.height() == 240
    assert out.devicePixelRatio() == 2.0


def test_preview_caption_change_does_not_reload_image(qtbot, tmp_path, monkeypatch):
    p = PostPreview()
    qtbot.addWidget(p)
    paths = _imgs(tmp_path, 2)
    p.show_post(paths, 0, "a")
    calls = []
    real = W.load_pixmap
    monkeypatch.setattr(W, "load_pixmap", lambda *a: calls.append(a) or real(*a))
    p.show_post(paths, 0, "ab")
    p.show_post(paths, 0, "abc")
    assert calls == []
    assert "abc" in p.caption_label.text()


def test_strip_set_selected_does_not_rebuild(qtbot, tmp_path):
    s = ThumbnailStrip()
    qtbot.addWidget(s)
    s.set_images(_imgs(tmp_path, 3))
    before = list(s._thumbs)
    s.set_selected(2)
    assert s._thumbs == before
    assert before[2].property("selected") == "true"
    assert before[0].property("selected") == "false"


def test_strip_locked_disables_remove_buttons(qtbot, tmp_path):
    s = ThumbnailStrip()
    qtbot.addWidget(s)
    s.set_images(_imgs(tmp_path, 2))
    s.set_locked(True)
    assert not any(b.isEnabled() for b in s.findChildren(QToolButton, "remove_button"))


def test_section_label_turkish_uppercase():
    assert W.section_label("Önizleme").text() == "ÖNİZLEME"
    assert W.section_label("Kaydırmalı gönderi").text() == "KAYDIRMALI GÖNDERİ"


def test_theme_sets_disabled_and_shading_roles(qtbot):
    app = QApplication.instance()
    apply_theme(app)
    pal = app.palette()
    assert pal.color(QPalette.Disabled, QPalette.Text).name().upper() == COLORS["muted"].upper()
    assert pal.color(QPalette.Mid).name().upper() == COLORS["line"].upper()
