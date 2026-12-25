import pytest
from PIL import Image
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QLabel

from instapaylas.addons import profile_bar
from instapaylas.addons.studio import avatar as av
from instapaylas.addons.studio.edit import EditError
from instapaylas.addons.studio.preview import FeedPreview, PostStrip, StoryPreview


def image(w, h, color=Qt.red):
    img = QImage(w, h, QImage.Format_RGB888)
    img.fill(color)
    return img


@pytest.fixture
def red(tmp_path):
    p = tmp_path / "profil.jpg"
    Image.new("RGB", (900, 500), (220, 20, 20)).save(p)
    return p


def test_feed_height_follows_image(qtbot):
    f = FeedPreview()
    qtbot.addWidget(f)
    f.set_image(image(100, 100))
    square = f.picture.height()
    f.set_image(image(80, 100))
    assert square == f.picture.width() and f.picture.height() == round(f.picture.width() / .8)
    f.set_image(None)
    f.grab()


def test_story_ratio_and_clicks(qtbot):
    s, f = StoryPreview(), FeedPreview()
    for w in (s, f):
        qtbot.addWidget(w)
        w.set_image(image(90, 160))
        w.set_account("seckinbutika", None)
        w.show()
        with qtbot.waitSignal(w.clicked):
            qtbot.mouseClick(w, Qt.LeftButton, pos=QPoint(20, 60))
        w.set_active(True)
        w.grab()
    assert abs(s.width() / s.height() - 9 / 16) < .01


def test_caption_html_is_escaped(qtbot):
    f = FeedPreview()
    qtbot.addWidget(f)
    f.set_account("a<b>", None)
    f.set_caption("<img src=x> & yeni")
    assert "<img" not in f.caption.text() and "&lt;img" in f.caption.text()
    assert "a&lt;b&gt;" in f.caption.text()
    f.set_caption("çok uzun " * 60)
    assert "…" in f.caption.text()


def test_strip_signals(qtbot, images):
    s = PostStrip()
    qtbot.addWidget(s)
    paths = images(3)
    s.set_items(paths)
    s.show()
    got = []
    s.selected.connect(lambda i: got.append(("sec", i)))
    s.removed.connect(lambda i: got.append(("sil", i)))
    s.make_cover.connect(lambda i: got.append(("kapak", i)))
    tile = s.tiles[1]
    qtbot.mouseClick(tile, Qt.LeftButton, pos=QPoint(10, 40))
    qtbot.mouseClick(tile, Qt.LeftButton, pos=QPoint(tile.width() - 7, 7))
    menu = tile.build_menu()
    assert [a.text() for a in menu.actions()] == ["Kapak yap", "Gönderiden çıkar"]
    menu.actions()[0].trigger()
    assert got == [("sec", 1), ("sil", 1), ("kapak", 1)]
    s.set_locked(True)
    qtbot.mouseClick(tile, Qt.LeftButton, pos=QPoint(tile.width() - 7, 7))
    assert len(got) == 3
    s.set_items([])
    assert not s.tiles


def test_avatar_square_and_per_profile(red):
    s = av.AvatarStore()
    assert s.get("a") is None
    s.set("a", red)
    with Image.open(s.get("a")) as im:
        assert im.size == (512, 512)
    assert s.get("b") is None
    s.remove("a")
    assert s.get("a") is None and red.exists()


def test_avatar_broken_file_keeps_old(red, tmp_path):
    s = av.AvatarStore()
    s.set("a", red)
    bad = tmp_path / "b.jpg"
    bad.write_bytes(b"x")
    with pytest.raises(EditError):
        s.set("a", bad)
    assert s.get("a") is not None


def test_avatar_missing_uses_letter(qtbot, red):
    letter = av.round_avatar(None, "Ş", 48).toImage()
    s = av.AvatarStore()
    s.set("a", red)
    photo = av.round_avatar(s.get("a"), "Ş", 48).toImage()
    assert letter != photo
    middle = photo.pixelColor(photo.width() // 2, photo.height() // 2)
    assert middle.red() > 200 and middle.green() < 40
    broken = av.round_avatar(red.with_name("yok.png"), "Ş", 48).toImage()
    assert broken == letter


def test_classic_shows_avatar_after_account_change(win, red):
    manager = profile_bar.install(win)
    a = manager.store.add("Alfa", "alfa", "111")
    b = manager.store.add("Beta", "beta", "222")
    manager.apply()
    s = av.AvatarStore()
    s.set(b.id, red)
    logo = win.findChild(QLabel, "logo")
    av.apply_to_classic(win, s)
    assert not logo.pixmap().isNull() and not win.preview._avatar.pixmap().isNull()
    manager.activate(a.id)
    av.apply_to_classic(win, s)
    assert logo.pixmap().isNull() and logo.text() and win.preview._avatar.pixmap().isNull()


def test_active_account_without_manager(win):
    assert av.active_account(win) == ("varsayilan", "seckinbutika", "seckinbutika")
