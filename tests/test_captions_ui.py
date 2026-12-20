import pytest
from PySide6.QtWidgets import QDialog

from instapaylas.config import Config
from instapaylas.ui import captions_panel as cp
from instapaylas.ui.main_window import MainWindow
from instapaylas.windsor import WindsorError

from conftest import FakeClient


def share_and_wait(win, qtbot):
    win._share()
    qtbot.waitUntil(lambda: not win._busy, timeout=5000)
    win.wait_for_background()


def test_panel_hidden_until_button(win):
    assert win.captions_panel.isHidden()
    win.captions_button.click()
    assert not win.captions_panel.isHidden()


def test_choose_into_empty_box(win):
    win.captions.add("Yeni sezon")
    win.captions_button.click()
    item = win.captions_panel.list_widget.item(0)
    win.captions_panel.list_widget.itemClicked.emit(item)
    assert win.caption_edit.toPlainText() == "Yeni sezon"


@pytest.mark.parametrize("answer,expected", [
    ("Değiştir", "B"), ("Sona ekle", "A\n\nB"), ("Vazgeç", "A")])
def test_choose_into_full_box_asks(win, monkeypatch, answer, expected):
    monkeypatch.setattr(cp, "ask_replace_or_append", lambda parent: answer)
    win.caption_edit.setPlainText("A")
    win.apply_caption("B")
    assert win.caption_edit.toPlainText() == expected


def test_choosing_moves_caption_to_top(win):
    a = win.captions.add("bir")
    win.captions.add("iki")
    win.captions_button.click()
    win.captions_panel.chosen.emit(a.id)
    assert win.captions.list()[0].id == a.id


def test_success_autosaves_caption(win, qtbot, images):
    win.add_images(images(1))
    win.caption_edit.setPlainText("Kış koleksiyonu")
    share_and_wait(win, qtbot)
    assert [c.text for c in win.captions.list()] == ["Kış koleksiyonu"]


def test_failure_does_not_save_caption(qtbot, images):
    w = MainWindow(Config(api_key="K"), client_factory=lambda c: FakeClient(error=WindsorError("x")))
    qtbot.addWidget(w)
    w.add_images(images(1))
    w.caption_edit.setPlainText("kalmasın")
    share_and_wait(w, qtbot)
    assert w.captions.list() == []


@pytest.mark.parametrize("ok,left", [(True, 0), (False, 1)])
def test_panel_delete_asks_and_removes(win, monkeypatch, ok, left):
    asked = []
    monkeypatch.setattr(cp, "confirm_delete", lambda parent, what: asked.append(what) or ok)
    c = win.captions.add("silinecek")
    win.captions_panel.remove(c.id)
    assert asked and len(win.captions.list()) == left
    assert win.captions_panel.list_widget.count() == left


def test_panel_new_and_edit(win, monkeypatch):
    texts = iter(["ilk metin", "düzeltilmiş"])

    def fake_exec(self):
        self.text_edit.setPlainText(next(texts))
        return QDialog.Accepted
    monkeypatch.setattr(cp.CaptionEditDialog, "exec", fake_exec)
    win.captions_panel.new_button.click()
    c = win.captions.list()[0]
    assert c.text == "ilk metin"
    win.captions_panel.edit(c.id)
    assert win.captions.list()[0].text == "düzeltilmiş"
    assert "düzeltilmiş" in win.captions_panel.list_widget.item(0).text()


def test_edit_dialog_use_current(qtbot):
    d = cp.CaptionEditDialog("", "kutudaki")
    qtbot.addWidget(d)
    d.use_current_button.click()
    assert d.result_text() == "kutudaki"
    assert "8 / 2200" in d.counter_label.text()


def test_search_filters_panel(win):
    win.captions.add("İndirim başladı")
    win.captions.add("Yeni sezon")
    win.captions_button.click()
    win.captions_panel.search_edit.setText("indirim")
    assert win.captions_panel.list_widget.count() == 1


def test_captions_button_disabled_while_busy(win, qtbot, images):
    import threading
    gate = threading.Event()
    win.client_factory = lambda cfg: FakeClient(gate=gate)
    win.captions_button.click()
    win.add_images(images(1))
    win._share()
    assert not win.captions_button.isEnabled() and win.captions_panel.isHidden()
    gate.set()
    qtbot.waitUntil(lambda: not win._busy, timeout=5000)
    assert win.captions_button.isEnabled()


def test_corrupt_captions_shows_warning(tmp_path, qtbot):
    (tmp_path / "captions.json").write_text("[bozuk", encoding="utf-8")
    w = MainWindow(Config(api_key="K"))
    qtbot.addWidget(w)
    assert "okunamadı" in w.status_label.text()
