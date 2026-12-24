"""Otomatik taslak: kaydet, açılışta geri yükle, paylaşınca temizle."""
import threading

from conftest import FakeClient
from instapaylas.addons import draft_watch, install_addons
from instapaylas.addons.draft import DraftStore
from instapaylas.config import Config
from instapaylas.windsor import WindsorError
from instapaylas.ui.main_window import MainWindow

RESTORED = "Yarım kalan gönderi geri yüklendi."


def _window(qtbot, client=None):
    client = client or FakeClient()
    w = MainWindow(Config(api_key="KEY"), client_factory=lambda cfg: client)
    qtbot.addWidget(w)
    return w


def test_changes_are_saved(win, images):
    watcher = draft_watch.install(win, interval_ms=10_000)
    paths = images(2)
    win.add_images(paths)
    win.caption_edit.setPlainText("x")
    watcher.poll()
    d = DraftStore().load()
    assert d.paths == paths and d.caption == "x"


def test_timer_saves_without_explicit_poll(win, images, qtbot):
    draft_watch.install(win, interval_ms=10)
    win.add_images(images(1))
    qtbot.waitUntil(lambda: DraftStore().load() is not None, timeout=2000)


def test_restore_on_install(qtbot, images):
    paths = images(2)
    DraftStore().save(paths, "merhaba")
    w = _window(qtbot)
    watcher = draft_watch.install(w, interval_ms=10_000)
    assert w.image_paths == paths
    assert w.caption_edit.toPlainText() == "merhaba"
    assert w.status_label.text() == RESTORED
    assert watcher.store.path.exists()


def test_restore_reports_missing(qtbot, images):
    a, b = images(2)
    DraftStore().save([a, b], "x")
    b.unlink()
    w = _window(qtbot)
    draft_watch.install(w, interval_ms=10_000)
    assert w.image_paths == [a]
    assert w.status_label.text() == RESTORED + " (1 görsel bulunamadı)"


def test_restore_skipped_when_window_not_empty(win, images):
    win.caption_edit.setPlainText("elle yazdım")
    DraftStore().save(images(1), "eski")
    watcher = draft_watch.install(win, interval_ms=10_000)
    assert win.caption_edit.toPlainText() == "elle yazdım"
    assert win.image_paths == []
    assert watcher.restore() is False


def test_restore_warns_when_closed_during_share(qtbot, images):
    DraftStore().save(images(1), "x", sharing=True)
    w = _window(qtbot)
    draft_watch.install(w, interval_ms=10_000)
    assert w.status_label.text().startswith(RESTORED)
    assert "Instagram'da kontrol et" in w.status_label.text()


def test_share_start_marks_draft_as_sharing(qtbot, images):
    gate = threading.Event()
    w = _window(qtbot, FakeClient(gate=gate))
    draft_watch.install(w, interval_ms=10_000)
    w.add_images(images(1))
    w._share()
    try:
        assert w._busy
        assert DraftStore().load().sharing is True
    finally:
        gate.set()
        qtbot.waitUntil(lambda: not w._busy, timeout=5000)
        w.wait_for_background()


def test_successful_share_clears_draft(qtbot, images):
    w = _window(qtbot)
    watcher = draft_watch.install(w, interval_ms=10_000)
    w.add_images(images(1))
    w.caption_edit.setPlainText("x")
    watcher.poll()
    w._share()
    qtbot.waitUntil(lambda: not w._busy, timeout=5000)
    qtbot.waitUntil(lambda: not watcher.store.path.exists(), timeout=2000)
    w.wait_for_background()


def test_failed_share_keeps_draft(qtbot, images):
    w = _window(qtbot, FakeClient(error=WindsorError("x")))
    draft_watch.install(w, interval_ms=10_000)
    paths = images(1)
    w.add_images(paths)
    w._share()
    qtbot.waitUntil(lambda: not w._busy, timeout=5000)
    qtbot.wait(20)
    d = DraftStore().load()
    assert d.paths == paths and d.sharing is True  # gönderi paylaşılmış olabilir: uyarı kalır


def test_close_flushes(win, images):
    draft_watch.install(win, interval_ms=10_000)
    paths = images(1)
    win.add_images(paths)
    win.close()
    assert DraftStore().load().paths == paths


def test_installed_by_install_addons(win):
    assert install_addons(win) == []
    assert "otomatik_taslak" in win._addons


def test_failed_share_restores_with_warning(qtbot, images):
    """Cevabı belirsiz hata: gönderi paylaşılmış olabilir; taslak uyarıyla geri gelmeli."""
    w = _window(qtbot, FakeClient(error=WindsorError("zaman aşımı", ambiguous=True)))
    draft_watch.install(w, interval_ms=10_000)
    paths = images(1)
    w.add_images(paths)
    w._share()
    qtbot.waitUntil(lambda: not w._busy, timeout=5000)
    qtbot.wait(20)
    w.close()
    w2 = _window(qtbot)
    draft_watch.install(w2, interval_ms=10_000)
    assert w2.image_paths == paths
    assert "Instagram'da kontrol et" in w2.status_label.text()


def test_warning_dropped_after_content_changes(qtbot, images):
    DraftStore().save(images(1), "x", sharing=True)
    w = _window(qtbot)
    watcher = draft_watch.install(w, interval_ms=10_000)
    watcher.poll()
    assert DraftStore().load().sharing is True
    w.caption_edit.setPlainText("yeni metin")
    watcher.poll()
    assert DraftStore().load().sharing is False


def test_history_share_leaves_draft_unflagged(win, qtbot, images):
    watcher = draft_watch.install(win, interval_ms=10_000)
    win.caption_edit.setPlainText("ana ekran")
    watcher.poll()
    assert win.start_share(images(1), "geçmişten", from_main=False)
    assert DraftStore().load().sharing is False
    qtbot.waitUntil(lambda: not win._busy, timeout=5000)
    qtbot.wait(20)
    d = DraftStore().load()
    assert d.caption == "ana ekran" and d.sharing is False
