from datetime import datetime, timedelta

import pytest
from PySide6.QtCore import QEvent, QObject, Signal
from PySide6.QtWidgets import QApplication

from instapaylas.addons.planner import tray as mod
from instapaylas.addons.planner.runner import PlanRunner
from instapaylas.addons.planner.store import FAILED, MISSED, UNSURE, PlanStore

SOON = datetime.now().astimezone() + timedelta(hours=1)


class FakeTray(QObject):
    activated = Signal(object)
    messageClicked = Signal()

    def __init__(self):
        super().__init__()
        self.messages, self.visible = [], False

    def setContextMenu(self, menu):
        self.menu = menu

    def setToolTip(self, text):
        self.tip = text

    def setIcon(self, icon):
        self.icon = icon

    def show(self):
        self.visible = True

    def hide(self):
        self.visible = False

    def showMessage(self, title, text, *a):
        self.messages.append((title, text))


class LateListener(QObject):
    """Stüdyonun kapanış süzgeci yerine geçer."""

    def __init__(self, win):
        super().__init__(win)
        self.closes = 0
        win.installEventFilter(self)

    def eventFilter(self, obj, event):
        self.closes += event.type() == QEvent.Close
        return False


@pytest.fixture
def quits(monkeypatch):
    done = []
    monkeypatch.setattr(QApplication, "quit", lambda *a: done.append(1))
    return done


@pytest.fixture
def ctl(win, quits):
    win.late = LateListener(win)
    store = PlanStore()
    c = mod.TrayController(win, store, PlanRunner(win, store), lambda: win.opened.append(1), FakeTray())
    win.opened = []
    win.show()
    yield c
    c.runner.wait()
    c.uninstall()


def add(ctl, images, state=None):
    plan = ctl.store.add(images(1), "Yeni sezon", SOON, "p", "111", "@alfa")
    if state:
        ctl.store.finish(plan.id, state, "Bağlantı yok")
    return ctl.store.get(plan.id)


def ask(monkeypatch, answer):
    asked = []
    monkeypatch.setattr(mod, "ask_quit", lambda parent, n: asked.append(n) or answer)
    return asked


def test_close_hides_when_plans_wait(ctl, win, images, quits):
    add(ctl, images)
    assert win.close() is False and win.isHidden() and quits == []
    assert win.late.closes == 0 and not QApplication.quitOnLastWindowClosed()
    assert "Çıkış" in ctl.tray.messages[0][1]
    ctl.show_window()
    assert win.isVisible() and QApplication.quitOnLastWindowClosed()
    win.close()
    assert len(ctl.tray.messages) == 1


@pytest.mark.parametrize("state", [None, MISSED])
def test_close_quits_without_waiting_plans(ctl, win, images, state):
    if state:
        add(ctl, images, state)
    assert win.close() is True and win.late.closes == 1 and not ctl.tray.visible


def test_quit_asks_when_plans_wait(ctl, win, images, quits, monkeypatch):
    add(ctl, images)
    win.close()
    asked = ask(monkeypatch, False)
    ctl.quit()
    assert asked == [1] and quits == [] and ctl.tray.visible
    ask(monkeypatch, True)
    ctl.quit()
    assert quits == [1] and win.late.closes == 1 and not ctl.tray.visible


def test_quit_keeps_open_when_studio_refuses(ctl, win, images, quits, monkeypatch):
    class Refuse(QObject):
        def eventFilter(self, o, e):
            if e.type() == QEvent.Close:
                e.ignore()
                return True
            return False
    r = Refuse(win)
    win.removeEventFilter(ctl)
    win.installEventFilter(r)
    win.installEventFilter(ctl)
    ctl.quit()
    assert quits == [] and win.isVisible() and ctl.runner.enabled and ctl.tray.visible


@pytest.mark.parametrize("how", ["quit", "close"])
def test_refused_while_sending(ctl, win, quits, monkeypatch, how):
    monkeypatch.setattr(PlanRunner, "sending", property(lambda s: True))
    ctl.quit() if how == "quit" else win.close()
    assert quits == [] and win.isVisible() and "paylaşılıyor" in win.status_label.text()


def test_plan_added_while_question_is_open(ctl, win, images, quits, monkeypatch):
    add(ctl, images)

    def answer(parent, n):
        monkeypatch.setattr(PlanRunner, "sending", property(lambda s: True))
        return True
    monkeypatch.setattr(mod, "ask_quit", answer)
    ctl.quit()
    assert quits == [] and ctl.runner.enabled


@pytest.mark.parametrize("answer", [True, False])
def test_no_tray_asks_instead_of_hiding(win, images, monkeypatch, quits, answer):
    monkeypatch.setattr(mod.QSystemTrayIcon, "isSystemTrayAvailable", lambda: False)
    store = PlanStore()
    ctl = mod.TrayController(win, store, PlanRunner(win, store), lambda: None)
    assert not ctl.available
    win.show()
    assert store.add(images(1), "", SOON, "p", "1", "@a")
    asked = ask(monkeypatch, answer)
    assert win.close() is answer and asked == [1] and win.isVisible() is not answer
    ctl.notify("a", "b")
    ctl.uninstall()


def test_session_end_is_not_blocked(ctl, win, images, monkeypatch):
    add(ctl, images)
    asked = ask(monkeypatch, False)
    ctl.session_ending()
    assert win.close() is True and asked == []


def test_click_and_menu(ctl, win, images):
    add(ctl, images)
    win.close()
    ctl.tray.activated.emit(mod.QSystemTrayIcon.Trigger)
    assert win.isVisible()
    names = [a.text() for a in ctl.tray.menu.actions() if a.text()]
    assert names == ["Aç", "Planlananlar", "Çıkış"]
    ctl.tray.menu.actions()[1].trigger()
    assert win.opened == [1]


@pytest.mark.parametrize("state, title", [(MISSED, "Saati kaçtı"), (FAILED, "Paylaşılamadı"),
                                          (UNSURE, "Instagram'da kontrol et")])
def test_problem_notifications(ctl, images, state, title):
    ctl.runner.problem.emit(add(ctl, images, state))
    got_title, text = ctl.tray.messages[-1]
    assert got_title == title and "@alfa" in text
    ctl.tray.messageClicked.emit()
    assert ctl.window_.opened == [1]


def test_missed_together_are_one_message(ctl, images, qtbot):
    for _ in range(3):
        ctl.runner.problem.emit(add(ctl, images, MISSED))
    qtbot.wait(300)
    assert len(ctl.tray.messages) <= 2


def test_shared_notification(ctl, images):
    ctl.runner.shared.emit(add(ctl, images))
    assert ctl.tray.messages[-1][0] == "Paylaşıldı" and "Yeni sezon" in ctl.tray.messages[-1][1]


def test_tooltip_counts_plans(ctl, images):
    add(ctl, images)
    ctl.runner.changed.emit()
    assert "1 plan" in ctl.tray.tip


def test_minimise_after_refused_close_keeps_plans_running(ctl, win, qtbot):
    class Refuse(QObject):
        def eventFilter(self, o, e):
            if e.type() == QEvent.Close:
                e.ignore()
                return True
            return False
    refuse = Refuse(win)
    win.removeEventFilter(ctl)
    win.installEventFilter(refuse)
    win.installEventFilter(ctl)
    ctl.runner.start()
    assert win.close() is False
    win.showMinimized()
    # Windows küçültürken pencereye kendiliğinden (spontaneous) bir Hide olayı gönderir.
    hide = type("Hide", (), {"type": lambda s: QEvent.Hide, "spontaneous": lambda s: True})()
    ctl.eventFilter(win, hide)
    qtbot.wait(20)
    assert ctl.tray.visible and not ctl.runner._stopped


@pytest.mark.parametrize("plans", [0, 1])
def test_close_during_manual_share_is_refused_as_before(ctl, win, images, plans):
    if plans:
        add(ctl, images)
    win._set_busy(True)
    assert win.close() is False and win.isVisible()
    assert "Paylaşım sürüyor" in win.status_label.text() and not ctl._leaving
    win._set_busy(False)


def test_close_while_studio_prepares_a_share_is_refused(ctl, win, images):
    class Page:
        def may_close(self):
            return False
    win.studio_page = Page()
    add(ctl, images)
    assert win.close() is False and win.isVisible()


def test_quit_question_tells_when_it_will_be_shared(win, monkeypatch):
    texts = []
    monkeypatch.setattr(mod.QMessageBox, "exec", lambda self: texts.append(self.text()))
    mod.ask_quit(win, 2)
    assert "2 planın var" in texts[0] and "Saatinden önce yeniden açarsan" in texts[0]
