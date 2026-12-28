"""Marka ve Paylaşım hazırla pencereleri."""
import threading

import pytest
from PIL import Image, ImageDraw
from PySide6.QtWidgets import QFileDialog, QLabel

from instapaylas.addons.ai.cutout import AiCancelled, AiError
from instapaylas.addons.brand import brand_dialog as bmod
from instapaylas.addons.brand import dialog as mod
from instapaylas.addons.brand.backdrop import Backdrop, Backdrops
from instapaylas.addons.brand.brand_dialog import BrandDialog
from instapaylas.addons.brand.dialog import PostDialog
from instapaylas.addons.brand.kit import Brand, BrandStore
from instapaylas.addons.brand.message import Lines
from instapaylas.addons.studio.store import StudioStore

BRAND = Brand("Seçkin Butik", "#43132f", "#fff7f4", "#e2472f", "zarif", "Sipariş için DM")


class Cut:
    def __init__(self, ready=True):
        self.is_ready, self.error, self.masks, self.go = ready, None, 0, threading.Event()
        self.box = (250, 300, 650, 900)
        self.go.set()

    def ready(self):
        return self.is_ready

    def mask(self, img):
        self.masks += 1
        self.go.wait(5)
        if self.error:
            raise self.error
        mask = Image.new("L", img.size, 0)
        k = img.width / 900
        ImageDraw.Draw(mask).rectangle([v * k for v in self.box], fill=255)
        return mask

    def download(self, progress, cancelled):
        progress(1, 2)
        while not self.go.wait(0.01):
            if cancelled():
                raise AiCancelled("iptal")
        self.is_ready = True


class Accounts:
    def list(self):
        return ["google"]


class Paints(Backdrops):
    def __init__(self):
        super().__init__(Accounts())
        self.calls, self.error, self.go = [], None, threading.Event()
        self.go.set()

    def make(self, topic, brand, firm):
        self.calls.append((topic.key, brand.name, firm))
        self.go.wait(5)
        if self.error:
            raise self.error
        self.root.mkdir(parents=True, exist_ok=True)
        path = self.root / f"{len(self.calls)}.jpg"
        Image.new("RGB", (108, 192), "#00ff00").save(path)
        return Backdrop(path, 0.05, True)


@pytest.fixture
def cut():
    c = Cut()
    yield c
    c.go.set()


@pytest.fixture
def paints():
    p = Paints()
    yield p
    p.go.set()


@pytest.fixture
def photo(tmp_path):
    path = tmp_path / "f.jpg"
    Image.new("RGB", (900, 1200), "red").save(path)
    return path


@pytest.fixture
def open_dialog(qtbot, cut, paints):
    def make(photo=None):
        d = PostDialog(BRAND, StudioStore(), cut, paints, photo, 0)
        d.got_used, d.got_failed, d.got_released = [], [], []
        d.used.connect(d.got_used.append)
        d.failed.connect(d.got_failed.append)
        d.released.connect(lambda: d.got_released.append(1))
        qtbot.addWidget(d)
        d.open()
        settle(qtbot, d)
        return d
    return make


def settle(qtbot, d):
    qtbot.waitUntil(lambda: not d.jobs and not d.timer.isActive(), timeout=8000)


def shown(d):
    return " ".join(w.text() for w in d.findChildren(QLabel) if w.isVisibleTo(d))


# --- yazma ve çizim ---
def test_typing_redraws_four(qtbot, open_dialog):
    d = open_dialog()
    before = [t.image.copy() for t in d.tiles]
    d.message_edit.setText("Kışlıklarda %50 indirim")
    settle(qtbot, d)
    assert len(d.tiles) == 4 and all(a != t.image for a, t in zip(before, d.tiles))
    assert not d.feed_pane.image.isNull() and not d.story_pane.image.isNull()
    assert d.feed_pane.image.width() / d.feed_pane.image.height() == pytest.approx(0.8, abs=.01)


def test_late_drawing_is_ignored(qtbot, open_dialog, monkeypatch):
    d = open_dialog()
    go, seen, real = threading.Event(), [], mod.draw

    def slow(key, brand, post, kind):
        seen.append(post.lines.big)
        if post.lines.big == "ESKİ":
            go.wait(5)
        return real(key, brand, post, kind)
    monkeypatch.setattr(mod, "draw", slow)
    before = d.feed_pane.image.copy()
    d.message_edit.setText("ESKİ")
    qtbot.waitUntil(lambda: "ESKİ" in seen, timeout=3000)
    d.message_edit.setText("YENİ")
    d.timer.stop()
    d.redraw()
    go.set()
    qtbot.waitUntil(lambda: "YENİ" in seen, timeout=3000)
    assert d.feed_pane.image == before  # eskisi hiç gösterilmedi
    settle(qtbot, d)
    assert d.feed_pane.image != before


def test_use_saves_what_is_written(qtbot, open_dialog, monkeypatch):
    d, used, real = open_dialog(), [], mod.draw
    monkeypatch.setattr(mod, "draw", lambda k, b, p, kind: used.append((p.lines, kind)) or real(k, b, p, kind))
    d.message_edit.setText("Son mesaj")
    d.use_button.click()  # çizim beklenmeden
    qtbot.waitUntil(lambda: bool(d.got_used), timeout=5000)
    assert (Lines("", "Son mesaj", ""), "feed") in used
    path = d.got_used[0]
    store = StudioStore()
    assert store.list() == [path] and Image.open(path).size == (1080, 1350)
    source, recipe = store.info(path)
    assert source.is_file() and source.parent.name == "brand_posts" and recipe.feed.ratio == "4:5"
    assert d.closed


def test_double_click_saves_once(qtbot, open_dialog):
    d = open_dialog()
    d.message_edit.setText("Yeni")
    d.use_button.click()
    d.use_button.click()
    qtbot.waitUntil(lambda: bool(d.got_released), timeout=5000)
    assert len(d.got_used) == 1 and len(StudioStore().list()) == 1


def test_message_fills_lines_and_hand_edit_stays(qtbot, open_dialog):
    d = open_dialog()
    d.message_edit.setText("Kışlıklarda %30 indirim")
    assert [e.text() for e in d.line_edits] == ["Kışlıklarda", "%30", "indirim"]
    d.line_edits[2].setText("fırsatı")
    d.price_edit.setText("749 ₺")
    d.note_edit.setText("31 Ocak'a kadar")
    assert d.post().lines == Lines("Kışlıklarda", "%30", "fırsatı")
    assert (d.post().price, d.post().note) == ("749 ₺", "31 Ocak'a kadar")


def test_topic_sample_only_when_empty(qtbot, open_dialog):
    d = open_dialog()
    assert d.message_edit.text() == "Kışlıklarda %30 indirim"  # açılıştaki örnek
    d.topic_buttons["ozel_gun"].click()
    assert d.message_edit.text() == "Mutlu yıllar" and d.post().topic == "ozel_gun"
    d.topic_buttons["yeni_urun"].click()
    assert d.post().lines == Lines("Mağazamızda", "Yeni geldi", "")
    d.message_edit.setText("Benim yazım")
    d.topic_buttons["duyuru"].click()
    assert d.message_edit.text() == "Benim yazım"


def test_empty_text_cannot_be_used(qtbot, open_dialog):
    d = open_dialog()
    d.message_edit.setText("")
    settle(qtbot, d)
    assert not d.use_button.isEnabled() and "Mesajını yaz" in shown(d)


def test_unfittable_disables_use_and_says_shorten(qtbot, open_dialog):
    d = open_dialog()
    d.message_edit.setText("a" * 90)
    settle(qtbot, d)
    assert not d.use_button.isEnabled() and not d.story_button.isEnabled()
    assert "Mesajı kısalt" in shown(d)
    d.message_edit.setText("Kısa")
    settle(qtbot, d)
    assert d.use_button.isEnabled() and "kısalt" not in shown(d)


def test_choosing_design_logo_place_and_colors(qtbot, open_dialog):
    d = open_dialog()
    first = d.feed_pane.image.copy()
    d.tiles[2].clicked.emit()
    settle(qtbot, d)
    assert d.layout_key() == d.tiles[2].key and d.feed_pane.image != first
    d.logo_combo.setCurrentIndex(d.logo_combo.findData("alt_orta"))
    d.colors_button.click()
    assert (d.post().logo_place, d.post().swap) == ("alt_orta", 1)
    d.colors_button.click()
    d.colors_button.click()
    assert d.post().swap == 0


def test_new_brand_redraws(qtbot, open_dialog):
    d = open_dialog()
    before = d.feed_pane.image.copy()
    d.set_brand(Brand("Mavi", "#0d2b45", "#f2f7fb", "#3b8ea5"))
    settle(qtbot, d)
    assert d.feed_pane.image != before


# --- ürün ---
def test_product_cut_when_model_ready(qtbot, open_dialog, cut, photo):
    d = open_dialog(photo)
    assert cut.masks == 1 and d.post().cut and d.post().product.mode == "RGBA"
    assert [t.key for t in d.tiles] == ["rakam", "vitrin", "dergi", "fiyat"]
    d.remove_button.click()
    settle(qtbot, d)
    assert d.post().product is None and d.tiles[0].key == "yazi"


def test_without_model_framed_photo_and_offer(qtbot, open_dialog, cut, photo, monkeypatch):
    cut.is_ready = False
    d = open_dialog(photo)
    assert not d.post().cut and d.post().product.size == (900, 1200) and cut.masks == 0
    assert d.cut_button.isVisibleTo(d)
    monkeypatch.setattr(mod, "ask_download", lambda parent: False)
    d.cut_button.click()
    assert not d.jobs and not cut.is_ready
    monkeypatch.setattr(mod, "ask_download", lambda parent: True)
    d.cut_button.click()
    settle(qtbot, d)
    assert d.post().cut and not d.cut_button.isVisibleTo(d)


def test_failed_cut_uses_framed_photo(qtbot, open_dialog, cut, photo):
    cut.error = AiError("Ürün fotoğraftan ayrılamadı.")
    d = open_dialog(photo)
    assert not d.post().cut and d.use_button.isEnabled()
    assert "çerçeve içinde" in shown(d)


def test_product_cut_off_by_the_photo_edge_is_framed(qtbot, open_dialog, cut, photo):
    cut.box = (250, 300, 650, 1200)
    d = open_dialog(photo)
    assert not d.post().cut and "çerçeve içinde" in shown(d)


def test_removed_while_cutting_stays_removed(qtbot, open_dialog, cut, photo):
    d = open_dialog()
    cut.go.clear()
    d.load_photo(photo, 0)
    qtbot.waitUntil(lambda: cut.masks == 1, timeout=3000)
    d.remove_button.click()
    cut.go.set()
    settle(qtbot, d)
    assert d.post().product is None


def test_second_photo_wins(qtbot, open_dialog, cut, photo, tmp_path):
    other = tmp_path / "g.jpg"
    Image.new("RGB", (900, 1200), "blue").save(other)
    d = open_dialog()
    cut.go.clear()
    d.load_photo(photo, 0)
    qtbot.waitUntil(lambda: cut.masks == 1, timeout=3000)
    d.load_photo(other, 0)
    cut.go.set()
    qtbot.waitUntil(lambda: cut.masks == 2, timeout=3000)
    settle(qtbot, d)
    w, h = d.post().product.size
    assert d.post().cut and d.post().product.getpixel((w // 2, h // 2))[2] > 200


def test_broken_photo_is_told(qtbot, open_dialog, tmp_path):
    bad = tmp_path / "x.jpg"
    bad.write_text("x", encoding="utf-8")
    d = open_dialog(bad)
    assert "açılamadı" in shown(d) and d.post().product is None and d.use_button.isEnabled()


def test_model_download_can_be_cancelled(qtbot, open_dialog, cut, photo, monkeypatch):
    cut.is_ready = False
    monkeypatch.setattr(mod, "ask_download", lambda parent: True)
    d = open_dialog(photo)
    cut.go.clear()
    d.cut_button.click()
    d.reject()
    qtbot.waitUntil(lambda: bool(d.got_released), timeout=3000)
    assert not cut.is_ready and d.got_failed == []


# --- arka plan ---
def test_backdrop_one_click_one_request(qtbot, open_dialog, paints):
    d = open_dialog()
    paints.go.clear()
    d.paint_button.click()
    d.paint_button.click()
    assert d.paying and not d.paint_button.isEnabled()
    paints.go.set()
    settle(qtbot, d)
    assert paints.calls == [("indirim", "Seçkin Butik", "google")] and not d.paying
    assert d.post().backdrop.size == (1080, 1920)


def test_backdrop_reused_for_all_designs(qtbot, open_dialog, paints):
    d = open_dialog()
    d.paint_button.click()
    settle(qtbot, d)
    d.message_edit.setText("Başka yazı")
    d.tiles[1].clicked.emit()
    settle(qtbot, d)
    assert len(paints.calls) == 1 and d.post().backdrop is not None
    d.backdrop_combo.setCurrentIndex(0)
    assert d.post().backdrop is None
    assert open_dialog().backdrop_combo.count() == 2  # sonraki açılışta da listede


def test_close_while_paying_keeps_result(qtbot, open_dialog, paints):
    d = open_dialog()
    paints.go.clear()
    d.paint_button.click()
    d.reject()
    assert d.paying and not d.got_released
    paints.go.set()
    qtbot.waitUntil(lambda: bool(d.got_released), timeout=3000)
    assert len(paints.list()) == 1 and not d.paying


@pytest.mark.parametrize("closed", [False, True])
def test_unsure_error_shown(qtbot, open_dialog, paints, closed):
    d = open_dialog()
    paints.error = AiError("Bağlantı koptu. Ücret yazılmış olabilir.", unsure=True)
    paints.go.clear()
    d.paint_button.click()
    if closed:
        d.reject()
    paints.go.set()
    settle(qtbot, d)
    assert len(paints.calls) == 1
    assert "Ücret yazılmış olabilir" in (d.got_failed[0] if closed else shown(d))


def test_deleted_backdrop_file_is_told(qtbot, open_dialog, paints):
    d = open_dialog()
    d.paint_button.click()
    settle(qtbot, d)
    d.backdrop_combo.setCurrentIndex(0)
    paints.list()[0].unlink()
    d.backdrop_combo.setCurrentIndex(1)
    assert d.post().backdrop is None and "açılamadı" in shown(d)


# --- kayıt ---
def test_story_saved_to_chosen_file(qtbot, open_dialog, tmp_path, monkeypatch):
    d = open_dialog()
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(tmp_path / "hikaye"), ""))
    d.story_button.click()
    settle(qtbot, d)
    assert Image.open(tmp_path / "hikaye.jpg").size == (1080, 1920)
    assert "hikaye.jpg" in shown(d) and not d.closed
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: ("", ""))
    d.story_button.click()
    assert not d.jobs


def test_disk_errors_are_told(qtbot, open_dialog, tmp_path, monkeypatch):
    d = open_dialog()

    def full(*_):
        raise OSError("dolu")
    monkeypatch.setattr(mod, "save_jpeg", full)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(tmp_path / "h.jpg"), ""))
    for button in (d.story_button, d.use_button):
        d.show_note("")
        button.click()
        settle(qtbot, d)
        assert "kaydedilemedi" in shown(d) and not d.closed and d.use_button.isEnabled()
    assert StudioStore().list() == [] and d.got_used == []


def test_brand_button(qtbot, open_dialog):
    d = open_dialog()
    with qtbot.waitSignal(d.brand_requested):
        d.brand_button.click()


# --- marka penceresi ---
@pytest.fixture
def logo_file(tmp_path):
    img = Image.new("RGB", (400, 400), "white")
    ImageDraw.Draw(img).ellipse((60, 60, 340, 340), fill="#1133aa")
    img.save(tmp_path / "logo.png")
    return tmp_path / "logo.png"


@pytest.fixture
def brand_dialog(qtbot):
    def make():
        d = BrandDialog(BrandStore(), "a", "Seçkin Butik")
        d.got = []
        d.saved.connect(d.got.append)
        qtbot.addWidget(d)
        d.open()
        return d
    return make


def test_brand_dialog_suggests_colors_and_saves(qtbot, brand_dialog, logo_file):
    d = brand_dialog()
    assert d.name_edit.text() == "Seçkin Butik" and not d.clear_check.isVisibleTo(d)
    d.load_logo(logo_file)
    assert d.clear_check.isVisibleTo(d) and d.clear_check.isChecked()
    dark = d.colors["dark"]
    assert int(dark[5:], 16) > int(dark[1:3], 16)  # logonun mavisi
    d.font_buttons["modern"].click()
    d.line_edit.setText("Sipariş için DM")
    d.save_button.click()
    b = BrandStore().get("a")
    assert d.got == [b] and (b.font, b.line, b.dark) == ("modern", "Sipariş için DM", dark)
    assert Image.open(b.logo).getpixel((1, 1))[3] == 0


def test_manual_colors_survive_logo_change(qtbot, brand_dialog, logo_file, monkeypatch):
    d = brand_dialog()
    monkeypatch.setattr(bmod, "pick_color", lambda color, title, parent: "#123456")
    d.color_buttons["accent"].click()
    d.load_logo(logo_file)
    assert d.colors["accent"] == "#123456"
    d.suggest_button.click()
    assert d.colors["accent"] != "#123456"


def test_keep_logo_ground(qtbot, brand_dialog, logo_file):
    d = brand_dialog()
    d.load_logo(logo_file)
    d.clear_check.click()
    d.save_button.click()
    assert Image.open(BrandStore().get("a").logo).getpixel((1, 1))[3] == 255


def test_brand_cancel_changes_nothing(qtbot, brand_dialog, logo_file):
    BrandStore().save("a", BRAND)
    d = brand_dialog()
    assert d.name_edit.text() == BRAND.name and d.colors["dark"] == BRAND.dark
    d.load_logo(logo_file)
    d.reject()
    assert BrandStore().get("a") == BRAND and d.got == []


def test_existing_logo_stays_until_removed(qtbot, brand_dialog):
    BrandStore().save("a", BRAND, logo=Image.new("RGBA", (50, 50), "red"))
    d = brand_dialog()
    d.save_button.click()
    assert BrandStore().get("a").logo is not None
    d = brand_dialog()
    d.remove_button.click()
    d.save_button.click()
    assert BrandStore().get("a").logo is None


def test_bad_logo_and_disk_error_are_told(qtbot, brand_dialog, tmp_path, monkeypatch):
    bad = tmp_path / "x.png"
    bad.write_text("x", encoding="utf-8")
    d = brand_dialog()
    d.load_logo(bad)
    assert "açılamadı" in shown(d)

    def full(*a, **k):
        raise OSError("dolu")
    monkeypatch.setattr(d.store, "save", full)
    d.save_button.click()
    assert "kaydedilemedi" in shown(d) and not d.got


def test_name_is_needed_without_logo(qtbot, brand_dialog, logo_file):
    d = brand_dialog()
    d.name_edit.setText("  ")
    d.save_button.click()
    assert "Mağaza adını yaz" in shown(d) and not d.got
    d.load_logo(logo_file)
    d.save_button.click()
    assert len(d.got) == 1


def test_free_drawing_is_not_paying(qtbot, open_dialog, paints, monkeypatch):
    monkeypatch.setattr(paints.accounts, "list", lambda: ["cloudflare"])
    d = open_dialog()
    paints.go.clear()
    d.paint_button.click()
    assert d.painting and not d.paying and not d.paint_button.isEnabled()


def test_emoji_only_cannot_be_used_and_dropping_is_told(qtbot, open_dialog):
    d = open_dialog()
    d.message_edit.setText("🎉🎉")
    settle(qtbot, d)
    assert not d.use_button.isEnabled() and "Mesajını yaz" in shown(d)
    d.message_edit.setText("Yeni geldi 🎉")
    settle(qtbot, d)
    assert d.use_button.isEnabled() and "Emoji" in shown(d)
    d.message_edit.setText("Yeni geldi")
    settle(qtbot, d)
    assert "Emoji" not in shown(d)


def test_emoji_only_name_is_not_a_name(qtbot, brand_dialog):
    d = brand_dialog()
    d.name_edit.setText("🎉")
    d.save_button.click()
    assert "Mağaza adını yaz" in shown(d) and not d.got
