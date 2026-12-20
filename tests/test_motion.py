from PySide6.QtWidgets import QLabel, QWidget

from instapaylas.ui import motion


def test_disabled_offscreen(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    assert motion.enabled() is False


def test_crossfade_disabled_runs_apply_immediately(qtbot, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    called = []
    w = QWidget()
    qtbot.addWidget(w)
    motion.crossfade(w, lambda: called.append(1))
    assert called == [1] and not w.findChildren(QLabel)


def test_fade_in_noop_offscreen(qtbot, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    w = QWidget()
    qtbot.addWidget(w)
    motion.fade_in(w)
    assert w.graphicsEffect() is None


def test_crossfade_enabled_cleans_up(qtbot, monkeypatch):
    monkeypatch.setattr(motion, "enabled", lambda: True)
    called = []
    w = QWidget()
    w.resize(80, 60)
    qtbot.addWidget(w)
    w.show()
    motion.crossfade(w, lambda: called.append(1), ms=20)
    assert called == [1]
    qtbot.waitUntil(lambda: not w.findChildren(QLabel), timeout=2000)


def test_fade_in_enabled_removes_effect(qtbot, monkeypatch):
    monkeypatch.setattr(motion, "enabled", lambda: True)
    w = QWidget()
    qtbot.addWidget(w)
    w.show()
    motion.fade_in(w, ms=20)
    qtbot.waitUntil(lambda: w.graphicsEffect() is None, timeout=2000)
