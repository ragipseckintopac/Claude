from datetime import datetime, timedelta

import pytest
from PySide6.QtCore import QDate, QTime
from PySide6.QtWidgets import QWidget

from instapaylas.addons.planner import dialogs as mod
from instapaylas.addons.planner.store import FAILED, MISSED, SENDING, UNSURE, WAITING, PlanStore

NOW = datetime(2026, 12, 26, 19, 20).astimezone()


def at(*a):
    return datetime(*a).astimezone()


class Runner(QWidget):
    from PySide6.QtCore import Signal
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.asked, self.sending = [], False

    def share_now(self, id):
        self.asked.append(id)
        return True


@pytest.fixture
def store():
    return PlanStore()


@pytest.fixture
def runner(qtbot):
    r = Runner()
    qtbot.addWidget(r)
    return r


@pytest.fixture
def dialog(store, runner, qtbot):
    d = mod.PlansDialog(store, runner, lambda: NOW)
    qtbot.addWidget(d)
    return d


def add(store, images, due=None, caption="Merhaba", n=1, state=WAITING, error=""):
    plan = store.add(images(n), caption, due or NOW + timedelta(hours=1), "p", "111", "@alfa")
    if state != WAITING:
        store.finish(plan.id, state, error)
    return store.get(plan.id)


@pytest.mark.parametrize("when, text", [
    (at(2026, 12, 26, 20, 0), "Bugün 20:00"), (at(2026, 12, 27, 9, 5), "Yarın 09:05"),
    (at(2026, 12, 25, 18, 0), "Dün 18:00"), (at(2026, 12, 28, 20, 0), "28 Aralık Pazartesi 20:00"),
    (at(2027, 1, 2, 8, 0), "2 Ocak 2027 Cumartesi 08:00")])
def test_when_text(when, text):
    assert mod.when_text(when, NOW) == text


def make(qtbot, now=NOW, start=None, taken=0):
    clock = [now]
    d = mod.PlanDialog("@alfa", lambda when: taken, start, lambda: clock[0])
    qtbot.addWidget(d)
    return d, clock


@pytest.mark.parametrize("now, start, expected", [
    (NOW, None, at(2026, 12, 26, 20, 0)),
    (at(2026, 12, 26, 23, 30), None, at(2026, 12, 27, 0, 0)),
    (at(2026, 12, 26, 19, 58), None, at(2026, 12, 26, 21, 0)),
    (NOW, at(2026, 12, 30, 12, 15), at(2026, 12, 30, 12, 15)),
    (NOW, at(2026, 12, 20, 12, 15), at(2026, 12, 26, 20, 0))])
def test_default_time(qtbot, now, start, expected):
    d, _ = make(qtbot, now, start)
    assert d.value() == expected and d.plan_button.isEnabled()
    assert "@alfa" in d.summary.text()


def test_past_time_blocked(qtbot):
    d, clock = make(qtbot)
    d.time_edit.setTime(QTime(19, 0))
    assert not d.plan_button.isEnabled() and "geçti" in d.summary.text()
    d.time_edit.setTime(QTime(19, 21))
    assert d.plan_button.isEnabled()
    clock[0] = NOW + timedelta(minutes=5)
    d.plan_button.click()
    assert d.result() == 0 and "geçti" in d.summary.text()
    d.date_edit.setDate(QDate(2026, 12, 27))
    d.plan_button.click()
    assert d.result() == 1 and d.value() == at(2026, 12, 27, 19, 21)


def test_same_minute_notice(qtbot):
    d, _ = make(qtbot, taken=1)
    assert "bir planın daha var" in d.notice.text() and not d.notice.isHidden()
    assert make(qtbot)[0].notice.isHidden()


@pytest.mark.parametrize("state, buttons, menu", [
    (WAITING, ["Saati değiştir", "Düzenle"], ["Şimdi paylaş", "Sil"]),
    (SENDING, [], []),
    (MISSED, ["Şimdi paylaş", "Yeni saat"], ["Düzenle", "Sil"]),
    (FAILED, ["Şimdi paylaş", "Yeni saat"], ["Düzenle", "Sil"]),
    (UNSURE, ["Instagram'ı aç", "Paylaşılmış", "Paylaşılmamış"], [])])
def test_actions_per_state(store, dialog, images, state, buttons, menu):
    add(store, images, state=state, error="Bağlantı yok")
    dialog.refresh()
    row = dialog.rows[0]
    assert [b.text() for b in row.buttons] == buttons
    assert [a.text() for a in row.menu_actions] == menu
    assert mod.STATE_TEXT[state] in row.state_label.text()
    if state in (FAILED, UNSURE):
        assert "Bağlantı yok" in row.error_label.text()


def test_attention_first(store, dialog, images):
    a = add(store, images)
    b = add(store, images, state=MISSED, due=NOW + timedelta(hours=5))
    dialog.refresh()
    assert [r.plan.id for r in dialog.rows] == [b.id, a.id]
    assert not dialog.attention_title.isHidden() and not dialog.waiting_title.isHidden()
    store.remove(b.id)
    dialog.refresh()
    assert dialog.attention_title.isHidden()
    store.remove(a.id)
    dialog.refresh()
    assert not dialog.empty_label.isHidden() and dialog.waiting_title.isHidden()


def click(dialog, text):
    row = dialog.rows[0]
    next(x for x in row.buttons + row.menu_actions if x.text() == text).trigger() if text in [
        a.text() for a in row.menu_actions] else next(b for b in row.buttons if b.text() == text).click()


def test_unsure_answers(store, dialog, images):
    plan = add(store, images, state=UNSURE)
    dialog.refresh()
    click(dialog, "Paylaşılmamış")
    assert store.get(plan.id).state == FAILED and dialog.rows[0].buttons[0].text() == "Şimdi paylaş"
    store.finish(plan.id, UNSURE)
    dialog.refresh()
    click(dialog, "Paylaşılmış")
    assert store.list() == [] and dialog.rows == []


def test_opens_the_right_instagram(store, dialog, images, monkeypatch):
    opened = []
    monkeypatch.setattr(mod.QDesktopServices, "openUrl", lambda u: opened.append(u.toString()))
    add(store, images, state=UNSURE)
    dialog.refresh()
    click(dialog, "Instagram'ı aç")
    assert opened == ["https://www.instagram.com/alfa/"]


def test_share_now_asks(store, dialog, runner, images, monkeypatch):
    plan = add(store, images)
    dialog.refresh()
    monkeypatch.setattr(mod, "confirm_share", lambda parent, p: False)
    click(dialog, "Şimdi paylaş")
    assert runner.asked == []
    monkeypatch.setattr(mod, "confirm_share", lambda parent, p: True)
    click(dialog, "Şimdi paylaş")
    assert runner.asked == [plan.id]


def test_share_now_refused_is_told(store, dialog, runner, images, monkeypatch):
    add(store, images)
    dialog.refresh()
    monkeypatch.setattr(mod, "confirm_share", lambda parent, p: True)
    monkeypatch.setattr(runner, "share_now", lambda id: False)
    click(dialog, "Şimdi paylaş")
    assert "sürüyor" in dialog.message.text()


def test_confirm_shows_account(qtbot, store, images):
    box = mod.share_box(None, add(store, images))
    qtbot.addWidget(box)
    assert "@alfa" in box.text()


def test_delete_and_reschedule(store, dialog, images, monkeypatch):
    plan = add(store, images, state=MISSED)
    dialog.refresh()
    new = NOW + timedelta(days=2)
    monkeypatch.setattr(mod, "ask_time", lambda *a, **k: new)
    click(dialog, "Yeni saat")
    assert store.get(plan.id).state == WAITING
    assert store.get(plan.id).when == new.replace(microsecond=0)
    monkeypatch.setattr(mod, "confirm_delete", lambda parent, p: False)
    click(dialog, "Sil")
    assert store.list()
    monkeypatch.setattr(mod, "confirm_delete", lambda parent, p: True)
    click(dialog, "Sil")
    assert store.list() == []


def test_edit_is_requested(store, dialog, images, qtbot):
    plan = add(store, images)
    dialog.refresh()
    with qtbot.waitSignal(dialog.edit_requested) as got:
        click(dialog, "Düzenle")
    assert got.args == [plan.id]


def test_action_on_changed_plan_is_ignored(store, dialog, images, monkeypatch):
    plan = add(store, images)
    dialog.refresh()
    monkeypatch.setattr(mod, "confirm_delete", lambda parent, p: store.claim(plan.id) or True)
    click(dialog, "Sil")
    assert store.get(plan.id).state == SENDING and "paylaşılıyor" in dialog.message.text()


def test_disk_error_is_told(store, dialog, images, monkeypatch):
    def full(*a, **k):
        raise OSError("dolu")
    add(store, images)
    dialog.refresh()
    monkeypatch.setattr(mod, "ask_time", lambda *a, **k: NOW + timedelta(days=1))
    monkeypatch.setattr(store, "reschedule", full)
    click(dialog, "Saati değiştir")
    assert "kaydedilemedi" in dialog.message.text()


def test_refreshes_when_runner_changes(store, dialog, runner, images):
    add(store, images)
    runner.changed.emit()
    assert len(dialog.rows) == 1


def test_long_caption_and_missing_image_fit(store, dialog, images, qtbot):
    plan = add(store, images, caption="çok" * 400, state=FAILED, error="hata " * 60)
    store.paths(plan)[0].unlink()
    dialog.resize(dialog.minimumWidth(), 500)
    dialog.refresh()
    dialog.show()
    qtbot.wait(20)
    assert dialog.scroll.widget().width() <= dialog.scroll.viewport().width()
    assert "bulunamadı" in dialog.rows[0].error_label.text()
    assert not dialog.rows[0].buttons[0].isEnabled()


@pytest.mark.parametrize("state", [FAILED, UNSURE, None])
def test_wide_letters_do_not_push_buttons_out(store, dialog, images, qtbot, qapp, state):
    """Windows'ta yazı daha geniş çıkabilir ya da kullanıcı büyütmüş olabilir."""
    font = qapp.font()
    wide = qapp.font()
    wide.setPointSizeF(font.pointSizeF() * 1.6)
    qapp.setFont(wide)
    try:
        plan = add(store, images, caption="çok" * 400)
        if state:
            store.finish(plan.id, state, "Uzunkelime" * 30)
        dialog.resize(dialog.minimumWidth(), 500)
        dialog.refresh()
        dialog.show()
        qtbot.wait(20)
        assert dialog.scroll.widget().width() <= dialog.scroll.viewport().width()
        row = dialog.rows[0]
        for label in (row.state_label, row.caption_label, row.error_label):
            assert not label.isVisible() or label.height() >= label.heightForWidth(label.width())
    finally:
        qapp.setFont(font)


def test_quarter_steps(qtbot):
    d, _ = make(qtbot)
    d.later_button.click()
    d.later_button.click()
    assert d.value() == at(2026, 12, 26, 20, 30)
    d.earlier_button.click()
    assert d.value() == at(2026, 12, 26, 20, 15)


def test_button_texts(qtbot):
    assert make(qtbot)[0].plan_button.text() == "Planla"
    d = mod.PlanDialog("@a", lambda w: 0, None, lambda: NOW, button="Kaydet")
    qtbot.addWidget(d)
    assert d.plan_button.text() == "Kaydet"


@pytest.mark.parametrize("button", ["Saati değiştir", "Sil"])
def test_sent_while_question_was_open(store, dialog, images, monkeypatch, button):
    plan = add(store, images)
    dialog.refresh()

    def meanwhile(*a, **k):
        store.claim(plan.id)
        store.finish(plan.id, UNSURE, "belli değil")
        return NOW + timedelta(days=1)
    monkeypatch.setattr(mod, "ask_time", meanwhile)
    monkeypatch.setattr(mod, "confirm_delete", meanwhile)
    click(dialog, button)
    assert store.get(plan.id).state == UNSURE and not dialog.message.isHidden()
