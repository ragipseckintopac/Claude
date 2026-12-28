"""Saatin yanındaki simge, bildirimler ve pencere kapatılınca ne olacağı."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QDialog, QMenu, QMessageBox, QSystemTrayIcon

from ...storage import data_dir, read_json, write_json
from ...ui.widgets import svg_pixmap
from .store import FAILED, MISSED, UNSURE, WAITING, Plan, PlanStore

HINT = ("Planların için program saatin yanında çalışmaya devam ediyor. "
        "Tamamen kapatmak için simgeye sağ tıklayıp Çıkış de.")
SENDING_TEXT = "Planlı gönderi paylaşılıyor. Bitince kapatabilirsin."
TITLES = {MISSED: "Saati kaçtı", FAILED: "Paylaşılamadı", UNSURE: "Instagram'da kontrol et"}


def ask_quit(parent, count: int) -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle("Çıkış")
    box.setText(f"{count} planın var. Program kapalıyken paylaşılmaz.\n\n"
                "Saatinden önce yeniden açarsan paylaşılır. Saati kaçarsa sana sorulur.")
    yes = box.addButton("Yine de kapat", QMessageBox.DestructiveRole)
    no = box.addButton("Vazgeç", QMessageBox.RejectRole)
    box.setDefaultButton(no)
    box.setEscapeButton(no)
    box.exec()
    accepted = box.clickedButton() is yes
    box.deleteLater()
    return accepted


def tray_icon() -> QIcon:
    size = 64
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#4F6BED"))  # görev çubuğu açık da koyu da olabilir: tema rengi değil
    painter.drawRoundedRect(2, 2, 60, 60, 16, 16)
    painter.drawPixmap(14, 14, 36, 36, svg_pixmap("send", 36, "#FFFFFF"))
    painter.end()
    return QIcon(pixmap)


def _short(plan: Plan) -> str:
    line = " ".join(plan.caption.split())
    return (line[:60] + "…" if len(line) > 60 else line) or "Açıklamasız gönderi"


class TrayController(QObject):
    """Pencerenin olay süzgeci stüdyonunkinden sonra kurulur, bu yüzden kapanışı önce o görür."""

    def __init__(self, window, store: PlanStore, runner, open_plans, tray=None) -> None:
        super().__init__(window)
        self.window_, self.store, self.runner, self._open_plans = window, store, runner, open_plans
        if tray is None and QSystemTrayIcon.isSystemTrayAvailable():
            tray = QSystemTrayIcon(self)
        self.tray = tray
        self._quitting = self._leaving = self._session = False
        self._quit_default = True
        self._click = open_plans
        self._more = 0
        self._batch = QTimer(self)
        self._batch.setSingleShot(True)
        self._batch.setInterval(200)
        self._batch.timeout.connect(self._rest)
        if tray is not None:
            self._menu = QMenu()
            self._menu.addAction("Aç").triggered.connect(self.show_window)
            self._menu.addAction("Planlananlar").triggered.connect(self._plans)
            self._menu.addSeparator()
            self._menu.addAction("Çıkış").triggered.connect(self.quit)
            tray.setIcon(tray_icon())
            tray.setContextMenu(self._menu)
            tray.activated.connect(self._activated)
            tray.messageClicked.connect(self._clicked)
            tray.show()
        runner.changed.connect(self._update_tip)
        runner.shared.connect(self._shared)
        runner.problem.connect(self._problem)
        self._update_tip()
        window.installEventFilter(self)
        QApplication.instance().commitDataRequest.connect(self.session_ending)

    @property
    def available(self) -> bool:
        return self.tray is not None

    def uninstall(self) -> None:
        self.window_.removeEventFilter(self)
        self._teardown()

    def _teardown(self) -> None:
        self.runner.stop()
        if self.tray is not None:
            self.tray.hide()
        QApplication.setQuitOnLastWindowClosed(self._quit_default)

    def waiting(self) -> int:
        return sum(p.state == WAITING for p in self.store.list()) if self.runner.enabled else 0

    @property
    def quiet_close(self) -> bool:
        """Bu kapanışta soru sorulmaz: ya bilgisayar kapanıyor ya da pencere yalnızca gizlenecek."""
        return self._session or bool(self.available and not self._quitting and self.waiting())

    def _update_tip(self) -> None:
        if self.tray is not None:
            count = self.waiting()
            self.tray.setToolTip(f"Instagram Paylaş · {count} plan bekliyor" if count
                                 else "Instagram Paylaş")

    # --- pencere ---
    def show_window(self, *_) -> None:
        w = self.window_
        QApplication.setQuitOnLastWindowClosed(self._quit_default)
        w.setWindowState(w.windowState() & ~Qt.WindowMinimized)
        w.show()
        w.raise_()
        w.activateWindow()

    def _hide(self) -> None:
        QApplication.setQuitOnLastWindowClosed(False)  # pencere gizli, planlar çalışıyor
        for dialog in self.window_.findChildren(QDialog):
            dialog.hide()
        self.window_.hide()
        path = data_dir() / "prefs.json"
        prefs, _ = read_json(path, {})
        if not prefs.get("tray_hint"):
            self.notify("Program çalışıyor", HINT, self.show_window)
            prefs["tray_hint"] = True
            try:
                write_json(path, prefs)
            except OSError:
                pass

    def _refuse(self) -> None:
        self.show_window()
        self.window_.status_label.setText(SENDING_TEXT)

    def quit(self, *_) -> None:
        if self.runner.sending:
            self._refuse()
            return
        count = self.waiting()
        if count and not ask_quit(self.window_ if self.window_.isVisible() else None, count):
            return
        if self.runner.sending:  # soru açıkken bir planın saati gelmiş olabilir
            self._refuse()
            return
        if self.window_.isHidden():
            self.window_.show()  # gizli pencere kapanış olayını almayabilir; taslak o olayda yazılır
        self._quitting = True
        closed = self.window_.close()
        self._quitting = False
        if closed:
            QApplication.quit()

    def session_ending(self, *_) -> None:
        """Bilgisayar kapanıyor: program engel olmaz. Kapatma iptal edilirse bir dakika sonra unutulur."""
        self._session = True
        QTimer.singleShot(60000, self._session_over)

    def _session_over(self) -> None:
        self._session = False

    def eventFilter(self, obj, event) -> bool:
        if obj is not self.window_:
            return False
        if event.type() == QEvent.Close:
            self._leaving = False
            if not self._session:
                if self.runner.sending:
                    event.ignore()
                    self._refuse()
                    return True
                if self.window_._busy:
                    return False  # elle paylaşım: ana pencere eskisi gibi reddeder ve sebebini söyler
                page = getattr(self.window_, "studio_page", None)
                if page is not None and not page.may_close():
                    event.ignore()
                    return True
                count = self.waiting()
                if count and not self._quitting:
                    if self.available:
                        event.ignore()
                        self._hide()
                        return True
                    if not ask_quit(self.window_, count) or self.runner.sending:
                        event.ignore()
                        return True
            self._leaving = True  # sonraki süzgeçler ya da pencere yine de reddedebilir
        elif event.type() == QEvent.Hide and self._leaving and not event.spontaneous():
            # Küçültme de Hide gönderir ama "spontaneous" olarak; o kapanış değildir.
            self._leaving = False
            self._teardown()
        return False

    # --- bildirimler ---
    def notify(self, title: str, text: str, click=None) -> None:
        if self.tray is not None:
            self._click = click or self._plans
            self.tray.showMessage(title, text, QSystemTrayIcon.Information, 10000)

    def _activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.show_window()

    def _clicked(self) -> None:
        self._click()

    def _plans(self, *_) -> None:
        self.show_window()
        self._open_plans()

    def _shared(self, plan: Plan) -> None:
        text = f"{plan.account_name}: {_short(plan)}"
        self.notify("Paylaşıldı", f"{text}\n{plan.error}" if plan.error else text, self.show_window)

    def _problem(self, plan: Plan) -> None:
        if self._batch.isActive():
            self._more += 1
            return
        self._batch.start()
        text = f"{plan.account_name}: {_short(plan)}"
        self.notify(TITLES.get(plan.state, "Planlananlar"), f"{text}\n{plan.error}" if plan.error else text)

    def _rest(self) -> None:
        count, self._more = self._more, 0
        if count:
            self.notify("Planlananlar", f"{count} plan daha ilgini bekliyor.")
