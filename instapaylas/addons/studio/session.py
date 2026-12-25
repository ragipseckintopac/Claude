"""Tuvalde açık olan fotoğraf ve tarifi; geri alma ve küçük önizleme görselleri."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QImage

from ...images import _pad_to_ratio
from .edit import Crop, Recipe, Text, crop_box, grade, open_photo, render, turned

VIEW_SIDE = 900
PREVIEW_WIDTH = 460


def to_qimage(img) -> QImage:
    img = img.convert("RGB")
    return QImage(img.tobytes(), img.width, img.height, img.width * 3, QImage.Format_RGB888).copy()


class EditSession(QObject):
    changed = Signal()  # fotoğraf, tarif ya da hedef değişti
    opened = Signal()  # yeni fotoğraf açıldı

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.photo: Path | None = None
        self.recipe = Recipe()
        self.target = "feed"
        self.saved: Path | None = None  # gönderideki karşılığı
        self._saved_recipe: Recipe | None = None
        self._small = self._tiny = None
        self._base = self.recipe
        self._undo: list[Recipe] = []

    # --- fotoğraf ---
    def open(self, path: Path, recipe: Recipe | None = None, saved: Path | None = None) -> None:
        """Açılamazsa EditError fırlatır ve eldeki fotoğrafı bırakmaz."""
        small = open_photo(path, VIEW_SIDE)
        self._small, self._tiny, self.photo = small, None, Path(path)
        self.recipe = self._base = recipe or Recipe()
        self._undo = []
        self.saved = saved
        self._saved_recipe = self.recipe if saved else None
        self.opened.emit()
        self.changed.emit()

    def close(self) -> None:
        self._small = self.photo = self.saved = self._saved_recipe = None
        self.recipe = self._base = Recipe()
        self._undo = []
        self.opened.emit()
        self.changed.emit()

    @property
    def dirty(self) -> bool:
        """Ortada görünen, gönderideki hâlinden farklı (ya da gönderide hiç yok)."""
        return self.photo is not None and self.recipe != self._saved_recipe

    def mark_saved(self, path: Path | None, recipe: Recipe | None) -> None:
        self.saved, self._saved_recipe = path, recipe
        self.changed.emit()

    # --- değişiklik ---
    def set(self, **fields) -> None:
        if self.photo is None:
            return
        new = replace(self.recipe, **fields)
        if new != self.recipe:
            self.recipe = new
            self.changed.emit()

    def commit(self) -> None:
        """Buraya kadarki değişikliği tek bir geri alma adımı yapar."""
        if self.recipe != self._base:
            self._undo.append(self._base)
            self._base = self.recipe
            self.changed.emit()

    def can_undo(self) -> bool:
        return bool(self._undo) or self.recipe != self._base

    def undo(self) -> None:
        if self.recipe != self._base:
            self.recipe = self._base
        elif self._undo:
            self.recipe = self._base = self._undo.pop()
        else:
            return
        self.changed.emit()

    def reset(self) -> None:
        self.commit()
        self.set(**{f: getattr(Recipe(), f) for f in Recipe.__dataclass_fields__})
        self.commit()

    # --- hedefe göre kırpma ve yazı ---
    def set_target(self, target: str) -> None:
        if target != self.target:
            self.commit()
            self.target = target
            self.changed.emit()

    @property
    def crop(self) -> Crop:
        return self.recipe.story if self.target == "story" else self.recipe.feed

    def set_crop(self, crop: Crop) -> None:
        self.set(**{self.target: crop})

    def set_ratio(self, ratio: str) -> None:
        self.set_target("story" if ratio == "9:16" else "feed")
        if ratio != self.crop.ratio:
            self.set_crop(Crop(ratio, self.crop.cx, self.crop.cy, 1.0))
        self.commit()

    @property
    def text(self) -> Text:
        return self.recipe.story_text if self.target == "story" else self.recipe.feed_text

    def set_text(self, text: Text) -> None:
        self.set(**{f"{self.target}_text": text})

    # --- görseller ---
    def view(self, original: bool = False):
        """Tuvalde gösterilen tam fotoğraf (kırpılmamış, yazısız)."""
        img = turned(self._small, self.recipe.turns)
        return to_qimage(img if original else grade(img, self.recipe))

    def view_size(self) -> tuple[int, int]:
        w, h = self._small.size
        return (h, w) if self.recipe.turns % 2 else (w, h)

    def box(self) -> tuple[int, int, int, int]:
        return crop_box(self.view_size(), self.crop)

    def preview(self, target: str) -> QImage:
        img = render(self._small, self.recipe, target, PREVIEW_WIDTH)
        # Paylaşım çekirdeği dar ve geniş görsellere beyaz kenar ekler; önizleme de aynısını gösterir.
        return to_qimage(_pad_to_ratio(img) if target == "feed" else img)

    def preview_raw(self) -> QImage:
        """Tuvaldeki çerçevenin içi: etkin hedef, kenar eklenmeden."""
        return to_qimage(render(self._small, self.recipe, self.target, 640))

    def styled(self, style: str) -> QImage:
        if self._tiny is None:
            self._tiny = self._small.copy()
            self._tiny.thumbnail((240, 240))
        img = render(self._tiny, Recipe(style=style, strength=100 if style == "siyah_beyaz" else 75,
                                         turns=self.recipe.turns), "feed", 150)
        return to_qimage(img)
