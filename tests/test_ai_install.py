import threading
from datetime import timedelta
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import QRect
from PySide6.QtWidgets import QApplication

import instapaylas.addons as addons
from instapaylas.addons.ai import install as mod
from instapaylas.addons.ai import maker as maker_mod
from instapaylas.addons.ai.cutout import AiError
from instapaylas.addons.ai.services import Result
from instapaylas.addons.planner import runner as runner_mod
from instapaylas.addons.planner import tray as tray_mod
from instapaylas.addons.planner.runner import local_now
from instapaylas.addons.studio import install as studio_install
from instapaylas.addons.studio.edit import Text
from instapaylas.storage import data_dir


@pytest.fixture(autouse=True)
def surroundings(monkeypatch, client):
    monkeypatch.setattr(studio_install, "screen_area", lambda w: QRect(0, 0, 1920, 1080))
    monkeypatch.setattr(runner_mod, "client_for", lambda w, p: client)
    monkeypatch.setattr(QApplication, "quit", lambda *a: None)
    monkeypatch.setattr(tray_mod, "ask_quit", lambda parent, n: True)


@pytest.fixture
def gate(monkeypatch):
    """Ücretli firma: bekletilebilir."""
    go = threading.Event()
    go.set()
    go.calls = 0

    def edit(*a, **k):
        go.calls += 1
        go.wait(4)
        return Result(Image.new("RGB", (800, 1000), "green"), .05)
    monkeypatch.setattr(maker_mod, "edit_photo", edit)
    yield go
    go.set()


@pytest.fixture
def ai(win, client, qtbot, gate):
    assert addons.install_addons(win) == []
    m = win.profile_manager
    m.save_key(m.store.add("Alfa", "alfa", "111").id, "KEY")
    m.apply()
    win.client_factory = lambda cfg: client
    helper = win.ai_helper
    helper.accounts.save("google", "AIzaX")
    helper.accounts.selected = "google"
    win.show()
    qtbot.waitUntil(lambda: not win.studio_page.tools.ai_button.isHidden())
    yield helper
    win.planner.close()


def make(qtbot, ai):
    ai.page.tools.ai_button.click()
    d = ai.dialog
    d.make_button.click()
    qtbot.waitUntil(lambda: len(d.results) == 1)
    return d


def finish(qtbot, ai, gate):
    gate.set()
    qtbot.waitUntil(lambda: ai.dialog is None)


def use(qtbot, ai):
    d = make(qtbot, ai)
    d.use_button.click()
    qtbot.waitUntil(lambda: ai.dialog is None)


def test_installed_after_planner():
    assert [n for n, _ in addons.ADDONS][-3:-1] == ["planla", "yapay_zeka"]


def test_button_needs_photo_and_idle(ai, win, images, qtbot):
    button = ai.page.tools.ai_button
    assert not button.isEnabled()
    ai.page.open_path(images(1)[0])
    assert button.isEnabled()
    win._busy = True
    win._refresh()
    assert not button.isEnabled()
    win._busy = False
    win._refresh()


def test_use_opens_result_but_does_not_post_it(ai, win, images, qtbot):
    ai.page.open_path(images(1)[0])
    use(qtbot, ai)
    s = ai.page.session
    assert ai.page.store.owns(s.saved) and s.photo.parent == data_dir() / "ai"
    assert win.image_paths == [] and ai.page.library.made_grid.model().paths() == [s.saved]
    ai.page.add_current()
    assert win.image_paths == [s.saved]
    first = s.saved
    s.set(feed_text=Text("İNDİRİM"))
    s.commit()
    ai.page.add_current()
    qtbot.waitUntil(lambda: not ai.page.rendering)
    assert win.image_paths != [first] and len(win.image_paths) == 1


def test_open_edit_is_not_lost(ai, images, qtbot):
    photo = images(1)[0]
    ai.page.open_path(photo)
    ai.page.session.set(style="film")
    ai.page.session.commit()
    use(qtbot, ai)
    ai.page.open_path(photo)
    assert ai.page.session.recipe.style == "film"


def test_result_after_closing_goes_to_library(ai, images, qtbot, gate):
    gate.clear()
    ai.page.open_path(images(1)[0])
    ai.page.tools.ai_button.click()
    ai.dialog.make_button.click()
    ai.dialog.cancel_button.click()
    ai.page.tools.ai_button.click()  # ikinci pencere açılmaz
    assert ai.dialog.isHidden() and "hazırlanıyor" in ai.page.notice.text()
    gate.set()
    qtbot.waitUntil(lambda: ai.dialog is None)
    assert gate.calls == 1 and len(ai.page.store.list()) == 1
    assert "Hazırladıklarım" in ai.page.notice.text()


def test_late_failure_is_told(ai, images, qtbot, gate, monkeypatch):
    def fail(*a, **k):
        gate.wait(4)
        raise AiError("Ücret yazılmış olabilir", unsure=True)
    monkeypatch.setattr(maker_mod, "edit_photo", fail)
    gate.clear()
    ai.page.open_path(images(1)[0])
    ai.page.tools.ai_button.click()
    ai.dialog.make_button.click()
    ai.dialog.cancel_button.click()
    gate.set()
    qtbot.waitUntil(lambda: ai.dialog is None)
    assert "Ücret yazılmış olabilir" in ai.page.notice.text()


def test_quitting_during_paid_request_asks_once(ai, win, images, qtbot, gate, monkeypatch):
    asked, answer = [], [False]
    monkeypatch.setattr(mod, "ask_leave", lambda parent: asked.append(1) or answer[0])
    gate.clear()
    ai.page.open_path(images(1)[0])
    ai.page.tools.ai_button.click()
    ai.dialog.make_button.click()
    ai.dialog.cancel_button.click()
    assert not win.close() and win.isVisible() and len(asked) == 1
    win.planner.tray.quit()
    assert win.isVisible() and len(asked) == 2
    answer[0] = True
    assert win.close() and len(asked) == 3
    finish(qtbot, ai, gate)


def test_computer_shutdown_is_not_blocked(ai, win, images, qtbot, gate, monkeypatch):
    monkeypatch.setattr(mod, "ask_leave", lambda parent: pytest.fail("soru sorulmamalı"))
    gate.clear()
    ai.page.open_path(images(1)[0])
    ai.page.tools.ai_button.click()
    ai.dialog.make_button.click()
    ai.dialog.cancel_button.click()
    win.planner.tray.session_ending()
    assert win.close()
    finish(qtbot, ai, gate)


def test_plan_is_shared_while_dialog_is_open(ai, win, images, client, qtbot):
    photo = images(1)[0]
    ai.page.open_path(photo)
    ai.page.tools.ai_button.click()
    planner = win.planner
    planner.store.add([photo], "yazı", local_now() - timedelta(minutes=1),
                      win.profile_manager.store.active().id, "111", "@alfa")
    planner.runner.tick()
    qtbot.waitUntil(lambda: client.posted is not None)
    qtbot.waitUntil(lambda: not planner.runner.sending)
    assert ai.dialog.isVisible()
    ai.dialog.reject()


def test_crash_leftover_is_recovered_at_start(win, client, qtbot):
    root = data_dir() / "ai"
    root.mkdir(parents=True)
    Image.new("RGB", (800, 1000), "green").save(root / "20261228-101010-abcdef.yeni.jpg")
    (root / "20261228-101010-aaaaaa.jpg").write_bytes(b"kullanilmayan")
    assert addons.install_addons(win) == []
    qtbot.waitUntil(lambda: not win.studio_page.tools.ai_button.isHidden())
    assert [Path(p).name for p in root.iterdir()] == ["20261228-101010-abcdef.jpg"]
    assert len(win.studio_page.store.list()) == 1 and "kurtarıldı" in win.studio_page.notice.text()
    win.planner.close()


def test_broken_ai_leaves_studio_and_plans(win, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError
    monkeypatch.setattr(mod, "AiAccounts", boom)
    assert addons.install_addons(win) == ["yapay_zeka"]
    assert win.studio_page.tools.ai_button.isHidden() and win.planner is not None
    assert win.close()


def test_reopening_during_free_job_promises_nothing(ai, images, qtbot, monkeypatch):
    go = threading.Event()
    monkeypatch.setattr(ai.maker, "make", lambda r: go.wait(4) and (_ for _ in ()).throw(AiError("x")))
    monkeypatch.setattr(ai.maker.cut, "ready", lambda: True)
    ai.page.open_path(images(1)[0])
    ai.page.tools.ai_button.click()
    ai.dialog.choose_provider("free")
    ai.dialog.make_button.click()
    ai.dialog.cancel_button.click()
    ai.page.tools.ai_button.click()
    assert ai.page.notice.text() and "Hazırladıklarım" not in ai.page.notice.text()
    go.set()
    qtbot.waitUntil(lambda: ai.dialog is None)


def test_hidden_dialog_comes_back(ai, images):
    ai.page.open_path(images(1)[0])
    ai.page.tools.ai_button.click()
    d = ai.dialog
    d.hide()  # pencere saatin yanına küçülünce olan
    ai.page.tools.ai_button.click()
    assert ai.dialog is d and d.isVisible()
    d.reject()


def test_windsor_keys_are_foreign(ai):
    assert ai.accounts.refuse("cloudflare", "KEY")
