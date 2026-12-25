import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import QRect

import instapaylas.addons as addons
from instapaylas import prefs
from instapaylas.addons.draft import DraftStore
from instapaylas.addons.studio import install as mod
from instapaylas.addons.studio.edit import FONT


@pytest.fixture(autouse=True)
def big_screen(monkeypatch):
    monkeypatch.setattr(mod, "screen_area", lambda w: QRect(0, 0, 1920, 1080))


def with_account(win, client):
    """Hesap eklentisi kurulduktan sonra sahte istemciyle bir hesap ekler."""
    manager = win.profile_manager
    profile = manager.store.add("Alfa", "alfa", "111")
    manager.save_key(profile.id, "KEY")
    manager.apply()
    win.client_factory = lambda cfg: client


def wait_shared(win, qtbot):
    qtbot.waitUntil(lambda: not win._busy and win._thread is None, timeout=5000)
    win.wait_for_background()


def test_opens_in_studio(win):
    classic = win.centralWidget()
    assert addons.install_addons(win) == []
    page = win.studio_page
    assert win.centralWidget().currentWidget() is page
    assert win.centralWidget().widget(0) is classic
    assert win.minimumWidth() == 1180


def test_switch_to_classic_and_back_keeps_post(win, images, qtbot):
    addons.install_addons(win)
    page, stack = win.studio_page, win.centralWidget()
    win.show()
    win.load_post(images(2), "Merhaba")
    page.classic_button.click()
    assert stack.currentIndex() == 0 and win.caption_edit.toPlainText() == "Merhaba"
    win.caption_edit.setPlainText("değişti")
    win.studio_button.click()
    assert stack.currentWidget() is page and page.caption_edit.toPlainText() == "değişti"
    assert len(page.strip.tiles) == 2


def test_view_remembered(win):
    mod.install(win)
    assert mod.load_view() == "studio"
    win.studio_page.classic_button.click()
    assert mod.load_view() == "classic"
    prefs.save_theme("dark")
    assert mod.load_view() == "classic"


def test_opens_classic_when_last_view_was_classic(win):
    mod.save_view("classic")
    mod.install(win)
    assert win.centralWidget().currentIndex() == 0 and win.minimumWidth() == 1060


def test_failure_leaves_classic_intact(win, client, images, qtbot, monkeypatch):
    classic = win.centralWidget()

    def broken(*a):
        raise RuntimeError("kurulamadı")
    monkeypatch.setattr(mod, "StudioPage", broken)
    assert addons.install_addons(win) == ["studyo"]
    with_account(win, client)
    assert win.centralWidget() is classic
    win.load_post(images(1), "x")
    win._share()
    wait_shared(win, qtbot)
    assert client.posted[1] == "x"


def test_late_failure_restores_classic(win, monkeypatch):
    classic = win.centralWidget()

    def broken(*a):
        raise RuntimeError
    monkeypatch.setattr(mod, "attach", broken)
    assert "studyo" in addons.install_addons(win)
    win.show()
    assert win.centralWidget() is classic and classic.isVisible()


def test_hook_error_does_not_break_share(win, client, images, qtbot, monkeypatch):
    mod.install(win)

    def broken(*a):
        raise RuntimeError
    monkeypatch.setattr(win.studio_page, "sync", broken)
    monkeypatch.setattr(win.studio_page, "show_status", broken)
    win.load_post(images(1), "x")
    win._share()
    wait_shared(win, qtbot)
    assert client.posted[1] == "x" and "Paylaşıldı" in win.status_label.text()


def test_narrow_screen_opens_classic(win, monkeypatch):
    monkeypatch.setattr(mod, "screen_area", lambda w: QRect(0, 0, 1024, 768))
    mod.install(win)
    assert win.centralWidget().currentIndex() == 0


def test_window_fits_screen(win, monkeypatch):
    monkeypatch.setattr(mod, "screen_area", lambda w: QRect(0, 0, 1280, 780))
    mod.install(win)
    assert win.width() <= 1280 and win.height() <= 780


def test_draft_restored_into_studio(win, images):
    paths = images(2)
    DraftStore().save(paths, "yarım", sharing=False)
    addons.install_addons(win)
    page = win.studio_page
    assert page.caption_edit.toPlainText() == "yarım" and page.session.photo == paths[0]
    assert "geri yüklendi" in page.status.text()


def test_studio_shares_through_the_core(win, client, images, qtbot):
    addons.install_addons(win)
    with_account(win, client)
    win.load_post(images(2), "Merhaba")
    win.studio_page.share()
    wait_shared(win, qtbot)
    assert client.posted == (["https://w/0.jpg", "https://w/1.jpg"], "Merhaba")
    qtbot.wait(20)
    assert DraftStore().load() is None


def test_close_waits_for_render(win, images, qtbot):
    addons.install_addons(win)
    page = win.studio_page
    page.open_path(images(1)[0])
    page.add_current()
    win.close()
    assert len(page.store.list()) == 1


def test_font_asset_exists():
    assert FONT.is_file()
    root = Path(__file__).parent.parent
    for name in (".github/workflows/build.yml", "build.sh", "build.bat"):
        assert "instapaylas/addons/studio/assets" in (root / name).read_text(encoding="utf-8"), name


def test_control_script(tmp_path):
    root = Path(__file__).parent.parent
    out = tmp_path / "k.jpg"
    run = subprocess.run([sys.executable, "scripts/studyo_kontrol.py", str(out)], cwd=root,
                         env={**__import__("os").environ, "PYTHONPATH": str(root)})
    assert run.returncode == 0
    with Image.open(out) as im:
        assert im.size == (1080, 1920)


def test_close_is_refused_while_a_share_is_pending(win, client, images, qtbot, monkeypatch):
    from instapaylas.addons.studio import page as page_mod
    addons.install_addons(win)
    with_account(win, client)
    win.show()
    page = win.studio_page
    page.open_path(images(1)[0])
    monkeypatch.setattr(page_mod, "ask_unsaved", lambda *a, **k: "add")
    page.share()
    assert page.rendering and win.close() is False and win.isVisible()
    assert "kapat" in page.status.text()
    qtbot.waitUntil(lambda: client.posted is not None)
    wait_shared(win, qtbot)


def test_photo_added_just_before_close_is_in_the_draft(win, images, qtbot):
    addons.install_addons(win)
    page = win.studio_page
    page.open_path(images(1)[0])
    page.add_current()
    assert win.close()
    assert DraftStore().load().paths == page.store.list()


def test_share_button_visible_on_small_laptop(win, monkeypatch):
    monkeypatch.setattr(mod, "screen_area", lambda w: QRect(0, 0, 1366, 728))
    mod.install(win)
    assert win.centralWidget().currentWidget() is win.studio_page
    assert win.height() <= 728 - 38 and win.minimumHeight() <= win.height()
    assert win.studio_page.minimumSizeHint().height() <= win.height()


def test_folder_is_scanned_once_at_start(win, tmp_path, monkeypatch):
    from instapaylas.addons.studio import library
    library.save_folder(tmp_path)
    calls, real = [], library._scan
    monkeypatch.setattr(library, "_scan", lambda *a: calls.append(1) or real(*a))
    mod.install(win)
    assert len(calls) == 1
