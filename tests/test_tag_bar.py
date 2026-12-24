"""Etiket grubu düğme satırı."""
from instapaylas.addons import install_addons, tag_bar
from instapaylas.addons.tag_groups import TagGroupStore


def _bar(win, groups=()):
    s = TagGroupStore()
    for name, text in groups:
        s.add(name, text)
    return tag_bar.install(win)


def test_bar_sits_in_caption_card(win):
    bar = _bar(win)
    card = win.caption_edit.parentWidget()
    assert bar.parentWidget() is card
    layout = card.layout()
    assert layout.indexOf(bar) == layout.count() - 2


def test_empty_state_shows_add_label(win):
    bar = _bar(win)
    assert bar.add_button.text() == "+ Etiket grubu"
    assert bar.add_button.toolTip() == "Yeni etiket grubu"
    assert bar.buttons == {}


def test_click_appends_group(win, qtbot):
    from PySide6.QtCore import Qt
    bar = _bar(win, [("Mağaza", "#seckinbutika")])
    assert bar.add_button.text() == "+"
    win.caption_edit.setPlainText("Elbise")
    (gid, btn), = bar.buttons.items()
    assert btn.text() == "Mağaza" and btn.toolTip() == "#seckinbutika"
    qtbot.mouseClick(btn, Qt.LeftButton)
    assert win.caption_edit.toPlainText() == "Elbise\n\n#seckinbutika"
    assert win.caption_edit.textCursor().position() == len("Elbise\n\n#seckinbutika")


def test_nothing_new_message(win):
    bar = _bar(win, [("Mağaza", "#a")])
    gid = next(iter(bar.buttons))
    assert bar.apply(gid) is True
    assert bar.apply(gid) is False
    assert win.status_label.text() == "Bu gruptaki her şey açıklamada zaten var."


def _many(n):
    return " ".join(f"#t{i}" for i in range(n))


def test_over_limit_asks_and_cancels(win, monkeypatch):
    asked = []
    monkeypatch.setattr(tag_bar, "ask_over_limit", lambda p: asked.append(1) or False)
    bar = _bar(win, [("G", "#x #y")])
    win.caption_edit.setPlainText(_many(29))
    assert bar.apply(next(iter(bar.buttons))) is False
    assert asked and win.caption_edit.toPlainText() == _many(29)


def test_over_limit_confirmed(win, monkeypatch):
    monkeypatch.setattr(tag_bar, "ask_over_limit", lambda p: True)
    bar = _bar(win, [("G", "#x #y")])
    win.caption_edit.setPlainText(_many(29))
    assert bar.apply(next(iter(bar.buttons))) is True
    assert win.caption_edit.toPlainText().endswith("#x #y")


def test_create_edit_remove(win, monkeypatch):
    bar = _bar(win)
    monkeypatch.setattr(tag_bar, "edit_group", lambda p, n, t: ("Kış", "#kis"))
    bar.create()
    (gid, btn), = bar.buttons.items()
    assert btn.text() == "Kış"
    monkeypatch.setattr(tag_bar, "edit_group", lambda p, n, t: ("Kış 2", t))
    bar.edit(gid)
    assert bar.buttons[gid].text() == "Kış 2"
    monkeypatch.setattr(tag_bar, "confirm_delete", lambda p, n: True)
    bar.remove(gid)
    assert bar.buttons == {} and TagGroupStore().list() == []


def test_create_cancelled(win, monkeypatch):
    bar = _bar(win)
    monkeypatch.setattr(tag_bar, "edit_group", lambda p, n, t: None)
    bar.create()
    assert bar.buttons == {}


def test_remove_cancelled_keeps_group(win, monkeypatch):
    bar = _bar(win, [("A", "#a")])
    monkeypatch.setattr(tag_bar, "confirm_delete", lambda p, n: False)
    bar.remove(next(iter(bar.buttons)))
    assert len(bar.buttons) == 1


def test_busy_disables_buttons(win):
    bar = _bar(win, [("A", "#a")])
    win.busy_changed.emit(True)
    assert not bar.add_button.isEnabled()
    assert not any(b.isEnabled() for b in bar.buttons.values())
    win.busy_changed.emit(False)
    assert bar.add_button.isEnabled() and all(b.isEnabled() for b in bar.buttons.values())


def test_apply_refused_while_busy(win):
    bar = _bar(win, [("A", "#a")])
    win._busy = True
    assert bar.apply(next(iter(bar.buttons))) is False
    win._busy = False


def test_recolor_follows_theme(win):
    from instapaylas.ui.theme import COLORS, apply_theme
    from PySide6.QtWidgets import QApplication
    bar = _bar(win)
    apply_theme(QApplication.instance(), "dark")
    try:
        assert COLORS["accent_soft"] in bar.styleSheet()
    finally:
        apply_theme(QApplication.instance(), "light")
    assert COLORS["accent_soft"] in bar.styleSheet()


def test_installed_by_install_addons(win):
    assert install_addons(win) == []
    assert "etiket_gruplari" in win._addons
