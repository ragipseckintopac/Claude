"""Paylaşım hazırla'nın stüdyoya bağlanması."""
import json
import threading

import pytest
from PIL import Image
from PySide6.QtCore import QRect
from PySide6.QtWidgets import QApplication

import instapaylas.addons as addons
from instapaylas.addons.ai.services import Result
from instapaylas.addons.brand import backdrop as backdrop_mod
from instapaylas.addons.brand import install as mod
from instapaylas.addons.brand.kit import Brand, BrandStore
from instapaylas.addons.planner import runner as runner_mod
from instapaylas.addons.planner import tray as tray_mod
from instapaylas.addons.studio import install as studio_install
from instapaylas.addons.studio.edit import Crop, Recipe
from instapaylas.addons.studio.store import StudioStore
from instapaylas.storage import data_dir

BRAND = Brand("Seçkin Butik")


@pytest.fixture(autouse=True)
def surroundings(monkeypatch, client):
    monkeypatch.setattr(studio_install, "screen_area", lambda w: QRect(0, 0, 1920, 1080))
    monkeypatch.setattr(runner_mod, "client_for", lambda w, p: client)
    monkeypatch.setattr(QApplication, "quit", lambda *a: None)
    monkeypatch.setattr(mod, "ask_leave", lambda parent: True)  # soru penceresi testi bekletmesin
    monkeypatch.setattr(tray_mod, "ask_quit", lambda parent, n: True)


@pytest.fixture
def gate(monkeypatch):
    go = threading.Event()
    go.set()
    go.calls = 0

    def paint(*a, **k):
        go.calls += 1
        go.wait(4)
        return Result(Image.new("RGB", (540, 960), "green"), .05)
    monkeypatch.setattr(backdrop_mod, "draw_image", paint)
    yield go
    go.set()


def begin(win, client, qtbot):
    assert addons.install_addons(win) == []
    m = win.profile_manager
    if not m.store.list():
        m.save_key(m.store.add("Alfa", "alfa", "111").id, "KEY")
    m.apply()
    win.client_factory = lambda cfg: client
    win.show()
    qtbot.waitUntil(lambda: not win.studio_page.post_button.isHidden())
    return win.brand_helper


@pytest.fixture
def helper(win, client, qtbot, gate):
    h = begin(win, client, qtbot)
    h.brands.save(win.profile_manager.store.active().id, BRAND)
    if win.ai_helper is not None:
        win.ai_helper.accounts.save("google", "AIzaX")
    yield h
    win.planner.close()


def settle(qtbot, d):
    qtbot.waitUntil(lambda: not d.jobs and not d.timer.isActive(), timeout=8000)


def open_post(qtbot, h):
    h.page.post_button.click()
    settle(qtbot, h.dialog)
    return h.dialog


def test_installed_last():
    assert [n for n, _ in addons.ADDONS][-1] == "marka"


def test_button_opens_with_or_without_photo(helper, images, qtbot):
    d = open_post(qtbot, helper)
    assert d.post().product is None
    d.reject()
    qtbot.waitUntil(lambda: helper.dialog is None)
    helper.page.open_path(images(1)[0])
    helper.page.session.set(style="film")
    d = open_post(qtbot, helper)
    assert d.post().product is not None


def test_finished_design_is_not_offered_as_product(helper, qtbot):
    d = open_post(qtbot, helper)
    d.use_button.click()
    qtbot.waitUntil(lambda: helper.dialog is None)
    assert helper.page.session.photo is not None
    assert open_post(qtbot, helper).post().product is None


def test_first_use_asks_brand_then_opens(helper, qtbot):
    pid = helper.window_.profile_manager.store.active().id
    helper.brands.delete(pid)
    helper.page.post_button.click()
    assert helper.dialog is None and helper.brand_dialog.name_edit.text() == "Alfa"
    helper.brand_dialog.reject()
    assert helper.dialog is None and helper.brands.get(pid) is None
    helper.page.post_button.click()
    helper.brand_dialog.save_button.click()
    assert helper.dialog.brand.name == "Alfa" and helper.dialog.isVisible()


def test_brand_button_updates_open_window(helper, qtbot):
    d = open_post(qtbot, helper)
    d.message_edit.setText("Yazdığım kalır")
    d.brand_button.click()
    helper.brand_dialog.name_edit.setText("Yeni Ad")
    helper.brand_dialog.save_button.click()
    assert d.brand.name == "Yeni Ad" and d.message_edit.text() == "Yazdığım kalır"


def test_used_opens_in_studio_not_posted(helper, win, client, qtbot):
    d = open_post(qtbot, helper)
    d.use_button.click()
    qtbot.waitUntil(lambda: helper.dialog is None)
    s = helper.page.session
    assert helper.page.store.owns(s.saved) and s.photo.parent == data_dir() / "brand_posts"
    assert win.image_paths == [] and helper.page.library.made_grid.model().paths() == [s.saved]
    assert client.uploads == [] if hasattr(client, "uploads") else True
    helper.page.add_current()
    assert win.image_paths == [s.saved]


def test_account_switch_uses_other_brand(helper, win, qtbot):
    m = win.profile_manager
    first = m.store.active().id
    second = m.store.add("Beta", "beta", "222")
    m.save_key(second.id, "K2")
    m.apply()
    helper.page.post_button.click()
    assert helper.dialog is None and helper.brand_dialog.name_edit.text() == "Beta"
    helper.brand_dialog.save_button.click()
    assert helper.dialog.brand.name == "Beta"
    helper.dialog.reject()
    qtbot.waitUntil(lambda: helper.dialog is None)
    m.store.set_active(first)
    m.apply()
    assert open_post(qtbot, helper).brand.name == "Seçkin Butik"


def test_deleted_account_brand_is_removed(win, client, qtbot):
    store = BrandStore()
    for name in ("eski", "varsayilan"):
        store.save(name, BRAND)
    from instapaylas.addons.profiles import ProfileStore
    store.save(ProfileStore().add("Alfa", "alfa", "111").id, BRAND)
    begin(win, client, qtbot)
    assert "eski" not in store.ids() and len(store.ids()) == 2
    win.planner.close()


@pytest.mark.parametrize("text", ["{bozuk", '{"profiles": 5}', '{"profiles": [{"label": "x"}]}', None])
def test_unreadable_accounts_delete_no_brand(text):
    BrandStore().save("a", BRAND)
    if text is not None:
        (data_dir() / "profiles.json").write_text(text, encoding="utf-8")
    mod.clean(BrandStore(), StudioStore())
    assert BrandStore().ids() == {"a"}


def test_unused_sources_cleaned_at_start(tmp_path):
    root = data_dir() / "brand_posts"
    root.mkdir(parents=True)
    for name in ("bos", "dolu"):
        Image.new("RGB", (80, 100), "red").save(root / f"{name}.jpg")
    store = StudioStore()
    path = store.add(Image.new("RGB", (80, 100)), root / "dolu.jpg", Recipe(feed=Crop("4:5")))
    note = next(store.root.glob("*.json"))
    good = note.read_text(encoding="utf-8")
    note.write_text("{", encoding="utf-8")
    mod.clean(BrandStore(), store)
    assert len(list(root.glob("*.jpg"))) == 2  # hangisi kullanılıyor belli değil
    note.write_text(good, encoding="utf-8")
    mod.clean(BrandStore(), store)
    assert [p.name for p in root.glob("*.jpg")] == ["dolu.jpg"] and path.is_file()


def test_second_copy_does_not_clean(helper, monkeypatch):
    calls = []
    monkeypatch.setattr(mod, "clean", lambda *a: calls.append(a))

    class Second:
        owner = False
    helper.window_.single_instance = Second()
    helper.start()
    assert not calls and not helper.page.post_button.isHidden()


def test_close_asks_while_paying(helper, win, qtbot, gate, monkeypatch):
    asked = []
    monkeypatch.setattr(mod, "ask_leave", lambda parent: asked.append(1) or False)
    d = open_post(qtbot, helper)
    assert helper.may_close() and not asked
    gate.clear()
    d.paint_button.click()
    assert not helper.page.may_close() and asked == [1]
    d.reject()
    assert not helper.may_close()  # pencere kapansa da istek sürüyor
    helper.page.post_button.click()  # ikinci pencere ve ikinci istek olmaz
    assert helper.dialog is d and "çiziliyor" in helper.page.notice.text()
    gate.set()
    qtbot.waitUntil(lambda: helper.dialog is None)
    assert helper.may_close() and gate.calls == 1
    assert "arka plan" in helper.page.notice.text().lower()


def test_late_failure_is_told(helper, qtbot, gate, monkeypatch):
    d = open_post(qtbot, helper)
    gate.clear()
    monkeypatch.setattr(backdrop_mod, "save_jpeg", lambda *a: (_ for _ in ()).throw(OSError("dolu")))
    d.paint_button.click()
    d.reject()
    gate.set()
    qtbot.waitUntil(lambda: helper.dialog is None)
    assert "Ücret yazılmış olabilir" in helper.page.notice.text()


def test_window_hidden_to_tray_comes_back(helper, qtbot):
    d = open_post(qtbot, helper)
    d.message_edit.setText("Yarım iş")
    d.hide()
    helper.page.post_button.click()
    assert helper.dialog is d and d.isVisible() and d.message_edit.text() == "Yarım iş"


def test_without_studio_or_ai_program_opens(win, client, qtbot, monkeypatch):
    left = [a for a in addons.ADDONS if a[0] != "yapay_zeka"]
    monkeypatch.setattr(addons, "ADDONS", left)
    h = begin(win, client, qtbot)
    h.brands.save(win.profile_manager.store.active().id, BRAND)
    d = open_post(qtbot, h)
    assert not d.paint_button.isVisibleTo(d) and not d.accounts_button.isVisibleTo(d) and d.use_button.isEnabled()
    win.planner.close()


def test_without_studio(win):
    assert mod.install(win) is None


def test_brand_files_hold_no_key(helper, qtbot, gate):
    d = open_post(qtbot, helper)
    d.paint_button.click()
    settle(qtbot, d)
    for path in data_dir().rglob("*.json"):
        assert "AIzaX" not in path.read_text(encoding="utf-8")
    assert json.loads(next(BrandStore().root.glob("*/brand.json")).read_text(encoding="utf-8"))["name"]


@pytest.mark.parametrize("which", ["paylaşım", "marka"])
def test_hidden_window_of_other_account_is_not_shown(helper, win, qtbot, which):
    m = win.profile_manager
    first = m.store.active().id
    old = open_post(qtbot, helper)
    if which == "marka":
        old.brand_button.click()
        helper.brand_dialog.hide()
    old.hide()
    second = m.store.add("Beta", "beta", "222")
    m.save_key(second.id, "K2")
    m.apply()
    helper.brands.save(second.id, Brand("Beta Butik"))
    helper.page.post_button.click()
    assert helper.dialog is not old and helper.dialog.brand.name == "Beta Butik" and helper.brand_dialog is None
    assert helper.brands.get(first) == BRAND


def test_other_account_waits_for_running_drawing(helper, win, qtbot, gate):
    old = open_post(qtbot, helper)
    gate.clear()
    old.paint_button.click()
    old.hide()
    m = win.profile_manager
    m.save_key(m.store.add("Beta", "beta", "222").id, "K2")
    m.apply()
    helper.page.post_button.click()
    assert old.isHidden() and old.closed and "çiziliyor" in helper.page.notice.text()
    gate.set()
    qtbot.waitUntil(lambda: helper.dialog is None)
    assert gate.calls == 1 and len(helper.backdrops.list()) == 1
