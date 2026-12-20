"""Yumuşak geçişler: açılırken solma ve tema değişiminde çapraz geçiş."""
from __future__ import annotations

import os
from typing import Callable

from PySide6.QtCore import QEasingCurve, QPropertyAnimation
from PySide6.QtWidgets import QApplication, QGraphicsOpacityEffect, QLabel, QWidget


def enabled() -> bool:
    if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        return False
    app = QApplication.instance()
    return not (app is not None and app.property("reduceMotion"))


def _animate(effect: QGraphicsOpacityEffect, start: float, end: float, ms: int, done) -> None:
    anim = QPropertyAnimation(effect, b"opacity", effect)
    anim.setDuration(ms)
    anim.setStartValue(start)
    anim.setEndValue(end)
    anim.setEasingCurve(QEasingCurve.OutCubic)
    anim.finished.connect(done)
    anim.start()


def fade_in(widget: QWidget, ms: int = 150) -> None:
    if not enabled():
        return
    effect = QGraphicsOpacityEffect(widget)
    effect.setOpacity(0.0)
    widget.setGraphicsEffect(effect)
    _animate(effect, 0.0, 1.0, ms, lambda: widget.setGraphicsEffect(None))


def crossfade(window: QWidget, apply: Callable[[], None], ms: int = 200) -> None:
    if not enabled() or not window.isVisible():
        apply()
        return
    overlay = QLabel(window)
    overlay.setPixmap(window.grab())
    overlay.setGeometry(window.rect())
    overlay.show()
    overlay.raise_()
    apply()
    effect = QGraphicsOpacityEffect(overlay)
    overlay.setGraphicsEffect(effect)
    _animate(effect, 1.0, 0.0, ms, overlay.deleteLater)
