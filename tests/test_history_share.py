import threading

from instapaylas.config import Config
from instapaylas.ui.main_window import MainWindow
from instapaylas.windsor import WindsorError

from conftest import FakeClient


def make(qtbot, client):
    w = MainWindow(Config(api_key="K", account_id="ACC"), client_factory=lambda c: client)
    qtbot.addWidget(w)
    return w


def test_success_records_history(win, qtbot, images):
    win.add_images(images(2))
    win.caption_edit.setPlainText("kayıt")
    with qtbot.waitSignal(win.history_saved, timeout=5000):
        win._share()
    e = win.history.list()[0]
    assert e.caption == "kayıt" and e.post_id == "M1" and len(e.images) == 2


def test_history_keeps_share_order(win, qtbot, images):
    src = images(3)
    win.add_images(src)
    win._move_image(2, 0)
    with qtbot.waitSignal(win.history_saved, timeout=5000):
        win._share()
    copies = win.history.image_paths(win.history.list()[0])
    assert [c.read_bytes() for c in copies] == [src[2].read_bytes(), src[0].read_bytes(), src[1].read_bytes()]


def test_records_account_id(qtbot, images):
    w = make(qtbot, FakeClient())
    w.add_images(images(1))
    with qtbot.waitSignal(w.history_saved, timeout=5000):
        w._share()
    assert w.history.list()[0].account_id == "ACC"


def test_failure_records_nothing(qtbot, images):
    w = make(qtbot, FakeClient(error=WindsorError("x")))
    w.add_images(images(1))
    w._share()
    qtbot.waitUntil(lambda: not w._busy, timeout=5000)
    w.wait_for_background()
    assert w.history.list() == []


def test_ambiguous_failure_records_nothing(qtbot, images):
    w = make(qtbot, FakeClient(error=WindsorError("zaman aşımı", ambiguous=True)))
    w.add_images(images(1))
    w._share()
    qtbot.waitUntil(lambda: not w._busy, timeout=5000)
    w.wait_for_background()
    assert w.history.list() == []


def test_history_share_keeps_main_content(win, qtbot, images):
    draft = images(1)
    win.add_images(draft)
    win.caption_edit.setPlainText("taslak")
    other = images(2)
    with qtbot.waitSignal(win.history_saved, timeout=5000):
        assert win.start_share(other, "eski", from_main=False)
    assert win.image_paths == draft and win.caption_edit.toPlainText() == "taslak"
    assert win.history.list()[0].caption == "eski"
    assert "Paylaşıldı ✓" in win.status_label.text()
    assert [c.text for c in win.captions.list()] == ["eski"]


def test_history_share_failure_keeps_main_content(qtbot, images):
    w = make(qtbot, FakeClient(error=WindsorError("koptu")))
    draft = images(1)
    w.add_images(draft)
    w.caption_edit.setPlainText("taslak")
    assert w.start_share(images(1), "eski", from_main=False)
    qtbot.waitUntil(lambda: not w._busy, timeout=5000)
    assert w.image_paths == draft and w.caption_edit.toPlainText() == "taslak"
    assert "koptu" in w.status_label.text()


def test_start_share_refused_while_busy(qtbot, images):
    gate = threading.Event()
    w = make(qtbot, FakeClient(gate=gate))
    w.add_images(images(1))
    assert w.start_share(list(w.image_paths), "", from_main=True)
    assert not w.start_share(images(1), "", from_main=False)
    gate.set()
    qtbot.waitUntil(lambda: not w._busy, timeout=5000)
    w.wait_for_background()


def test_start_share_rejects_invalid(win, images):
    assert not win.start_share([], "x", from_main=False)
    assert not win._busy


def test_load_post_replaces_content(win, images):
    win.add_images(images(2))
    win.caption_edit.setPlainText("eski")
    new = images(1)
    win.load_post(new, "yeni")
    assert win.image_paths == new and win.caption_edit.toPlainText() == "yeni"
    assert win.has_draft()
    win.load_post([], "  ")
    assert not win.has_draft()


def test_record_error_reported(win, qtbot, images, monkeypatch):
    def boom(*a, **k):
        raise OSError("disk dolu")
    monkeypatch.setattr(win.history, "record", boom)
    win.add_images(images(1))
    win._share()
    qtbot.waitUntil(lambda: "geçmişe kaydedilemedi" in win.status_label.text(), timeout=5000)
    assert "Paylaşıldı ✓" in win.status_label.text()
