from datetime import datetime, timedelta

import pytest
from PySide6.QtWidgets import QDialog

from instapaylas.history import HistoryStore
from instapaylas.ui import captions_panel as cp
from instapaylas.ui import history_dialog as hd
from instapaylas.ui.history_dialog import ConfirmShareDialog, HistoryDialog, relative_time


@pytest.fixture
def filled(win, images):
    a = win.history.record(images(1), "Yaz indirimi", "1", "M1")
    b = win.history.record(images(3), "Kış koleksiyonu\nikinci satır\nüçüncü", "1", "M2")
    return win, a, b


def open_dialog(win, qtbot):
    d = win.open_history()
    qtbot.addWidget(d)
    return d


def test_rows_show_entries_newest_first(filled, qtbot):
    win, a, b = filled
    d = open_dialog(win, qtbot)
    assert [r.entry.id for r in d.rows] == [b.id, a.id]
    assert d.rows[0].count_badge.text() == "⧉ 3" and not d.rows[0].count_badge.isHidden()
    assert d.rows[1].count_badge.isHidden()
    assert "üçüncü" not in d.rows[0].caption_label.text()
    assert d.summary_label.text().startswith("2 paylaşım ·")


def test_empty_state(win, qtbot):
    d = open_dialog(win, qtbot)
    assert d.rows == [] and not d.empty_label.isHidden()


def test_open_history_reuses_dialog(win, qtbot):
    assert open_dialog(win, qtbot) is win.open_history()


def test_confirm_dialog_default_is_cancel(qtbot, filled):
    win, a, _ = filled
    d = ConfirmShareDialog(a, win.history, None)
    qtbot.addWidget(d)
    assert d.cancel_button.isDefault() and not d.share_button.isDefault()


def test_share_now_confirmed_starts_history_share(filled, qtbot, monkeypatch):
    win, a, _ = filled
    calls = []
    monkeypatch.setattr(win, "start_share", lambda p, c, from_main: calls.append((p, c, from_main)) or True)
    monkeypatch.setattr(ConfirmShareDialog, "exec", lambda self: QDialog.Accepted)
    d = open_dialog(win, qtbot)
    d.rows[1].share_now_button.click()
    assert calls == [(win.history.image_paths(a), "Yaz indirimi", False)]
    assert not d.isVisible()


def test_share_now_cancelled_does_nothing(filled, qtbot, monkeypatch):
    win, a, _ = filled
    calls = []
    monkeypatch.setattr(win, "start_share", lambda *x, **k: calls.append(1) or True)
    monkeypatch.setattr(ConfirmShareDialog, "exec", lambda self: QDialog.Rejected)
    d = open_dialog(win, qtbot)
    d.rows[1].share_now_button.click()
    assert calls == []


@pytest.mark.parametrize("answer", [True, False])
def test_edit_loads_post_and_asks_when_draft(filled, qtbot, monkeypatch, images, answer):
    win, a, _ = filled
    draft = images(1)
    win.add_images(draft)
    asked = []
    monkeypatch.setattr(hd, "confirm_replace", lambda parent: asked.append(1) or answer)
    d = open_dialog(win, qtbot)
    d.rows[1].edit_button.click()
    assert asked == [1]
    if answer:
        assert win.image_paths == win.history.image_paths(a)
        assert win.caption_edit.toPlainText() == "Yaz indirimi"
    else:
        assert win.image_paths == draft


def test_edit_without_draft_does_not_ask(filled, qtbot, monkeypatch):
    win, a, _ = filled
    monkeypatch.setattr(hd, "confirm_replace", lambda parent: pytest.fail("sormamalı"))
    d = open_dialog(win, qtbot)
    d.rows[1].edit_button.click()
    assert win.caption_edit.toPlainText() == "Yaz indirimi"


def test_delete_asks_and_removes(filled, qtbot, monkeypatch):
    win, a, b = filled
    monkeypatch.setattr(cp, "confirm_delete", lambda parent, what: True)
    d = open_dialog(win, qtbot)
    d.rows[1].delete_action.trigger()
    assert [e.id for e in win.history.list()] == [b.id] and len(d.rows) == 1


def test_delete_blocked_when_loaded(filled, qtbot, monkeypatch):
    win, a, _ = filled
    monkeypatch.setattr(cp, "confirm_delete", lambda parent, what: pytest.fail("sormamalı"))
    shown = []
    monkeypatch.setattr(hd, "inform", lambda parent, text: shown.append(text))
    win.load_post(win.history.image_paths(a), "x")
    d = open_dialog(win, qtbot)
    d.rows[1].delete_action.trigger()
    assert "ana ekranda" in shown[0] and win.history.get(a.id)


def test_missing_images_disable_buttons(filled, qtbot):
    win, a, _ = filled
    win.history.image_paths(a)[0].unlink()
    d = open_dialog(win, qtbot)
    row = d.rows[1]
    assert not row.share_now_button.isEnabled() and not row.edit_button.isEnabled()
    assert not row.missing_label.isHidden()


def test_buttons_disabled_while_busy(filled, qtbot):
    win, _, _ = filled
    d = open_dialog(win, qtbot)
    win._set_busy(True)
    assert not d.rows[0].share_now_button.isEnabled()
    assert d.rows[0].share_now_button.toolTip() == "Bir paylaşım sürüyor"
    win._set_busy(False)
    assert d.rows[0].share_now_button.isEnabled()


def test_search_filters_rows(filled, qtbot):
    win, a, _ = filled
    d = open_dialog(win, qtbot)
    d.search_edit.setText("YAZ")
    assert [r.entry.id for r in d.rows] == [a.id]


def test_new_share_appears_in_open_dialog(win, qtbot, images):
    d = open_dialog(win, qtbot)
    win.add_images(images(1))
    with qtbot.waitSignal(win.history_saved, timeout=5000):
        win._share()
    assert len(d.rows) == 1


def test_warning_shown(tmp_path, qtbot, win):
    root = tmp_path / "h"
    root.mkdir()
    (root / "index.json").write_text("{bozuk", encoding="utf-8")
    d = HistoryDialog(HistoryStore(root), win)
    qtbot.addWidget(d)
    assert not d.warning_label.isHidden() and "okunamadı" in d.warning_label.text()


def test_relative_time():
    now = datetime(2026, 12, 20, 14, 0).astimezone()
    assert relative_time((now - timedelta(seconds=30)).isoformat(), now) == "az önce"
    assert relative_time((now - timedelta(minutes=5)).isoformat(), now) == "5 dakika önce"
    assert relative_time((now - timedelta(hours=3)).isoformat(), now) == "3 saat önce"
    assert relative_time((now - timedelta(days=1)).isoformat(), now) == "dün"
    assert relative_time((now - timedelta(days=5)).isoformat(), now) == "5 gün önce"


def test_date_line_turkish_month():
    assert hd.date_line("2026-08-03T09:05:00+03:00").startswith("3 Ağu 2026 · 09:05")


def test_delete_blocked_while_entry_is_being_shared(filled, qtbot, monkeypatch):
    import threading
    from conftest import FakeClient
    win, a, _ = filled
    gate = threading.Event()
    win.client_factory = lambda cfg: FakeClient(gate=gate)
    monkeypatch.setattr(cp, "confirm_delete", lambda parent, what: pytest.fail("sormamalı"))
    shown = []
    monkeypatch.setattr(hd, "inform", lambda parent, text: shown.append(text))
    assert win.start_share(win.history.image_paths(a), a.caption, from_main=False)
    d = open_dialog(win, qtbot)
    d.rows[1].delete_action.trigger()
    assert shown and win.history.get(a.id)
    gate.set()
    qtbot.waitUntil(lambda: not win._busy, timeout=5000)
    win.wait_for_background()
    assert len(win.history.list()) == 3


def test_paths_in_use_covers_pending_record(win, images):
    p = images(1)
    win._sharing = (p, "", False)
    assert set(map(str, win.paths_in_use())) >= {str(p[0])}


def test_history_warning_in_status(tmp_path, qtbot):
    from instapaylas.config import Config
    from instapaylas.ui.main_window import MainWindow
    (tmp_path / "history").mkdir()
    (tmp_path / "history" / "index.json").write_text("{bozuk", encoding="utf-8")
    (tmp_path / "captions.json").write_text("[bozuk", encoding="utf-8")
    w = MainWindow(Config(api_key="K"))
    qtbot.addWidget(w)
    assert "index.json" in w.status_label.text() and "captions.json" in w.status_label.text()
