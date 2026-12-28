"""Tasarımların çizildiği tuval: yazıyı kutusuna sığdırır, logoyu ve ürünü yerleştirir.

Çizilen her şeyin gerçek sınırı ``boxes``'ta durur. Yazının rengi, arkasında gerçekten ne olduğuna
bakılarak seçilir.
"""
from __future__ import annotations

import unicodedata
from dataclasses import replace

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QImage, QPainter, QPainterPath, QTransform

from ...ui.imageutil import tr_upper
from ..studio.edit import printable
from .fonts import font
from .kit import Brand, contrast, luminance, to_hex

FEED, STORY = (1080, 1350), (1080, 1920)
MARGIN = 72
STORY_TOP, STORY_BOTTOM = 250, 340  # Instagram'ın düğmeleri burayı örter
REFERENCE = 200
STEP = {"display": 1.04, "body": 1.26}
LARGE = 72  # bu boydan büyük yazıda 3'lük karşıtlık yeterli sayılır (WCAG)


def plain(text: str) -> str:
    """Yazı tiplerinin çizebildiği hâl: emoji ve fazla boşluk yok."""
    return " ".join(printable(unicodedata.normalize("NFC", text)).split())


class DoesNotFit(Exception):
    """Yazı okunur boyda kutusuna sığmıyor."""


def to_qimage(img: Image.Image) -> QImage:
    img = img.convert("RGBA")
    data = img.tobytes()
    return QImage(data, img.width, img.height, 4 * img.width, QImage.Format.Format_RGBA8888).copy()


def to_pil(image: QImage) -> Image.Image:
    image = image.convertToFormat(QImage.Format.Format_RGB888)
    return Image.frombuffer("RGB", (image.width(), image.height()), bytes(image.constBits()), "raw", "RGB",
                            image.bytesPerLine(), 1).copy()


def readable(grounds, colors, need: float = 4.5) -> str:
    """Bütün zeminlerde okunan ilk renk; yoksa eldekilerle siyah ve beyazın en iyisi."""
    def worst(color: str) -> float:
        return min(contrast(color, g) for g in grounds)
    return next((c for c in colors if worst(c) >= need), None) or max(("#000000", "#ffffff"), key=worst)


def _cover(size, box: QRectF) -> tuple[float, float, float]:
    """Kutuyu dolduran ölçek ve sol üst köşe; yüksek fotoğrafta üst taraf korunur."""
    k = max(box.width() / size[0], box.height() / size[1])
    return (k, box.left() - (size[0] * k - box.width()) / 2, box.top() - (size[1] * k - box.height()) * 0.35)


class Canvas:
    def __init__(self, size, ground: str, background: Image.Image | None = None) -> None:
        self.size = size
        self.image = QImage(*size, QImage.Format.Format_RGB32)
        self.image.fill(QColor(ground))
        self.boxes: list[tuple[str, QRectF]] = []
        self.rect = QRectF(0, 0, *size)
        tall = size == STORY
        top, bottom = (STORY_TOP, STORY_BOTTOM) if tall else (MARGIN, MARGIN)
        self.safe = QRectF(MARGIN, top, size[0] - 2 * MARGIN, size[1] - top - bottom)
        if background is not None:
            path = QPainterPath()
            path.addRect(self.rect)
            self._picture(background, path)

    # --- şekil ---
    def fill(self, path: QPainterPath | QRectF, color: str, opacity: float = 1.0) -> None:
        if isinstance(path, QRectF):
            box, path = path, QPainterPath()
            path.addRect(box)
        shade = QColor(color)
        shade.setAlphaF(opacity)
        p = QPainter(self.image)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillPath(path, shade)
        p.end()

    def veil(self, boxes: list[QRectF], color: str) -> None:
        """Arka plan görselini hafifçe, yazıların altında ise neredeyse tümüyle örter; kenarı yumuşaktır."""
        small, soft = 8, 22
        size = tuple(n // small for n in self.size)
        mask = Image.new("L", size, 0)
        pen = ImageDraw.Draw(mask)
        for b in boxes:
            around = b.adjusted(-2.4 * soft, -2.4 * soft, 2.4 * soft, 2.4 * soft)
            pen.rounded_rectangle([v / small for v in around.getCoords()], 40 / small, fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(soft / small)).point(lambda a: 40 + a * 0.75)
        shade = Image.new("RGBA", size, color)
        shade.putalpha(mask)
        self._paste(shade, self.rect)

    def outline(self, path: QPainterPath, color: str, width: float) -> None:
        p = QPainter(self.image)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = p.pen()
        pen.setColor(QColor(color))
        pen.setWidthF(width)
        p.setPen(pen)
        p.drawPath(path)
        p.end()

    def _picture(self, img: Image.Image, path: QPainterPath) -> None:
        box = path.boundingRect()
        k, left, top = _cover(img.size, box)
        if k < 1:  # küçültmeyi Pillow yapar: Qt'ninki büyük fotoğrafta tırtık bırakıyor
            img = img.resize(tuple(max(1, round(n * k)) for n in img.size), Image.Resampling.LANCZOS)
            k, left, top = _cover(img.size, box)
        brush = QBrush(to_qimage(img))
        brush.setTransform(QTransform(k, 0, 0, k, left, top))
        p = QPainter(self.image)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        p.fillPath(path, brush)
        p.end()

    def grounds(self, box: QRectF) -> list[str]:
        """Kutunun arkasındaki en koyu ve en açık renk (uçtaki onda birler sayılmaz)."""
        area = box.toAlignedRect().intersected(self.image.rect())
        if area.isEmpty():
            return ["#ffffff"]
        small = self.image.copy(area).scaled(24, 24, Qt.AspectRatioMode.IgnoreAspectRatio,
                                             Qt.TransformationMode.SmoothTransformation)
        colors = sorted((to_hex(c) for c in np.asarray(to_pil(small)).reshape(-1, 3)), key=luminance)
        edge = len(colors) // 10
        return [colors[edge], colors[-1 - edge]]

    # --- yazı ---
    def shape(self, text: str, width: float, height: float, style: str, role: str, max_px: float,
              min_px: float = 30, align=Qt.AlignmentFlag.AlignCenter, lines: int = 2, upper: bool = False,
              spacing: float = 0) -> tuple[QPainterPath, float] | None:
        """Yazının sol üstü (0, 0) olan yolu ve boyu; yazılacak bir şey yoksa None."""
        words = plain(text).split()
        if not words:
            return None
        if upper:
            words = [tr_upper(w) for w in words]
        f = font(style, role, REFERENCE)
        if spacing:
            f.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 100 + spacing)
        paths, k = self._arrange(words, f, width, height, STEP[role] * REFERENCE, max_px / REFERENCE, lines)
        if k * REFERENCE < min_px:
            raise DoesNotFit(text)
        whole = QPainterPath()
        whole.setFillRule(Qt.FillRule.WindingFill)  # harf parçaları üst üste binince delik kalmasın
        widest = max(p.boundingRect().width() for p in paths)
        for i, path in enumerate(paths):
            r = path.boundingRect()
            free = widest - r.width()
            shift = 0 if align & Qt.AlignmentFlag.AlignLeft else free if align & Qt.AlignmentFlag.AlignRight \
                else free / 2
            whole.addPath(path.translated(shift - r.left(), i * STEP[role] * REFERENCE))
        whole = QTransform.fromScale(k, k).map(whole)
        return whole.translated(-whole.boundingRect().topLeft()), k * REFERENCE

    def write(self, path: QPainterPath, x: float, y: float, px: float, colors, name: str = "yazı") -> QRectF:
        path = path.translated(QPointF(x, y))
        r = path.boundingRect()
        self.fill(path, readable(self.grounds(r), colors, 3 if px >= LARGE else 4.5))
        self.boxes.append((name, r))
        return r

    def text(self, text: str, box: QRectF, style: str, role: str, colors, max_px: float, min_px: float = 30,
             align=Qt.AlignmentFlag.AlignCenter, lines: int = 2, upper: bool = False, spacing: float = 0,
             name: str = "yazı") -> QRectF:
        shaped = self.shape(text, box.width(), box.height(), style, role, max_px, min_px, align, lines, upper, spacing)
        if shaped is None:
            return QRectF()
        path, px = shaped
        r = path.boundingRect()
        x = box.left() if align & Qt.AlignmentFlag.AlignLeft else box.right() - r.width() \
            if align & Qt.AlignmentFlag.AlignRight else box.center().x() - r.width() / 2
        y = box.top() if align & Qt.AlignmentFlag.AlignTop else box.bottom() - r.height() \
            if align & Qt.AlignmentFlag.AlignBottom else box.center().y() - r.height() / 2
        return self.write(path, x, y, px, colors, name)

    @staticmethod
    def _arrange(words, f: QFont, width: float, room: float, step: float, biggest: float, lines: int):
        """Satırlara en büyük yazıyı veren bölünüş; eşitse az satır."""
        cache: dict[tuple[int, int], QPainterPath] = {}

        def path(a: int, b: int) -> QPainterPath:
            if (a, b) not in cache:
                cache[a, b] = QPainterPath()
                cache[a, b].addText(0, 0, f, " ".join(words[a:b]))
            return cache[a, b]

        def cuts(start: int, left: int):
            if left == 1:
                yield (len(words),)
                return
            for end in range(start + 1, len(words) - left + 2):
                for rest in cuts(end, left - 1):
                    yield (end, *rest)
        best, scale = [], 0.0
        for count in range(1, min(lines, len(words)) + 1):
            for ends in cuts(0, count):
                parts = [path(a, b) for a, b in zip((0, *ends), ends)]
                rects = [p.boundingRect() for p in parts]
                height = (count - 1) * step + rects[-1].bottom() - rects[0].top()
                k = min(width / max(1, max(r.width() for r in rects)), room / max(1, height), biggest)
                if k > scale * (1.12 if count > len(best) else 1.0) + 1e-9:
                    best, scale = parts, k
        return best, scale

    # --- logo ---
    def logo(self, brand: Brand, box: QRectF, align=Qt.AlignmentFlag.AlignCenter) -> QRectF:
        if brand.logo is None:
            return self.text(brand.name, box, brand.font, "display", [brand.dark, brand.light], box.height(),
                             min_px=16, align=align, lines=2, name="logo")
        try:
            img = brand.logo if isinstance(brand.logo, Image.Image) else Image.open(brand.logo)
            img = img.convert("RGBA")
        except (OSError, ValueError, SyntaxError):  # dosya silinmiş ya da bozulmuş: mağaza adı yazılır
            return self.logo(replace(brand, logo=None), box, align)
        # Renkler az sayıda kutuya toplanır; ince çizgi küçülünce soluklaşır ama yok sayılmaz.
        pixels = np.asarray(img.resize((128, 128))).reshape(-1, 4)
        own_ground = (pixels[:, 3] > 128).mean() > 0.97  # kendi zemini olan kare logo
        weights: dict[tuple, int] = {}
        for *color, alpha in pixels[pixels[:, 3] > 40].tolist():
            tone = tuple(v // 16 * 17 for v in color)
            weights[tone] = weights.get(tone, 0) + alpha
        total = sum(weights.values()) or 1

        def lost(grounds) -> float:
            """Zeminde kaybolan logo piksellerinin payı."""
            return sum(n for tone, n in weights.items()
                       if min(contrast(to_hex(tone), g) for g in grounds) < 1.7) / total
        plate, now = None, 0 if own_ground else lost(self.grounds(box))
        if now > 0.06:
            best = min((brand.light, brand.dark, "#ffffff", "#000000"), key=lambda c: round(lost([c]), 2))
            plate = best if lost([best]) < 0.7 * now else None
        pad = 0.12 * min(box.width(), box.height()) if plate else 0
        room = box.adjusted(pad, pad, -pad, -pad)
        k = min(room.width() / img.width, room.height() / img.height)
        w, h = max(1.0, img.width * k), max(1.0, img.height * k)
        x = room.left() if align & Qt.AlignmentFlag.AlignLeft else room.right() - w \
            if align & Qt.AlignmentFlag.AlignRight else room.center().x() - w / 2
        area = QRectF(x, room.center().y() - h / 2, w, h)
        outer = area.adjusted(-pad, -pad, pad, pad)
        if plate:
            shape = QPainterPath()
            shape.addRoundedRect(outer, pad, pad)
            self.fill(shape, plate)
        if k < 1:
            img = img.resize((max(1, round(w)), max(1, round(h))), Image.Resampling.LANCZOS)
        self._paste(img, area)
        self.boxes.append(("logo", outer))
        return outer

    def _paste(self, img: Image.Image, area: QRectF) -> None:
        p = QPainter(self.image)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(area, to_qimage(img))
        p.end()

    # --- ürün ---
    def photo(self, img: Image.Image, box: QRectF, cut: bool, shape: str = "kutu",
              name: str = "ürün") -> QRectF:
        """Kesilmiş ürünü zemine oturtur; kesilmemiş fotoğrafı çerçeveye doldurur."""
        if not cut:
            path = QPainterPath()
            if shape == "yuvarlak":
                path.addEllipse(box)
            elif shape == "kemer":
                r = min(box.width() / 2, box.height())
                path.moveTo(box.bottomLeft())
                path.lineTo(box.left(), box.top() + r)
                path.arcTo(QRectF(box.left(), box.top(), box.width(), 2 * r), 180, -180)
                path.lineTo(box.bottomRight())
                path.closeSubpath()
            else:
                path.addRoundedRect(box, 28, 28)
            self._picture(img, path)
            self.boxes.append((name, QRectF(box)))
            return QRectF(box)
        img = img.convert("RGBA")
        solid = img.getchannel("A").point(lambda a: 255 if a > 40 else 0).getbbox()
        if solid is None:
            return QRectF()
        img = img.crop(solid)
        k = min(box.width() / img.width, box.height() / img.height)
        w, h = max(1.0, img.width * k), max(1.0, img.height * k)
        area = QRectF(box.center().x() - w / 2, box.bottom() - h, w, h)
        img = img.resize((max(1, round(w)), max(1, round(h))), Image.Resampling.LANCZOS)
        self._shadow(img, area)
        self._paste(img, area)
        self.boxes.append((name, area))
        return area

    def _shadow(self, img: Image.Image, area: QRectF) -> None:
        spread, small = 40, 4
        alpha = img.getchannel("A").resize((max(1, img.width // small), max(1, img.height // small)))
        room = Image.new("L", (alpha.width + 2 * spread // small, alpha.height + 2 * spread // small))
        room.paste(alpha, (spread // small, spread // small))
        room = room.filter(ImageFilter.GaussianBlur(spread / small / 2.4)).point(lambda a: a * 0.28)
        shade = Image.merge("RGBA", (*(Image.new("L", room.size) for _ in range(3)), room))
        self._paste(shade, area.adjusted(-spread, -spread + 14, spread, spread + 14))


