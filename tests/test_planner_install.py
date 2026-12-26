import threading
from datetime import datetime, timedelta

import pytest
from PIL import Image
from PySide6.QtCore import QRect
from PySide6.QtWidgets import QApplication

import instapaylas.addons as addons
from instapaylas.addons.draft import DraftStore
from instapaylas.addons.planner import install as mod
from instapaylas.addons.planner import runner as runner_mod
from instapaylas.addons.planner import tray as tray_mod
from instapaylas.addons.planner.store import FAILED, MISSED, UNSURE, PlanStore
from instapaylas.addons.studio import install as studio_install
from instapaylas.config import Config
from instapaylas.ui.main_window import MainWindow

NOW = datetime(2026, 12, 26, 19, 20).astimezone()
EIGHT = datetime(2026, 12, 26, 20, 0).astimezone()


@pytest.fixture(autouse=True)
def surroundings(monkeypatch, client):
    clock = [NOW]
    monkeypatch.setattr(studio_install, "screen_area", lambda w: QRect(0, 0, 1920, 1080))
    monkeypatch.setattr(mod, "local_now", lambda: clock[0])
    monkeypatch.setattr(runner_mod, "client_for", lambda w, p: client)
    monkeypatch.setattr(QApplication, "quit", lambda *a: None)
    monkeypatch.setattr(tray_mod, "ask_quit", lambda parent, n: True)
    return clock


@pytest.fixture
def clock(surroundings):
    return surroundings


def start(win, client, account=True):
    assert addons.install_addons(win) == []
    if account and not win.profile_manager.store.list():
        m = win.profile_manager
        for label, number in (("Alfa", "111"), ("Beta", "222")):
            m.save_key(m.store.add(label, label.lower(), number).id, "KEY")
        m.apply()
    win.client_factory = lambda cfg: client
    return win.planner


@pytest.fixture
def planner(win, client):
    p = start(win, client)
    yield p
    p.close()


def pick(monkeypatch, when):
    seen = []
    monkeypatch.setattr(mod, "ask_time", lambda parent, store, account, start, now, *a: seen.append(
        (account, start)) or when)
    return seen


def plan_post(planner, win, images, qtbot, monkeypatch, n=2, caption="Merhaba", when=EIGHT):
    win.load_post(images(n), caption)
    seen = pick(monkeypatch, when)
    win.studio_page.plan()
    qtbot.waitUntil(lambda: not win.studio_page.rendering)
    return seen


def test_plan_from_studio_to_history(planner, win, client, images, qtbot, monkeypatch, clock):
    page = win.studio_page
    assert not page.plan_button.isHidden() and not page.plans_button.isHidden()
    seen = plan_post(planner, win, images, qtbot, monkeypatch)
    assert seen == [("@beta", None)] and client.posted is None
    assert win.image_paths == [] and win.caption_edit.toPlainText() == ""
    assert page.plans_button.text() == "Planlananlar (1)" and "Bugün 20:00" in page.status.text()
    plan = planner.store.list()[0]
    assert (plan.when, plan.account_id, plan.account_name) == (EIGHT, "222", "@beta")
    clock[0] = EIGHT
    planner.runner.tick()
    qtbot.waitUntil(lambda: not planner.runner.sending)
    planner.runner.tick()
    assert client.posted[1] == "Merhaba" and len(win.history.list()) == 1
    assert page.plans_button.text() == "Planlananlar"


def test_cancel_keeps_post(planner, win, images, qtbot, monkeypatch):
    plan_post(planner, win, images, qtbot, monkeypatch, when=None)
    assert len(win.image_paths) == 2 and planner.store.list() == []


def test_broken_image_reported_at_planning(planner, win, images, qtbot, monkeypatch, tmp_path):
    bad = tmp_path / "bozuk.jpg"
    bad.write_bytes(b"resim degil")
    win.load_post(images(1) + [bad], "x")
    pick(monkeypatch, EIGHT)
    win.studio_page.plan()
    qtbot.waitUntil(lambda: not win.studio_page.rendering)
    assert planner.store.list() == [] and len(win.image_paths) == 2
    assert "bozuk.jpg" in win.studio_page.notice.text()


def test_disk_full_keeps_post(planner, win, images, qtbot, monkeypatch):
    def full(*a, **k):
        raise OSError("GIZLI")
    monkeypatch.setattr(planner.store, "add", full)
    plan_post(planner, win, images, qtbot, monkeypatch)
    text = win.studio_page.notice.text()
    assert len(win.image_paths) == 2 and "Disk" in text and "GIZLI" not in text


def test_no_account_opens_setup_instead(win, client, images, monkeypatch, qtbot):
    planner = start(win, client, account=False)
    opened = []
    monkeypatch.setattr(win, "_open_settings", lambda *a: opened.append(1))
    seen = plan_post(planner, win, images, qtbot, monkeypatch)
    assert opened == [1] and seen == [] and planner.store.list() == []
    planner.close()


def slow_add(planner, monkeypatch):
    gate, real = threading.Event(), planner.store.add
    monkeypatch.setattr(planner.store, "add", lambda *a, **k: gate.wait(5) and real(*a, **k))
    return gate


def test_change_while_copying_is_not_lost(planner, win, images, qtbot, monkeypatch):
    gate = slow_add(planner, monkeypatch)
    win.load_post(images(1), "ilk")
    pick(monkeypatch, EIGHT)
    win.studio_page.plan()
    assert not win.studio_page.share_button.isEnabled() and win.close() is False
    win.caption_edit.setPlainText("sonradan")
    gate.set()
    qtbot.waitUntil(lambda: not win.studio_page.rendering)
    assert planner.store.list()[0].caption == "ilk"
    assert win.caption_edit.toPlainText() == "sonradan" and len(win.image_paths) == 1
    assert "plana girmedi" in win.studio_page.notice.text()


def test_edit_moves_plan_to_screen(planner, win, images, qtbot, monkeypatch):
    plan_post(planner, win, images, qtbot, monkeypatch)
    win.profile_manager.activate(win.profile_manager.store.list()[0].id)
    plan = planner.store.list()[0]
    planner.edit(plan.id)
    assert planner.store.list() == [] and win.caption_edit.toPlainText() == "Merhaba"
    assert len(win.image_paths) == 2 and all(p.is_file() for p in win.image_paths)
    assert win.config.account_id == "222"
    seen = pick(monkeypatch, EIGHT)
    win.studio_page.plan()
    assert seen == [("@beta", EIGHT)]
    qtbot.waitUntil(lambda: not win.studio_page.rendering)
    assert len(planner.store.list()) == 1


def test_edit_reopens_the_studio_version(planner, win, images, qtbot, monkeypatch):
    page = win.studio_page
    source = images(1)[0]
    page.open_path(source)
    page.session.set(light=80)
    page.add_current()
    qtbot.waitUntil(lambda: not page.rendering)
    made = list(win.image_paths)
    pick(monkeypatch, EIGHT)
    page.plan()
    qtbot.waitUntil(lambda: not page.rendering)
    planner.edit(planner.store.list()[0].id)
    assert win.image_paths == made and page.session.photo == source and page.session.recipe.light == 80


def test_edit_asks_before_replacing(planner, win, images, qtbot, monkeypatch):
    plan_post(planner, win, images, qtbot, monkeypatch)
    win.load_post(images(1), "başka")
    monkeypatch.setattr(mod, "confirm_replace", lambda parent: False)
    planner.edit(planner.store.list()[0].id)
    assert len(planner.store.list()) == 1 and win.caption_edit.toPlainText() == "başka"


def test_edit_with_deleted_account_warns(planner, win, images, qtbot, monkeypatch):
    plan_post(planner, win, images, qtbot, monkeypatch)
    plan = planner.store.list()[0]
    win.profile_manager.store.delete(plan.profile_id)
    win.profile_manager.apply()
    planner.edit(plan.id)
    assert win.config.account_id == "111" and "@beta" in win.studio_page.notice.text()


def test_edit_while_sharing_is_refused(planner, win, images, qtbot, monkeypatch):
    plan_post(planner, win, images, qtbot, monkeypatch)
    win._set_busy(True)
    planner.edit(planner.store.list()[0].id)
    assert len(planner.store.list()) == 1
    win._set_busy(False)


def test_edited_images_survive_restart(planner, win, client, images, qtbot, monkeypatch):
    plan_post(planner, win, images, qtbot, monkeypatch)
    folder = planner.store.root
    unused = planner.store.add(images(1), "", EIGHT, "p", "1", "@a")
    planner.store.remove(unused.id, keep_files=True)
    planner.edit(planner.store.list()[0].id)
    paths = list(win.image_paths)
    assert win.close()
    planner.close()
    win.single_instance.release()
    assert DraftStore().load().paths == paths
    again = MainWindow(Config(api_key="KEY"), client_factory=lambda cfg: client)
    qtbot.addWidget(again)
    second = start(again, client)
    assert again.image_paths == paths and all(p.is_file() for p in paths)
    assert not (folder / unused.id).exists()
    second.close()


@pytest.mark.parametrize("state", [MISSED, FAILED, UNSURE, None])
def test_startup_opens_list_for_attention(win, client, images, qtbot, state):
    store = PlanStore()
    plan = store.add(images(1), "", EIGHT, "p", "1", "@a")
    if state:
        store.finish(plan.id, state)
    planner = start(win, client)
    win.show()
    qtbot.wait(50)
    assert bool(planner.dialog and planner.dialog.isVisible()) == bool(state)
    planner.close()


def test_missed_while_closed(win, client, images, qtbot, clock):
    PlanStore().add(images(1), "", EIGHT, "p", "1", "@a")
    clock[0] = EIGHT + timedelta(days=1)
    planner = start(win, client)
    qtbot.wait(50)
    assert planner.store.list()[0].state == MISSED and planner.dialog.isVisible()
    assert client.posted is None
    planner.close()


def test_second_copy_does_not_run_plans(win, client, images, qtbot, clock, monkeypatch):
    from instapaylas.addons.planner import single
    monkeypatch.setattr(single.SingleInstance, "owner", False, raising=False)
    monkeypatch.setattr(addons, "_single", lambda w: None)
    PlanStore().add(images(1), "", EIGHT, "p", "1", "@a")
    monkeypatch.setattr(addons, "ADDONS", addons.ADDONS[1:])
    planner = start(win, client)
    clock[0] = EIGHT
    planner.runner.tick()
    qtbot.wait(50)
    assert not planner.runner.enabled and client.posted is None
    page = win.studio_page
    assert page.plan_button.isHidden() and page.plans_button.text() == "Planlar çalışmıyor"
    assert "yeniden aç" in page.notice.text()
    win.studio_page.plans_button.click()
    assert "yeniden aç" in win.studio_page.notice.text() and planner.dialog is None
    planner.close()


def test_show_request_restores_hidden_window(planner, win):
    win.show()
    win.hide()
    win.single_instance.show_requested.emit()
    assert win.isVisible()


def test_failure_leaves_studio_working(win, client, monkeypatch):
    def broken(*a, **k):
        raise RuntimeError("x")
    monkeypatch.setattr(mod, "TrayController", broken)
    assert addons.install_addons(win) == ["planla"]
    page = win.studio_page
    assert page.plan_button.isHidden() and page.plans_button.isHidden() and win.close()


def test_works_in_classic_view(planner, win, client, images, qtbot, clock, monkeypatch):
    plan_post(planner, win, images, qtbot, monkeypatch)
    win.studio_page.classic_button.click()
    clock[0] = EIGHT
    planner.runner.tick()
    qtbot.waitUntil(lambda: client.posted is not None and not planner.runner.sending)


def test_plans_run_without_studio(win, client, images, qtbot, clock, monkeypatch):
    monkeypatch.setattr(addons, "ADDONS", [a for a in addons.ADDONS if a[0] != "studyo"])
    PlanStore().add(images(1), "Selam", EIGHT, "p", "1", "@a")
    planner = start(win, client)
    clock[0] = EIGHT
    planner.runner.tick()
    qtbot.waitUntil(lambda: client.posted is not None and not planner.runner.sending)
    planner.close()


def test_corrupt_plans_are_told(win, client):
    path = PlanStore().path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{", encoding="utf-8")
    planner = start(win, client)
    assert "Planların okunamadı" in win.status_label.text()
    planner.close()


def test_buttons_stand_in_the_studio(planner, win, qtbot):
    page = win.studio_page
    win.show()
    qtbot.wait(20)
    for button in (page.plans_button, page.plan_button):
        assert button.window() is win and button.isVisible()
    order = [b.mapTo(page, b.rect().topLeft()).x()
             for b in (page.history_button, page.plans_button, page.classic_button)]
    assert order == sorted(order) and len(set(order)) == 3


def test_edit_question_open_while_sent(planner, win, images, qtbot, monkeypatch):
    plan_post(planner, win, images, qtbot, monkeypatch)
    plan = planner.store.list()[0]
    win.load_post(images(1), "başka")

    def meanwhile(parent):
        planner.store.claim(plan.id)
        planner.store.finish(plan.id, UNSURE)
        return True
    monkeypatch.setattr(mod, "confirm_replace", meanwhile)
    planner.edit(plan.id)
    assert planner.store.get(plan.id).state == UNSURE and win.caption_edit.toPlainText() == "başka"


def test_draft_is_cleared_at_once(planner, win, images, qtbot, monkeypatch):
    win.load_post(images(1), "Merhaba")
    win._addons["otomatik_taslak"].flush()
    assert DraftStore().load()
    pick(monkeypatch, EIGHT)
    win.studio_page.plan()
    qtbot.waitUntil(lambda: not win.studio_page.rendering)
    assert DraftStore().load() is None


def test_account_without_username_has_no_false_link(win, client, images, qtbot, monkeypatch):
    from instapaylas.addons import profile_manage
    monkeypatch.setattr(profile_manage, "ask_names", lambda *a, **k: None)  # açılıştaki ad sorusu
    planner = start(win, client, account=False)
    m = win.profile_manager
    m.save_key(m.store.add("Moda Evi", "", "333", migrated=True).id, "KEY")
    m.apply()
    win.client_factory = lambda cfg: client
    plan_post(planner, win, images, qtbot, monkeypatch)
    assert planner.store.list()[0].account_name == "Moda Evi"
    planner.close()
