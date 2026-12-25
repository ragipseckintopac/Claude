import threading

import pytest
from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog

from instapaylas.addons import profile_bar
from instapaylas.addons.studio import page as mod
from instapaylas.addons.studio.edit import Crop, Recipe
from instapaylas.windsor import WindsorError


@pytest.fixture
def photos(tmp_path):
    d = tmp_path / "urunler"
    d.mkdir()
    out = []
    for i in range(12):
        p = d / f"urun_{i:02}.jpg"
        Image.linear_gradient("L").convert("RGB").resize((300, 400)).save(p)
        out.append(p)
    return out


@pytest.fixture
def page(win, qtbot):
    p = mod.StudioPage(win)
    qtbot.addWidget(p)
    mod.attach(p)
    p.resize(1400, 860)
    p.show()
    yield p
    p.shutdown()


def add(page, qtbot, path=None):
    if path:
        page.open_path(path)
    assert page.add_current()
    qtbot.waitUntil(lambda: not page.rendering)


def wait_shared(win, qtbot):
    qtbot.waitUntil(lambda: not win._busy and win._thread is None, timeout=5000)
    win.wait_for_background()


def answer(monkeypatch, value):
    asked = []
    monkeypatch.setattr(mod, "ask_unsaved", lambda parent, can_skip=True, verb="": asked.append(1) or value)
    return asked


def test_end_to_end_share(page, win, client, photos, qtbot, monkeypatch):
    uploaded = []
    real = client.upload_images
    monkeypatch.setattr(client, "upload_images", lambda p: uploaded.extend(p) or real(p))
    shared = []
    real_start = win.start_share
    win.start_share = lambda paths, *a, **k: shared.append(list(paths)) or real_start(paths, *a, **k)
    page.library.set_folder(photos[0].parent)
    page.library.opened.emit(photos[3])
    page.style_panel.cards["film"].click()
    page.text_bar.edit.setText("YENİ")
    page.style_panel.add_button.click()
    qtbot.waitUntil(lambda: len(win.image_paths) == 1)
    page.caption_edit.setPlainText("Merhaba #butik")
    qtbot.mouseClick(page.share_button, Qt.LeftButton)
    wait_shared(win, qtbot)
    assert client.posted[1] == "Merhaba #butik" and len(shared) == 1
    assert shared[0][0].parent == page.store.root and len(uploaded) == 1
    assert win.history.list()[0].caption == "Merhaba #butik"
    assert win.image_paths == [] and page.session.photo is None
    assert "Paylaşıldı" in page.status.text()


def test_unsaved_edit_cancel(page, win, client, photos, qtbot, monkeypatch):
    add(page, qtbot, photos[0])
    before = list(win.image_paths)
    page.session.set(light=80)
    asked = answer(monkeypatch, "cancel")
    page.share()
    assert asked == [1] and not win._busy and win.image_paths == before
    assert page.session.recipe.light == 80


def test_unsaved_edit_skip_shares_existing(page, win, client, photos, qtbot, monkeypatch):
    add(page, qtbot, photos[0])
    before = list(win.image_paths)
    page.open_path(photos[1])
    page.session.set(light=80)
    answer(monkeypatch, "skip")
    page.share()
    assert win._sharing[0] == before
    wait_shared(win, qtbot)
    assert client.posted and page.session.photo == photos[1] and page.session.recipe.light == 80


def test_unsaved_edit_add_then_share_once(page, win, client, photos, qtbot, monkeypatch):
    add(page, qtbot, photos[0])
    before = list(win.image_paths)
    page.session.set(light=80)
    answer(monkeypatch, "add")
    calls = []
    real = win.start_share
    win.start_share = lambda paths, *a, **k: calls.append(list(paths)) or real(paths, *a, **k)
    page.share()
    assert calls == []
    qtbot.waitUntil(lambda: bool(calls))
    wait_shared(win, qtbot)
    assert len(calls) == 1 and len(calls[0]) == 1 and calls[0] != before


def test_share_with_empty_post_offers_to_add(page, win, client, photos, qtbot, monkeypatch):
    seen = []
    monkeypatch.setattr(mod, "ask_unsaved", lambda parent, can_skip=True, verb="": seen.append(can_skip) or "add")
    assert not page.share_button.isEnabled()
    page.open_path(photos[0])
    assert page.share_button.isEnabled()
    page.share_button.click()
    assert seen == [False]
    qtbot.waitUntil(lambda: client.posted is not None)
    wait_shared(win, qtbot)


def test_share_locked_while_rendering_and_busy(page, win, client, photos, qtbot, monkeypatch):
    add(page, qtbot, photos[0])
    gate = threading.Event()
    real = mod.render
    monkeypatch.setattr(mod, "render", lambda *a: gate.wait(5) and real(*a))
    page.session.set(light=70)
    page.add_current()
    assert page.rendering and not page.share_button.isEnabled() and not win.share_button.isEnabled()
    assert not page.style_panel.add_button.isEnabled() and not page.add_current()
    win._refresh()
    assert not win.share_button.isEnabled()
    page.share()
    assert not win._busy
    gate.set()
    qtbot.waitUntil(lambda: not page.rendering)
    assert page.share_button.isEnabled() and win.share_button.isEnabled()
    client.gate = threading.Event()
    page.share()
    assert win._busy and not page.share_button.isEnabled() and page.caption_edit.isReadOnly()
    client.gate.set()
    wait_shared(win, qtbot)


def test_render_finishing_while_busy_leaves_post(page, win, client, photos, qtbot, monkeypatch):
    add(page, qtbot, photos[0])
    before = list(win.image_paths)
    gate = threading.Event()
    real = mod.render
    monkeypatch.setattr(mod, "render", lambda *a: gate.wait(5) and real(*a))
    page.session.set(light=70)
    page.add_current()
    client.gate = threading.Event()
    assert win.start_share(before, "geçmişten", from_main=False)
    gate.set()
    qtbot.waitUntil(lambda: not page.rendering)
    assert win.image_paths == before and page.session.recipe.light == 70 and page.unsaved()
    client.gate.set()
    wait_shared(win, qtbot)
    assert "Hazırladıklarım" in page.notice.text()


def test_double_click_shares_once(page, win, client, photos, qtbot):
    add(page, qtbot, photos[0])
    calls = []
    real = win.client_factory
    win.client_factory = lambda cfg: calls.append(1) or real(cfg)
    page.share()
    page.share()
    wait_shared(win, qtbot)
    assert calls == [1]


def test_ambiguous_error_is_shown_and_not_retried(page, win, client, photos, qtbot):
    error = WindsorError("zaman aşımı")
    error.ambiguous = True
    client.error = error
    add(page, qtbot, photos[0])
    calls = []
    real = client.create_post
    client.create_post = lambda *a: calls.append(1) or real(*a)
    page.share()
    wait_shared(win, qtbot)
    qtbot.wait(50)
    assert calls == [1] and "Instagram" in page.status.text() and "kontrol" in page.status.text()
    assert len(win.image_paths) == 1


def test_caption_syncs_both_ways(page, win):
    page.caption_edit.setPlainText("stüdyodan #a")
    assert win.caption_edit.toPlainText() == "stüdyodan #a"
    win.caption_edit.setPlainText("klasikten")
    assert page.caption_edit.toPlainText() == "klasikten"
    assert page.counter.text() == win.counter_label.text()


def test_typing_keeps_cursor(page, win, qtbot):
    page.caption_edit.setPlainText("abc")
    cursor = page.caption_edit.textCursor()
    cursor.setPosition(1)
    page.caption_edit.setTextCursor(cursor)
    qtbot.keyClicks(page.caption_edit, "xy")
    assert win.caption_edit.toPlainText() == "axybc"
    assert page.caption_edit.textCursor().position() == 3


def test_limit_ten(page, win, photos, qtbot):
    for p in photos[:10]:
        page.toggle(p)
    page.toggle(photos[10])
    assert win.image_paths == photos[:10] and "10" in page.status.text()
    page.open_path(photos[11])
    assert not page.add_current() and not page.rendering


def test_toggle_marks_and_removes(page, win, photos, qtbot):
    page.library.set_folder(photos[0].parent)
    page.toggle(photos[0])
    assert win.image_paths == [photos[0]]
    page.toggle(photos[0])
    assert win.image_paths == []
    add(page, qtbot, photos[1])
    assert photos[1] in page.marks()
    page.toggle(photos[1])
    assert win.image_paths == []


def test_toggle_open_photo_adds_the_edited_version(page, win, photos, qtbot):
    page.open_path(photos[0])
    page.session.set(style="film")
    page.open_path(photos[1])
    page.toggle(photos[0])
    qtbot.waitUntil(lambda: len(win.image_paths) == 1)
    assert page.store.info(win.image_paths[0])[1].style == "film"


def test_edits_survive_switching_photos(page, photos):
    page.open_path(photos[0])
    page.session.set(light=80)
    page.open_path(photos[1])
    assert page.session.recipe == Recipe()
    page.open_path(photos[0])
    assert page.session.recipe.light == 80


def test_update_keeps_position(page, win, photos, qtbot):
    for p in photos[:3]:
        add(page, qtbot, p)
    old = list(win.image_paths)
    page.open_path(old[1])
    assert page.style_panel.add_button.text() == "Gönderiyi güncelle"
    page.session.set(light=70)
    add(page, qtbot)
    assert win.image_paths[0] == old[0] and win.image_paths[2] == old[2]
    assert win.image_paths[1] != old[1] and old[1].exists()


def test_reopen_post_photo_restores_recipe(page, win, photos, qtbot):
    page.open_path(photos[0])
    page.session.set(style="retro", feed=Crop("4:5"))
    add(page, qtbot)
    page.open_path(photos[1])
    page.strip.selected.emit(0)
    assert page.session.photo == photos[0] and page.session.recipe.style == "retro"
    assert not page.unsaved()


def test_raw_post_photo_opens_as_it_will_be_posted(page, win, photos):
    win.add_images([photos[0]])
    page.open_path(photos[0])
    assert page.session.recipe.feed.ratio == "ozgun" and not page.unsaved()


def test_history_edit_loads_into_studio(page, win, photos, qtbot):
    add(page, qtbot, photos[0])
    page.share()
    wait_shared(win, qtbot)
    entry = win.history.list()[0]
    paths = win.history.image_paths(entry)
    win.load_post(paths, entry.caption)
    assert page.session.photo == paths[0] and [t.path for t in page.strip.tiles] == paths


def test_account_change_updates_target(win, qtbot):
    manager = profile_bar.install(win)
    manager.store.add("Alfa", "alfa", "111")
    b = manager.store.add("Beta", "beta", "222")
    manager.apply()
    page = mod.StudioPage(win)
    qtbot.addWidget(page)
    mod.attach(page)
    assert page.target_label.text() == "Gönderi @beta hesabına gidecek"
    a = next(p for p in manager.store.list() if p.id != b.id)
    manager.activate(a.id)
    assert page.target_label.text() == "Gönderi @alfa hesabına gidecek"
    assert page.title.text() == "Alfa"
    page.shutdown()


def test_export_story_size_and_no_overwrite(page, photos, tmp_path, qtbot, monkeypatch):
    out = tmp_path / "cikti"
    out.mkdir()
    mine = out / "urun_00-hikaye.jpg"
    mine.write_text("benim dosyam")
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a, **k: str(out))
    page.open_path(photos[0])
    page.export("both")
    qtbot.waitUntil(lambda: not page.rendering)
    assert mine.read_text() == "benim dosyam"
    with Image.open(out / "urun_00-hikaye-2.jpg") as im:
        assert im.size == (1080, 1920)
    with Image.open(out / "urun_00-gonderi.jpg") as im:
        assert im.size == (300, 300)
    assert "kaydedildi" in page.notice.text() and page.window_.image_paths == []


def test_disk_full_keeps_edit(page, win, photos, qtbot, monkeypatch):
    def full(*a):
        raise OSError(28, "No space left")
    monkeypatch.setattr(page.store, "add", full)
    page.open_path(photos[0])
    page.session.set(light=80)
    page.add_current()
    qtbot.waitUntil(lambda: not page.rendering)
    assert win.image_paths == [] and page.session.recipe.light == 80
    assert "kaydedilemedi" in page.notice.text()


def test_photo_vanishing_before_add(page, win, photos, qtbot):
    page.open_path(photos[0])
    photos[0].unlink()
    page.add_current()
    qtbot.waitUntil(lambda: not page.rendering)
    assert win.image_paths == [] and "açılamadı" in page.notice.text()


def test_delete_refused_when_in_post(page, win, photos, qtbot, monkeypatch):
    monkeypatch.setattr(mod.cp, "confirm_delete", lambda *a: True)
    add(page, qtbot, photos[0])
    made = win.image_paths[0]
    page.delete_made(made)
    assert made.exists() and "gönderide" in page.status.text()
    win._remove_image(0)
    page.delete_made(made)
    assert not made.exists() and page.unsaved()


def test_original_files_untouched(page, win, photos, qtbot):
    before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in photos}
    for p in photos[:2]:
        page.open_path(p)
        page.session.set(style="canli", turns=1)
        add(page, qtbot)
    page.share()
    wait_shared(win, qtbot)
    assert {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in photos} == before


def test_broken_photo_is_reported(page, photos, tmp_path):
    page.open_path(photos[0])
    bad = tmp_path / "bozuk.jpg"
    bad.write_bytes(b"x")
    page.open_path(bad)
    assert page.session.photo == photos[0] and "bozuk.jpg" in page.status.text()
    page.toggle(bad)
    assert page.window_.image_paths == []


def test_templates_apply_and_save(page, photos, monkeypatch):
    page.open_path(photos[0])
    page.library.template_buttons["hazir-indirim"].click()
    assert page.session.recipe.feed_text.text == "İNDİRİM" and page.text_bar.isVisible()
    monkeypatch.setattr(mod.QInputDialog, "getText", lambda *a, **k: ("Bizim", True))
    page.library.save_template_button.click()
    assert [t.name for t in page.templates.list()][-1] == "Bizim"
    tid = page.templates.list()[-1].id
    monkeypatch.setattr(mod.cp, "confirm_delete", lambda *a: True)
    page.library.template_delete_buttons[tid].click()
    assert len(page.templates.list()) == 3


def test_saved_captions_and_tag_groups(page, win, monkeypatch):
    cap = win.captions.add("Kayıtlı yazı")
    page.captions_button.click()
    assert page.captions_panel.isVisible()
    page.captions_panel.chosen.emit(win.captions.list()[0].id)
    assert page.caption_edit.toPlainText() == "Kayıtlı yazı" and not page.captions_panel.isVisible()
    group = page.tag_bar.store.add("Mağaza", "#butik")
    page.tag_bar.refresh()
    page.tag_bar.apply(group.id)
    assert "#butik" in page.caption_edit.toPlainText()


def test_avatar_choice(page, win, photos, monkeypatch):
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(photos[0]), ""))
    page.choose_avatar()
    assert page.avatars.get("varsayilan") is not None
    assert not win.preview._avatar.pixmap().isNull()
    page.remove_avatar()
    assert page.avatars.get("varsayilan") is None


def test_classic_requested(page, qtbot):
    with qtbot.waitSignal(page.classic_requested):
        page.classic_button.click()


# --- bağımsız incelemede bulunanlar ---
def slow_render(monkeypatch):
    gate, real = threading.Event(), mod.render
    monkeypatch.setattr(mod, "render", lambda *a: gate.wait(5) and real(*a))
    return gate


def count_shares(win):
    calls, real = [], win.start_share
    win.start_share = lambda *a, **k: calls.append(a) or real(*a, **k)
    return calls


def test_edit_on_another_post_photo_is_asked(page, win, photos, qtbot, monkeypatch):
    add(page, qtbot, photos[0])
    add(page, qtbot, photos[1])
    page.open_path(photos[0])
    page.session.set(light=80)
    page.open_path(photos[1])
    asked, calls = answer(monkeypatch, "cancel"), count_shares(win)
    page.share()
    assert asked == [1] and calls == [] and page.session.photo == photos[0]
    assert page.session.recipe.light == 80


def test_all_waiting_edits_are_added_before_share(page, win, photos, qtbot, monkeypatch):
    for p in photos[:2]:
        add(page, qtbot, p)
    old = list(win.image_paths)
    for p in photos[:2]:
        page.open_path(p)
        page.session.set(light=80)
    asked, calls = answer(monkeypatch, "add"), count_shares(win)
    page.share()
    qtbot.waitUntil(lambda: bool(calls))
    wait_shared(win, qtbot)
    assert len(asked) == 2 and len(calls) == 1 and not set(calls[0][0]) & set(old)


def test_square_crop_of_raw_photo_is_remembered(page, win, photos):
    win.add_images(photos[:2])
    page.open_path(photos[0])
    page.session.set_ratio("1:1")
    page.open_path(photos[1])
    page.open_path(photos[0])
    assert page.session.recipe.feed.ratio == "1:1" and page.unsaved()


def test_caption_limits_hold_with_empty_post(page, win, photos, qtbot, monkeypatch):
    page.open_path(photos[0])
    page.caption_edit.setPlainText(" ".join(f"#e{i}" for i in range(35)))
    assert not page.share_button.isEnabled()
    answer(monkeypatch, "add")
    calls = count_shares(win)
    page.share()
    qtbot.wait(100)
    qtbot.waitUntil(lambda: not page.rendering)
    assert calls == [] and "30" in page.status.text()


def test_change_while_preparing_cancels_the_share(page, win, photos, qtbot, monkeypatch):
    add(page, qtbot, photos[0])
    page.open_path(photos[1])
    gate, calls = slow_render(monkeypatch), count_shares(win)
    answer(monkeypatch, "add")
    page.share()
    win.caption_edit.setPlainText("başka yazı")
    gate.set()
    qtbot.waitUntil(lambda: not page.rendering)
    assert calls == [] and len(win.image_paths) == 2 and "paylaşılmadı" in page.notice.text()


def test_account_change_while_preparing_cancels_the_share(page, win, photos, qtbot, monkeypatch):
    gate, calls = slow_render(monkeypatch), count_shares(win)
    answer(monkeypatch, "add")
    page.open_path(photos[0])
    page.share()
    assert page.rendering and not page.account_button.isEnabled() and page.strip.locked
    win.config = type(win.config)(win.config.api_key, "999")
    gate.set()
    qtbot.waitUntil(lambda: not page.rendering)
    assert calls == []


def test_post_replaced_while_preparing_is_left_alone(page, win, photos, qtbot, monkeypatch):
    add(page, qtbot, photos[0])
    page.session.set(light=80)
    gate, calls = slow_render(monkeypatch), count_shares(win)
    answer(monkeypatch, "add")
    page.share()
    win.load_post([photos[5]], "eski gönderi")
    gate.set()
    qtbot.waitUntil(lambda: not page.rendering)
    assert win.image_paths == [photos[5]] and calls == []
    assert "Hazırladıklarım" in page.notice.text()


def test_removed_photo_does_not_come_back(page, win, photos, qtbot, monkeypatch):
    add(page, qtbot, photos[0])
    page.session.set(light=80)
    gate = slow_render(monkeypatch)
    page.add_current()
    win._remove_image(0)
    gate.set()
    qtbot.waitUntil(lambda: not page.rendering)
    assert win.image_paths == []


def test_check_instagram_warning_is_not_overwritten(page, win, photos, tmp_path, qtbot, monkeypatch):
    add(page, qtbot, photos[0])
    warning = "Paylaşılamadı: Gönderi yine de paylaşılmış olabilir; Instagram'da kontrol et."
    win.status_label.setText(warning)
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a, **k: str(tmp_path))
    page.export("feed")
    qtbot.waitUntil(lambda: not page.rendering)
    page.open_path(tmp_path / "yok.jpg")
    page.session.set(light=80)
    add(page, qtbot)
    assert page.status.text() == warning


def test_export_locked_while_sharing(page, win, client, photos, qtbot):
    add(page, qtbot, photos[0])
    client.gate = threading.Event()
    page.share()
    assert not page.save_button.isEnabled()
    client.gate.set()
    wait_shared(win, qtbot)


# --- Planla ---
@pytest.fixture
def plans(page, monkeypatch):
    page.plan_button.show()
    asked = []
    page.plan_requested.connect(lambda: asked.append(1))
    return asked


def test_plan_buttons_hidden_without_planner(page):
    assert page.plan_button.isHidden() and page.plans_button.isHidden()


def test_plan_emits_only_when_ready(page, win, client, photos, qtbot, plans):
    calls = count_shares(win)
    page.plan()
    assert plans == [] and not page.plan_button.isEnabled()
    add(page, qtbot, photos[0])
    page.caption_edit.setPlainText(" ".join(f"#e{i}" for i in range(35)))
    page.plan()
    assert plans == [] and not page.plan_button.isEnabled()
    page.caption_edit.setPlainText("Merhaba")
    page.plan_button.click()
    assert plans == [1] and calls == []
    client.gate = threading.Event()
    page.share()
    page.plan()
    assert plans == [1] and not page.plan_button.isEnabled()
    client.gate.set()
    wait_shared(win, qtbot)


@pytest.mark.parametrize("choice, asked", [("add", [1]), ("skip", [1]), ("cancel", [])])
def test_plan_asks_for_unadded_edit(page, win, photos, qtbot, plans, monkeypatch, choice, asked):
    add(page, qtbot, photos[0])
    old = list(win.image_paths)
    page.session.set(light=80)
    verbs = []
    monkeypatch.setattr(mod, "ask_unsaved", lambda p, can_skip=True, verb="": verbs.append(verb) or choice)
    page.plan()
    qtbot.waitUntil(lambda: not page.rendering)
    assert plans == asked and verbs == ["planla"]
    assert (win.image_paths != old) == (choice == "add")


def test_change_while_preparing_cancels_plan(page, win, photos, qtbot, plans, monkeypatch):
    gate = slow_render(monkeypatch)
    answer(monkeypatch, "add")
    page.open_path(photos[0])
    page.plan()
    win.caption_edit.setPlainText("başka")
    gate.set()
    qtbot.waitUntil(lambda: not page.rendering)
    assert plans == [] and "planlanmadı" in page.notice.text() and len(win.image_paths) == 1


def test_close_while_preparing_plan(page, win, photos, qtbot, plans, monkeypatch):
    gate, calls = slow_render(monkeypatch), count_shares(win)
    answer(monkeypatch, "add")
    page.open_path(photos[0])
    page.plan()
    assert not page.may_close() and "planlanacak" in page.status.text()
    gate.set()
    page.shutdown()
    assert plans == [] and calls == []


def test_post_taken_clears_screen_and_canvas(page, win, photos, qtbot):
    add(page, qtbot, photos[0])
    win.caption_edit.setPlainText("Merhaba")
    page.post_taken()
    assert win.image_paths == [] and win.caption_edit.toPlainText() == ""
    assert page.session.photo is None


def test_post_taken_keeps_unadded_edit(page, win, photos, qtbot):
    add(page, qtbot, photos[0])
    page.session.set(light=80)
    page.post_taken()
    assert win.image_paths == [] and page.session.recipe.light == 80
