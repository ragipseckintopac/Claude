import threading

import pytest
from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QToolButton

from instapaylas.config import Config
from instapaylas.ui import main_window as mw
from instapaylas.ui.main_window import MainWindow
from instapaylas.windsor import WindsorError


@pytest.fixture(autouse=True)
def isolated_config(tmp_path, monkeypatch):
    monkeypatch.setenv("INSTAPAYLAS_CONFIG", str(tmp_path / "c.json"))


@pytest.fixture
def images(tmp_path):
    def make(n):
        paths = []
        for i in range(n):
            p = tmp_path / f"g{i}.jpg"
            Image.new("RGB", (50, 50), "red").save(p)
            paths.append(p)
        return paths
    return make


class FakeClient:
    def __init__(self, error=None, gate=None):
        self.error = error
        self.gate = gate
        self.posted = None
        self.uploaded = None

    def upload_images(self, paths):
        self.uploaded = [p.name for p in paths]
        if self.gate:
            self.gate.wait(5)
        return [f"https://w/{i}.jpg" for i in range(len(paths))]

    def create_post(self, urls, caption):
        if self.error:
            raise self.error
        self.posted = (urls, caption)
        return {"id": "M1"}


def make_window(qtbot, client=None, api_key="KEY"):
    calls = []

    def factory(cfg):
        calls.append(cfg)
        return client or FakeClient()

    w = MainWindow(Config(api_key=api_key), client_factory=factory)
    qtbot.addWidget(w)
    return w, calls


def test_window_title_and_buttons(qtbot):
    w, _ = make_window(qtbot)
    assert w.windowTitle() == "Instagram Paylaş — seckinbutika"
    assert w.share_button.text() == "Paylaş"
    assert w.upload_button.text() == "Görsel Yükle"


def test_share_disabled_without_images(qtbot):
    w, _ = make_window(qtbot)
    assert w.share_button.isEnabled() is False


def test_add_and_remove_thumbnail(qtbot, images):
    w, _ = make_window(qtbot)
    w.add_images(images(2))
    assert len(w.image_paths) == 2
    assert w.share_button.isEnabled()
    remove = w.findChildren(QToolButton, "remove_button")
    assert len(remove) == 2
    qtbot.mouseClick(remove[0], Qt.LeftButton)
    assert len(w.image_paths) == 1


def test_more_than_ten_disables_share(qtbot, images):
    w, _ = make_window(qtbot)
    w.add_images(images(11))
    assert w.share_button.isEnabled() is False
    assert "en fazla 10" in w.status_label.text()


def test_counter_updates(qtbot):
    w, _ = make_window(qtbot)
    w.caption_edit.setPlainText("abc")
    assert w.counter_label.text() == "3 / 2200"


def test_long_caption_disables_share(qtbot, images):
    w, _ = make_window(qtbot)
    w.add_images(images(1))
    w.caption_edit.setPlainText("a" * 2201)
    assert w.share_button.isEnabled() is False


def test_missing_api_key_opens_settings_not_publish(qtbot, images, monkeypatch):
    opened = []
    monkeypatch.setattr(mw.SettingsDialog, "exec", lambda self: opened.append(1) or 0)
    w, calls = make_window(qtbot, api_key="")
    w.add_images(images(1))
    qtbot.mouseClick(w.share_button, Qt.LeftButton)
    assert opened == [1]
    assert calls == []


def test_successful_share_clears_form(qtbot, images):
    gate = threading.Event()
    client = FakeClient(gate=gate)
    w, _ = make_window(qtbot, client=client)
    w.add_images(images(2))
    w.caption_edit.setPlainText("merhaba")
    qtbot.mouseClick(w.share_button, Qt.LeftButton)
    assert w.share_button.isEnabled() is False
    assert w.upload_button.isEnabled() is False
    gate.set()
    qtbot.waitUntil(lambda: "Paylaşıldı ✓" in w.status_label.text(), timeout=5000)
    assert client.posted == (["https://w/0.jpg", "https://w/1.jpg"], "merhaba")
    assert w.image_paths == []
    assert w.caption_edit.toPlainText() == ""


def test_failed_share_keeps_selection(qtbot, images):
    w, _ = make_window(qtbot, client=FakeClient(error=WindsorError("ağ koptu")))
    w.add_images(images(1))
    w.caption_edit.setPlainText("metin")
    qtbot.mouseClick(w.share_button, Qt.LeftButton)
    qtbot.waitUntil(lambda: "ağ koptu" in w.status_label.text(), timeout=5000)
    assert len(w.image_paths) == 1
    assert w.caption_edit.toPlainText() == "metin"
    assert w.share_button.isEnabled()


def test_settings_dialog_returns_entered_values(qtbot):
    from instapaylas.ui.settings_dialog import SettingsDialog
    d = SettingsDialog(Config(api_key="", account_id="1"))
    qtbot.addWidget(d)
    d.api_key_edit.setText("  YENI  ")
    d.account_edit.setText("999")
    assert d.result_config() == Config(api_key="YENI", account_id="999")


def test_success_shows_post_id(qtbot, images):
    w, _ = make_window(qtbot)
    w.add_images(images(1))
    qtbot.mouseClick(w.share_button, Qt.LeftButton)
    qtbot.waitUntil(lambda: "Paylaşıldı ✓" in w.status_label.text(), timeout=5000)
    assert "M1" in w.status_label.text()


# --- yeni arayüz ---
def test_reorder_changes_publish_order(qtbot, images):
    client = FakeClient()
    w, _ = make_window(qtbot, client=client)
    w.add_images(images(3))
    w.thumbs.move_item(0, 2)
    assert [p.name for p in w.image_paths] == ["g1.jpg", "g2.jpg", "g0.jpg"]
    qtbot.mouseClick(w.share_button, Qt.LeftButton)
    qtbot.waitUntil(lambda: "Paylaşıldı ✓" in w.status_label.text(), timeout=5000)
    assert client.uploaded == ["g1.jpg", "g2.jpg", "g0.jpg"]


def test_drop_respects_ten_limit(qtbot, images):
    w, _ = make_window(qtbot)
    w.drop_zone.files_dropped.emit(images(11))
    assert len(w.image_paths) == 11
    assert w.share_button.isEnabled() is False
    assert "en fazla 10" in w.status_label.text()


def test_too_many_hashtags_disables_share(qtbot, images):
    w, _ = make_window(qtbot)
    w.add_images(images(1))
    w.caption_edit.setPlainText(" ".join(f"#e{i}" for i in range(31)))
    assert w.share_button.isEnabled() is False
    assert "30" in w.status_label.text()
    assert w.hashtag_label.text() == "Etiketler: 31 / 30"


def test_preview_follows_selection_and_removal(qtbot, images):
    w, _ = make_window(qtbot)
    w.add_images(images(3))
    assert w.preview.page_badge.text() == "1/3"
    w.thumbs.selected.emit(2)
    assert w.preview.page_badge.text() == "3/3"
    for _ in range(3):
        w.thumbs.removed.emit(0)
    assert w.image_paths == []
    assert "Görsel seçilmedi" in w.preview.image_label.text()


def test_connection_chip_reflects_api_key(qtbot):
    w, _ = make_window(qtbot, api_key="K")
    assert "@seckinbutika" in w.connection_chip.text()
    w2, _ = make_window(qtbot, api_key="")
    assert "API anahtarı gerekli" in w2.connection_chip.text()


def test_close_while_busy_is_ignored(qtbot, images):
    gate = threading.Event()
    w, _ = make_window(qtbot, client=FakeClient(gate=gate))
    w.show()
    w.add_images(images(1))
    qtbot.mouseClick(w.share_button, Qt.LeftButton)
    w.close()
    assert w.isVisible()
    gate.set()
    qtbot.waitUntil(lambda: "Paylaşıldı ✓" in w.status_label.text(), timeout=5000)


def test_steps_advance_during_share(qtbot, images):
    gate = threading.Event()
    w, _ = make_window(qtbot, client=FakeClient(gate=gate))
    w.add_images(images(1))
    qtbot.mouseClick(w.share_button, Qt.LeftButton)
    qtbot.waitUntil(lambda: w.steps.stage == 2, timeout=5000)
    gate.set()
    qtbot.waitUntil(lambda: w.steps.stage == 4, timeout=5000)


def test_selecting_thumbnail_does_not_reload_all(qtbot, images, monkeypatch):
    from instapaylas.ui import widgets as W
    w, _ = make_window(qtbot)
    w.add_images(images(3))
    calls = []
    real = W.load_pixmap
    monkeypatch.setattr(W, "load_pixmap", lambda *a: calls.append(a) or real(*a))
    w.thumbs.selected.emit(1)
    assert len(calls) <= 1  # yalnızca önizleme görseli
    assert w.preview.page_badge.text() == "2/3"
