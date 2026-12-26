"""Planla (gün ve saat) ve Planlananlar pencereleri."""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Callable

from PySide6.QtCore import QDate, QLocale, Qt, QTime, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices
from PySide6.QtWidgets import (
    QDateEdit, QDialog, QFrame, QHBoxLayout, QLabel, QMenu, QMessageBox, QPushButton, QScrollArea, QSizePolicy,
    QTimeEdit, QToolButton, QVBoxLayout, QWidget,
)

from ...ui.history_dialog import THUMB_H, THUMB_W, _caption_preview, _thumb
from ...ui.theme import COLORS, theme_notifier
from .store import FAILED, MISSED, SENDING, UNSURE, WAITING, Plan, PlanBusy, PlanStore

MONTHS = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim",
          "Kasım", "Aralık"]
DAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
STATE_TEXT = {WAITING: "Bekliyor", SENDING: "Paylaşılıyor…", MISSED: "Saati kaçtı",
              FAILED: "Paylaşılamadı", UNSURE: "Paylaşılmış olabilir"}
PAST = "Bu saat geçti. İleri bir saat seç."
NOT_SAVED = "Değişiklik kaydedilemedi. Disk dolu olabilir."
CHANGED = "Bu gönderi şu anda paylaşılıyor ya da durumu değişti; değişiklik yapılmadı."


def when_text(when: datetime, now: datetime) -> str:
    when, now = when.astimezone(), now.astimezone()
    days = (when.date() - now.date()).days
    near = {-1: "Dün", 0: "Bugün", 1: "Yarın"}.get(days)
    if near:
        return f"{near} {when:%H:%M}"
    year = f" {when.year}" if when.year != now.year else ""
    return f"{when.day} {MONTHS[when.month - 1]}{year} {DAYS[when.weekday()]} {when:%H:%M}"


def next_hour(now: datetime) -> datetime:
    """Bir sonraki tam saat; ona 5 dakikadan az kaldıysa ondan sonraki."""
    start = now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    return start if start - now >= timedelta(minutes=5) else start + timedelta(hours=1)


class PlanDialog(QDialog):
    def __init__(self, account: str, taken: Callable[[datetime], int], start: datetime | None,
                 now: Callable[[], datetime], parent=None, button: str = "Planla") -> None:
        super().__init__(parent)
        self.setWindowTitle("Planla")
        self.setMinimumWidth(420)
        self._account, self._taken, self._now = account, taken, now
        current = now().astimezone()
        if start is None or start <= current:
            start = next_hour(current)
        start = start.astimezone()

        title = QLabel("Ne zaman paylaşılsın?")
        title.setObjectName("brandTitle")
        turkish = QLocale(QLocale.Turkish, QLocale.Turkey)
        self.date_edit = QDateEdit(QDate(start.year, start.month, start.day))
        self.date_edit.setObjectName("planField")
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setLocale(turkish)
        self.date_edit.calendarWidget().setLocale(turkish)
        self.date_edit.setDisplayFormat("d MMMM yyyy")
        arrow = QLabel("▾")  # tıklama altındaki takvim düğmesine geçer
        arrow.setObjectName("muted")
        arrow.setAttribute(Qt.WA_TransparentForMouseEvents)
        inside = QHBoxLayout(self.date_edit)
        inside.setContentsMargins(0, 0, 10, 0)
        inside.addWidget(arrow, 0, Qt.AlignRight | Qt.AlignVCenter)
        self.date_edit.setMinimumDate(QDate(current.year, current.month, current.day))
        self.time_edit = QTimeEdit(QTime(start.hour, start.minute))
        self.time_edit.setObjectName("planField")
        self.time_edit.setDisplayFormat("HH:mm")
        self.time_edit.setWrapping(True)
        self.time_edit.setButtonSymbols(QTimeEdit.NoButtons)
        self.earlier_button, self.later_button = QToolButton(), QToolButton()
        clock = QWidget()
        steps = QHBoxLayout(clock)
        steps.setContentsMargins(0, 0, 0, 0)
        steps.setSpacing(6)
        steps.addWidget(self.time_edit, 1)
        for step, sign, tip, action in (
                (self.earlier_button, "−", "15 dakika önce", self._earlier),
                (self.later_button, "+", "15 dakika sonra", self._later)):
            step.setObjectName("iconButton")
            step.setText(sign)
            step.setToolTip(tip)
            step.setFixedSize(36, 36)
            step.setAutoRepeat(True)
            step.clicked.connect(action)
            steps.addWidget(step)
        fields = QHBoxLayout()
        fields.setSpacing(12)
        for name, field, stretch in (("Gün", self.date_edit, 2), ("Saat", clock, 1)):
            label = QLabel(name)
            label.setObjectName("muted")
            label.setBuddy(self.time_edit if field is clock else field)
            column = QVBoxLayout()
            column.setSpacing(4)
            column.addWidget(label)
            column.addWidget(field)
            fields.addLayout(column, stretch)

        self.summary = QLabel()
        self.summary.setObjectName("planSummary")
        self.summary.setTextFormat(Qt.PlainText)
        self.summary.setWordWrap(True)
        self.notice = QLabel("Bu saatte bir planın daha var, sırayla paylaşılır.")
        self.notice.setObjectName("muted")
        self.notice.setWordWrap(True)
        hint = QLabel("O saatte bilgisayar açık ve uyanık olmalı, program da çalışıyor olmalı.")
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        cancel = QPushButton("Vazgeç")
        cancel.setObjectName("ghostButton")
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        self.plan_button = QPushButton(button)
        self.plan_button.setObjectName("accentButton")
        self.plan_button.setDefault(True)
        self.plan_button.clicked.connect(self._accept)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(cancel)
        buttons.addWidget(self.plan_button)
        col = QVBoxLayout(self)
        col.setContentsMargins(24, 20, 24, 20)
        col.setSpacing(14)
        col.addWidget(title)
        col.addLayout(fields)
        for widget in (self.summary, self.notice, hint):
            col.addWidget(widget)
        col.addLayout(buttons)
        self.date_edit.dateChanged.connect(self._update)
        self.time_edit.timeChanged.connect(self._update)
        c = COLORS
        self.setStyleSheet(f"""
QDateEdit#planField, QTimeEdit#planField {{ background: {c['soft']}; color: {c['ink']};
    border: 1px solid {c['line']}; border-radius: 10px; padding: 8px 10px; font-size: 15px; }}
QDateEdit#planField::drop-down {{ border: none; width: 26px; }}
QDateEdit#planField:focus, QTimeEdit#planField:focus {{ border-color: {c['accent']}; }}
QLabel#planSummary {{ font-weight: 600; }}
""")
        self._update()

    def _earlier(self, *_) -> None:
        self.time_edit.setTime(self.time_edit.time().addSecs(-900))

    def _later(self, *_) -> None:
        self.time_edit.setTime(self.time_edit.time().addSecs(900))

    def value(self) -> datetime:
        day, hour = self.date_edit.date(), self.time_edit.time()
        # Yerel saat: yaz saati uygulanan yerde o günün kendi farkı kullanılır.
        return datetime(day.year(), day.month(), day.day(), hour.hour(), hour.minute()).astimezone()

    def _update(self, *_) -> bool:
        when, now = self.value(), self._now()
        ok = when > now
        self.plan_button.setEnabled(ok)
        self.summary.setText(f"{when_text(when, now)}, {self._account} hesabında" if ok else PAST)
        self.notice.setVisible(ok and self._taken(when) > 0)
        return ok

    def _accept(self) -> None:
        if self._update():  # pencere açıkken saat geçmiş olabilir
            self.accept()


def ask_time(parent, store: PlanStore, account: str, start: datetime | None, now,
             button: str = "Planla", skip: str = "") -> datetime | None:
    def taken(when: datetime) -> int:
        return sum(p.state == WAITING and p.id != skip and p.when == when for p in store.list())
    dialog = PlanDialog(account, taken, start, now, parent, button)
    accepted = dialog.exec() == QDialog.Accepted
    value = dialog.value()
    dialog.deleteLater()
    return value if accepted else None


def _ask(parent, title: str, text: str, yes: str) -> QMessageBox:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setTextFormat(Qt.PlainText)
    box.setText(text)
    box.yes_button = box.addButton(yes, QMessageBox.AcceptRole)
    no = box.addButton("Vazgeç", QMessageBox.RejectRole)
    box.setDefaultButton(no)
    box.setEscapeButton(no)
    return box


def _run(box: QMessageBox) -> bool:
    box.exec()
    accepted = box.clickedButton() is box.yes_button
    box.deleteLater()
    return accepted


def share_box(parent, plan: Plan) -> QMessageBox:
    return _ask(parent, "Şimdi paylaş",
                f"Bu gönderi şimdi {plan.account_name} hesabında paylaşılsın mı?", "Şimdi paylaş")


def confirm_share(parent, plan: Plan) -> bool:
    return _run(share_box(parent, plan))


def confirm_delete(parent, plan: Plan) -> bool:
    return _run(_ask(parent, "Planı sil", "Bu plan silinsin mi? Gönderi paylaşılmayacak.", "Sil"))


def _breakable(text: str) -> str:
    """Uzun bağlantı gibi boşluksuz parçalar satırı taşırmasın."""
    return re.sub(r"(\S{12})(?=\S)", "\\1\u200b", text)


class PlanRow(QFrame):
    def __init__(self, plan: Plan, store: PlanStore, dialog: "PlansDialog") -> None:
        super().__init__()
        self.setObjectName("historyCard")
        self.plan = plan
        paths = store.paths(plan)
        missing = not all(p.is_file() for p in paths)

        thumb = QLabel()
        thumb.setObjectName("planThumb")
        thumb.setFixedSize(THUMB_W, THUMB_H)
        pix = _thumb(paths[0], dpr=self.devicePixelRatioF()) if paths[0].is_file() else None
        if pix is not None:
            thumb.setPixmap(pix)
        else:
            thumb.setStyleSheet(f"QLabel#planThumb {{ background: {COLORS['soft']}; border-radius: 8px; }}")
        count = f" · {len(paths)} görsel" if len(paths) > 1 else ""
        when = QLabel(when_text(plan.when, dialog.now()))
        when.setObjectName("planWhen")
        when.setStyleSheet("QLabel#planWhen { font-size: 15px; font-weight: 600; }")
        when.setWordWrap(True)
        self.state_label = QLabel(f"{STATE_TEXT[plan.state]} · {plan.account_name}{count}")
        self.state_label.setObjectName("muted")
        self.caption_label = QLabel(_breakable(_caption_preview(plan.caption)))
        errors = [plan.error] if plan.error else []
        if missing:
            errors.append("Görselleri bulunamadı.")
        if plan.state == UNSURE:
            errors.append("Önce Instagram'da kontrol et.")
        self.error_label = QLabel(_breakable(" ".join(errors)))
        self.error_label.setObjectName("warning")
        self.error_label.setVisible(bool(errors))
        texts = QVBoxLayout()
        texts.setSpacing(4)
        texts.addWidget(when)
        for label in (self.state_label, self.caption_label, self.error_label):
            label.setTextFormat(Qt.PlainText)
            label.setWordWrap(True)
            policy = label.sizePolicy()  # metin düğmeleri dışarı itmesin; satır kırıp uzasın
            policy.setHorizontalPolicy(QSizePolicy.Ignored)
            label.setSizePolicy(policy)
            texts.addWidget(label)
        texts.addStretch(1)

        share = ("Şimdi paylaş", dialog.share_now, not missing)
        edit = ("Düzenle", dialog.edit, not missing)
        delete = ("Sil", dialog.delete, True)
        main, more = {
            WAITING: ([("Saati değiştir", dialog.reschedule, True), edit], [share, delete]),
            SENDING: ([], []),
            UNSURE: ([("Instagram'ı aç", dialog.open_instagram, True),
                      ("Paylaşılmış", dialog.was_shared, True),
                      ("Paylaşılmamış", dialog.was_not_shared, True)], []),
        }.get(plan.state, ([share, ("Yeni saat", dialog.reschedule, not missing)], [edit, delete]))
        self.buttons, self.menu_actions = [], []
        actions = QVBoxLayout()
        actions.setSpacing(8)
        for i, (text, action, enabled) in enumerate(main):
            button = QPushButton(text)
            button.setObjectName("accentButton" if i == 0 and plan.state != WAITING else "ghostButton")
            button.setCursor(Qt.PointingHandCursor)
            button.setAutoDefault(False)
            button.setEnabled(enabled)
            button.clicked.connect(lambda _=False, act=action: act(plan))
            actions.addWidget(button)
            self.buttons.append(button)
        actions.addStretch(1)
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 14, 14, 14)
        row.setSpacing(14)
        row.addWidget(thumb, 0, Qt.AlignTop)
        row.addLayout(texts, 1)
        row.addLayout(actions)
        if more:
            button = QToolButton()
            button.setObjectName("iconButton")
            button.setText("⋯")
            button.setToolTip("Diğer")
            button.setFixedSize(36, 36)
            button.setCursor(Qt.PointingHandCursor)
            button.setPopupMode(QToolButton.InstantPopup)
            menu = QMenu(button)
            for text, action, enabled in more:
                item = QAction(text, menu)
                item.setEnabled(enabled)
                item.triggered.connect(lambda _=False, act=action: act(plan))
                menu.addAction(item)
                self.menu_actions.append(item)
            button.setMenu(menu)
            row.addWidget(button, 0, Qt.AlignTop)


class PlansDialog(QDialog):
    edit_requested = Signal(str)

    def __init__(self, store: PlanStore, runner, now: Callable[[], datetime], parent=None) -> None:
        super().__init__(parent)
        self.store, self.runner, self.now = store, runner, now
        self.setWindowTitle("Planlananlar")
        self.setMinimumWidth(560)
        self.resize(720, 600)
        self.rows: list[PlanRow] = []
        title = QLabel("Planlananlar")
        title.setObjectName("brandTitle")
        self.message = QLabel()
        self.message.setObjectName("warning")
        self.message.setTextFormat(Qt.PlainText)
        self.message.setWordWrap(True)
        self.message.hide()
        self.attention_title = QLabel("İlgilenmen gerekenler")
        self.waiting_title = QLabel("Bekleyenler")
        for label in (self.attention_title, self.waiting_title):
            label.setObjectName("sectionLabel")
        self.empty_label = QLabel("Henüz plan yok. Stüdyoda gönderini hazırlayıp Planla'ya bas.")
        self.empty_label.setObjectName("muted")
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setWordWrap(True)
        self._attention, self._waiting = QVBoxLayout(), QVBoxLayout()
        holder = QWidget()
        col = QVBoxLayout(holder)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(12)
        for heading, rows in ((self.attention_title, self._attention), (self.waiting_title, self._waiting)):
            rows.setSpacing(12)
            col.addWidget(heading)
            col.addLayout(rows)
        col.addWidget(self.empty_label)
        col.addStretch(1)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setWidget(holder)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 20, 18, 16)
        outer.setSpacing(14)
        outer.addWidget(title)
        outer.addWidget(self.message)
        outer.addWidget(self.scroll, 1)
        runner.changed.connect(self.refresh)
        theme_notifier().changed.connect(self.refresh)
        self.refresh()

    def say(self, text: str) -> None:
        self.message.setText(text)
        self.message.setVisible(bool(text))

    def refresh(self, *_) -> None:
        for row in self.rows:
            row.hide()
            row.deleteLater()
        self.rows = []
        plans = self.store.list()
        for group, layout, heading in (
                ([p for p in plans if p.state in (MISSED, FAILED, UNSURE)], self._attention,
                 self.attention_title),
                ([p for p in plans if p.state in (WAITING, SENDING)], self._waiting, self.waiting_title)):
            heading.setVisible(bool(group))
            for plan in group:
                row = PlanRow(plan, self.store, self)
                layout.addWidget(row)
                self.rows.append(row)
        self.empty_label.setVisible(not plans)

    def _try(self, change) -> None:
        """Değişikliği uygular. Plan bu arada paylaşılmaya başladıysa ya da disk doluysa söyler."""
        self.say("")
        try:
            change()
        except PlanBusy:
            self.say(CHANGED)
        except OSError:
            self.say(NOT_SAVED)
        self.runner.changed.emit()

    # --- düğmeler ---
    def share_now(self, plan: Plan) -> None:
        self.say("")
        if not confirm_share(self, plan):
            return
        current = self.store.get(plan.id)
        if current is None or current.state != plan.state:
            self.say(CHANGED)
        elif not self.runner.share_now(plan.id) and self.store.get(plan.id) == current:
            self.say("Başka bir paylaşım sürüyor. Bitince yeniden dene.")

    def reschedule(self, plan: Plan) -> None:
        when = ask_time(self, self.store, plan.account_name, plan.when, self.now, "Kaydet", plan.id)
        if when is not None:
            self._try(lambda: self.store.reschedule(plan.id, when))

    def edit(self, plan: Plan) -> None:
        self.say("")
        self.edit_requested.emit(plan.id)

    def delete(self, plan: Plan) -> None:
        if confirm_delete(self, plan):
            self._try(lambda: self.store.remove(plan.id))

    def open_instagram(self, plan: Plan) -> None:
        name = plan.account_name.removeprefix("@") if plan.account_name.startswith("@") else ""
        QDesktopServices.openUrl(QUrl(f"https://www.instagram.com/{name}/" if name
                                      else "https://www.instagram.com/"))

    def was_shared(self, plan: Plan) -> None:
        self._answer(plan, lambda: self.store.complete(plan.id))

    def was_not_shared(self, plan: Plan) -> None:
        self._answer(plan, lambda: self.store.finish(
            plan.id, FAILED, "Instagram'da olmadığını sen kontrol ettin."))

    def _answer(self, plan: Plan, change) -> None:
        def checked():
            current = self.store.get(plan.id)
            if current is None or current.state != UNSURE:
                raise PlanBusy(plan.id)
            change()
        self._try(checked)
