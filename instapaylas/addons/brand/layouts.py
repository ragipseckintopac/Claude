"""Sekiz hazır tasarım. Dördü ürün fotoğraflı, dördü yalnız yazı.

Her tasarımda üstte ve altta marka için yer ayrılır, kalan orta alan yazı ve ürün arasında bölünür.
Boş bırakılan satırın yeri diğerlerine kalır.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, replace

from PIL import Image
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainterPath, QTransform

from .kit import Brand, rgb, to_hex
from .message import Lines
from .paint import FEED, STORY, Canvas, DoesNotFit, plain

LOGO_PLACES = {"auto": "Kendiliğinden", "ust_sol": "Üst sol", "ust_orta": "Üst orta", "ust_sag": "Üst sağ",
               "alt_orta": "Alt orta"}
LEFT, CENTER, RIGHT = Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignCenter, Qt.AlignmentFlag.AlignRight
GAP, HEAD = 30, 52  # satır arası; logo ile yazı arası
TOO_LONG = "Yazı sığmadı. Mesajı kısalt."


@dataclass(frozen=True)
class Post:
    topic: str
    lines: Lines
    note: str = ""
    price: str = ""
    product: Image.Image | None = None
    cut: bool = False  # ürün fonundan ayrılmış mı
    logo_place: str = "auto"
    swap: int = 0  # renklerin dağılımı: 0, 1, 2
    backdrop: Image.Image | None = None

    def tidy(self) -> "Post":
        """Çizilecek hâl: emoji yok, mesajdaki fiyat ikinci kez yazılmaz."""
        lines = Lines(plain(self.lines.top), plain(self.lines.big), plain(self.lines.bottom))
        price = plain(self.price)
        return replace(self, lines=lines, note=plain(self.note), price="" if price == lines.big else price)

    def written(self) -> bool:
        p = self.tidy()
        return any((p.lines.top, p.lines.big, p.lines.bottom, p.note, p.price))


@dataclass(frozen=True)
class Layout:
    key: str
    name: str


WITH_PRODUCT = (Layout("rakam", "Büyük yazı"), Layout("vitrin", "Vitrin"), Layout("dergi", "Dergi kapağı"),
                Layout("fiyat", "Etiket"))
TEXT_ONLY = (Layout("yazi", "Yalnız yazı"), Layout("cerceve", "Çerçeve"), Layout("serit", "İki renk"),
             Layout("kutlama", "Kutlama"))
_FIRST_COLORS = {"rakam": 0, "vitrin": 1, "dergi": 1, "fiyat": 2, "yazi": 0, "cerceve": 1, "serit": 0, "kutlama": 2}


def choices(post: Post) -> tuple[Layout, ...]:
    if post.product is not None:
        return WITH_PRODUCT
    return TEXT_ONLY[::-1] if post.topic == "ozel_gun" else TEXT_ONLY


def mix(a: str, b: str, share: float) -> str:
    return to_hex(x + (y - x) * share for x, y in zip(rgb(a), rgb(b)))


@dataclass(frozen=True)
class Item:
    text: str
    role: str
    max_px: float
    lines: int = 2
    upper: bool = False
    spacing: float = 0
    pop: bool = False
    name: str = "yazı"
    slot: str = ""  # hangi satır: üst, vurgu, alt, fiyat, not


class _Design:
    def __init__(self, key: str, brand: Brand, post: Post, kind: str) -> None:
        self.brand, self.post = brand, post
        self.tall = kind == "story"
        order = [(brand.dark, brand.light, brand.accent), (brand.light, brand.dark, brand.accent),
                 (brand.accent, brand.light, brand.dark)]
        self.ground, self.ink, self.pop = order[(_FIRST_COLORS[key] + post.swap) % 3]
        self.all = [brand.dark, brand.light]
        self.canvas = Canvas(STORY if self.tall else FEED, self.ground, post.backdrop)
        self.masthead = key == "dergi" and post.logo_place == "auto"

    # --- marka ---
    def frame(self, place: str, line=CENTER) -> QRectF:
        """Logoyu ve sabit satırı koyar; arada kalan alanı döndürür."""
        c, room, post = self.canvas, QRectF(self.canvas.safe), self.post
        place = place if post.logo_place == "auto" else post.logo_place
        if self.brand.line.strip():
            strip = QRectF(room.left(), room.bottom() - 44, room.width(), 44)
            c.text(self.brand.line, strip, "modern", "body", [self.ink, *self.all], 36, min_px=20, align=line,
                   lines=1)
            room.setBottom(strip.top() - GAP)
        if self.brand.logo is None and not self.brand.name.strip():
            return room
        height = 190 if self.masthead else 120
        width = room.width() if self.masthead else 330
        top = room.top() if place.startswith("ust") else room.bottom() - height
        side = LEFT if place.endswith("sol") else RIGHT if place.endswith("sag") else CENTER
        x = {LEFT: room.left(), CENTER: room.center().x() - width / 2, RIGHT: room.right() - width}[side]
        box = QRectF(x, top, width, height)
        brand = replace(self.brand, dark=self.ink, light=self.pop) if self.brand.logo is None else self.brand
        c.logo(brand, box, side)
        if place.startswith("ust"):
            room.setTop(box.bottom() + HEAD)
        else:
            room.setBottom(box.top() - HEAD)
        return room

    # --- yazı ---
    def items(self, big: float, price: bool = True) -> list[Item]:
        p = self.post
        return [i for i in (
            Item(p.lines.top, "body", 62, lines=3, slot="üst"),
            Item(p.lines.big, "display", big, lines=3, pop=True, name="vurgu", slot="vurgu"),
            Item(p.lines.bottom, "body", 62, lines=3, slot="alt"),
            Item(p.price if price else "", "display", 96, lines=1, name="fiyat", slot="fiyat"),
            Item(p.note, "body", 42, slot="not"),
        ) if i.text.strip()]

    def stack(self, box: QRectF, items: list[Item], align=CENTER, seat: float = 0.5, style: str = "") -> QRectF:
        """Satırları alt alta dizer: önce küçükler yerini alır, kalan yer vurgunun."""
        c, style = self.canvas, style or self.brand.font
        gap = GAP if len(items) < 4 else 22
        gaps = gap * max(0, len(items) - 1)
        share = (box.height() - gaps) * (0.55 if any(i.name == "vurgu" for i in items) else 1)
        small = sum(i.max_px for i in items if i.name != "vurgu") or 1
        shaped, left = {}, box.height() - gaps
        for item in sorted(items, key=lambda i: i.name == "vurgu"):
            room = left if item.name == "vurgu" else share * item.max_px / small
            face = "modern" if (style, item.name) == ("el", "fiyat") else style  # el yazısında rakam okunmuyor
            made = c.shape(item.text, box.width(), room, face, item.role, item.max_px, align=align,
                           lines=item.lines, upper=item.upper, spacing=item.spacing)
            if made is not None:
                shaped[item] = made
                left -= made[0].boundingRect().height()
        rows = [(i, *shaped[i]) for i in items if i in shaped]
        if not rows:
            return QRectF()
        tall = sum(path.boundingRect().height() for _, path, _ in rows) + gap * (len(rows) - 1)
        wide = max(path.boundingRect().width() for _, path, _ in rows)
        y = box.top() + (box.height() - tall) * seat
        x = {LEFT: box.left(), CENTER: box.center().x() - wide / 2, RIGHT: box.right() - wide}[align]
        area = QRectF(x, y, wide, tall)
        for item, path, px in rows:
            r = path.boundingRect()
            x = {LEFT: box.left(), CENTER: box.center().x() - r.width() / 2, RIGHT: box.right() - r.width()}[align]
            c.write(path, x, y, px, [self.pop, self.ink, *self.all] if item.pop else [self.ink, *self.all], item.name)
            y += r.height() + gap
        return area

    # --- süs ---
    def decorate(self, inset: float = 0) -> None:
        """Konuya göre küçük süsler; hiçbir yazının, logonun ya da ürünün üstüne gelmez."""
        c, rnd = self.canvas, random.Random(7)
        w, h = c.size
        busy = [b.adjusted(-26, -26, 26, 26) for _, b in c.boxes]
        many = {"ozel_gun": 150, "yeni_sezon": 26, "yeni_urun": 60}.get(self.post.topic, 0)
        colors = [self.pop, self.ink, mix(self.pop, self.ground, 0.45)]
        for _ in range(many):
            x, y, size = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(0.6, 1.5)
            color, turn = rnd.choice(colors), rnd.uniform(0, 360)
            edge = min(x, w - x) / w  # kenarlar dolu, orta seyrek
            if rnd.random() < 2.6 * edge:
                continue
            path = self._ornament(size, rnd)
            inside = c.rect.adjusted(inset, inset, -inset, -inset)
            area = path.boundingRect()
            reach = math.hypot(area.width(), area.height())
            place = QRectF(x - reach, y - reach, 2 * reach, 2 * reach)
            if (self.post.topic != "ozel_gun" or inset) and not inside.contains(place):
                continue
            if any(b.intersects(place) for b in busy):
                continue
            busy.append(QRectF(x - reach / 2, y - reach / 2, reach, reach))
            c.fill(QTransform().translate(x, y).rotate(turn).map(path), color, 0.9)

    def _ornament(self, size: float, rnd: random.Random) -> QPainterPath:
        path = QPainterPath()
        if self.post.topic == "ozel_gun":
            if rnd.random() < 0.5:
                path.addEllipse(QPointF(0, 0), 8 * size, 8 * size)
            else:
                path.addRoundedRect(QRectF(-14 * size, -4 * size, 28 * size, 8 * size), 3, 3)
        elif self.post.topic == "yeni_sezon":  # yaprak
            r = 44 * size
            path.moveTo(-r, 0)
            path.quadTo(0, -0.62 * r, r, 0)
            path.quadTo(0, 0.62 * r, -r, 0)
        else:  # dört köşeli ışıltı
            r = 26 * size
            path.moveTo(0, -r)
            for x, y in ((r, 0), (0, r), (-r, 0), (0, -r)):
                path.quadTo(0, 0, x, y)
        return path


# --- ürünlü tasarımlar ---
def _rakam(d: _Design) -> None:
    c, p = d.canvas, d.post
    room = d.frame("alt_orta")
    items = d.items(620)
    head = [i for i in items if i.slot in ("üst", "vurgu")]
    foot = [i for i in items if i not in head]
    if foot:
        low = d.stack(QRectF(room.left(), room.bottom() - room.height() * 0.24, room.width(), room.height() * 0.24),
                      foot, seat=1)
        room.setBottom(low.top() - GAP - 10)
    share = 0.46 if d.tall else 0.42
    high = d.stack(QRectF(room.left(), room.top(), room.width(), room.height() * share), head, seat=0)
    if high.isEmpty():
        top = room.top()
    else:
        big = next((b for n, b in c.boxes if n == "vurgu"), None)
        # Kesilmiş ürün rakamın önünde durur; çerçeveli fotoğraf yazıyı kapatmasın diye altından başlar.
        top = big.bottom() - 0.22 * big.height() if big is not None and p.cut else high.bottom() + GAP
    box = QRectF(room.left() + 60, top, room.width() - 120, room.bottom() - top)
    c.photo(p.product, box if p.cut else _framed(p.product, box), p.cut, "kemer")


def _framed(img: Image.Image, box: QRectF) -> QRectF:
    """Kesilmemiş fotoğrafın çerçevesi: kutunun ortasında, fotoğrafın oranına yakın; çoğu görünür kalır."""
    shape = max(0.4, min(2.2, img.width / img.height))
    w = min(box.width(), box.height() * shape * 1.25)
    h = min(box.height(), w / shape * 1.25)
    return QRectF(box.center().x() - w / 2, box.center().y() - h / 2, w, h)


def _arch(box: QRectF) -> QPainterPath:
    r = min(box.width() / 2, box.height())
    path = QPainterPath(box.bottomLeft())
    path.lineTo(box.left(), box.top() + r)
    path.arcTo(QRectF(box.left(), box.top(), box.width(), 2 * r), 180, -180)
    path.lineTo(box.bottomRight())
    path.closeSubpath()
    return path


def _vitrin(d: _Design) -> None:
    c, p = d.canvas, d.post
    room = d.frame("ust_orta" if d.tall else "ust_sag")
    items = d.items(300)
    if not items:
        window, words = QRectF(room), None
    elif d.tall:
        high = room.height() * (0.6 if len(items) < 4 else 0.5)
        window = QRectF(room.left() + 110, room.top(), room.width() - 220, high)
        words = QRectF(room.left(), window.bottom() + GAP, room.width(), room.bottom() - window.bottom() - GAP)
    else:
        if p.logo_place == "auto":  # kemer logonun yanından yukarı çıkar
            room.setTop(c.safe.top())
        window = QRectF(room.left(), room.top(), room.width() * 0.52, room.height())
        words = QRectF(window.right() + 48, room.top(), room.right() - window.right() - 48, room.height())
        logo = next((b for n, b in c.boxes if n == "logo"), None)
        if logo is not None and p.logo_place == "auto":
            words.setTop(logo.bottom() + 2 * GAP)
    if p.cut:
        # Kısa üründe kemer de kısalır; ürün boş bir kapının dibinde kalmasın.
        tall = (window.width() - 20) * p.product.height / p.product.width
        window.setTop(window.bottom() - max(window.height() * 0.7, min(window.height(), tall * 1.5)))
        c.fill(_arch(window), mix(d.ground, d.pop, 0.85))
        floor = 34 + max(0.0, (window.height() * 0.8 - tall) * 0.4)
        c.photo(p.product, window.adjusted(10, min(window.width() * 0.16, window.height() * 0.07), -10, -floor), True)
    else:
        c.photo(p.product, _framed(p.product, window), False, "kemer")
    if words is not None:
        d.stack(words, items, CENTER if d.tall else LEFT)


def _dergi(d: _Design) -> None:
    c, p = d.canvas, d.post
    room = d.frame("ust_orta")
    c.fill(QRectF(room.left(), room.top() - HEAD / 2 - 1, room.width(), 3), d.ink)
    items = d.items(230)
    if items:
        high = room.height() * (0.36 if len(items) < 4 else 0.5)
        band = QRectF(room.left(), room.bottom() - high, room.width(), high)
        left = [i for i in items if i.slot in ("üst", "vurgu")]
        right = [i for i in items if i not in left]
        if left and right:
            half = band.width() * 0.54
            tops = [d.stack(QRectF(band.left(), band.top(), half, band.height()), left, LEFT, 1),
                    d.stack(QRectF(band.left() + half + 40, band.top(), band.width() - half - 40, band.height()),
                            right, RIGHT, 1)]
        else:
            tops = [d.stack(band, items, CENTER, 1)]
        room.setBottom(min(t.top() for t in tops) - 2 * GAP)
        c.fill(QRectF(room.left(), room.bottom() + GAP - 1, room.width(), 3), d.ink)
    if p.cut:
        size = min(room.width(), room.height()) * 0.94
        disc = QPainterPath()
        disc.addEllipse(room.center(), size / 2, size / 2)
        c.fill(disc, mix(d.ground, d.pop, 0.8))
        c.photo(p.product, room.adjusted(40, 6, -40, -4), True)
    else:
        c.photo(p.product, _framed(p.product, room), False, "kutu")


def _fiyat(d: _Design) -> None:
    c, p = d.canvas, d.post
    room = d.frame("ust_sol", LEFT)
    items = d.items(210, price=False)
    if items:
        low = QRectF(room.left(), room.bottom() - room.height() * 0.36, room.width(), room.height() * 0.36)
        words = d.stack(low, items, LEFT, 1)
        room.setBottom(words.top() - GAP - 14)
    box = QRectF(room)
    if p.price.strip():
        size = 310
        box.setRight(room.right() - size + 20)
    card = QPainterPath()
    card.addRoundedRect(room, 28, 28)
    c.fill(card, mix(d.ground, d.ink, 0.22))
    inside = box.adjusted(26, 26, -26, -26)
    c.photo(p.product, inside if p.cut else _framed(p.product, inside), p.cut, "kutu")
    if p.price.strip():
        badge = QRectF(room.right() - size + 24, room.top() + 30, size, size)
        disc = QPainterPath()
        disc.addEllipse(badge)
        c.fill(disc, d.pop)
        c.text(p.price, QRectF(badge.left() + 34, badge.top() + 90, c.safe.right() - badge.left() - 58, size - 180),
               d.brand.font if d.brand.font != "el" else "modern", "display", [d.ink, *d.all], 120, lines=1)


# --- yalnız yazı ---
def _yazi(d: _Design) -> None:
    c = d.canvas
    w, h = c.size
    disc = QPainterPath()
    disc.addEllipse(QPointF(w * 0.86, h * (0.3 if d.tall else 0.2)), w * 0.44, w * 0.44)
    if d.post.backdrop is None:
        c.fill(disc, mix(d.ground, d.pop, 0.13))
    d.stack(d.frame("ust_sol", LEFT), d.items(560), LEFT, 0.55)
    d.decorate()


def _kutlama(d: _Design) -> None:
    room = d.frame("alt_orta").adjusted(50, 40, -50, -40)
    d.stack(room, d.items(330), CENTER, 0.5, style="el")
    d.post = replace(d.post, topic="ozel_gun")
    d.decorate()


def _cerceve(d: _Design) -> None:
    c = d.canvas
    outer = c.rect.adjusted(34, 34, -34, -34)
    for inset, width in ((0, 3), (14, 1.4)):
        path = QPainterPath()
        path.addRect(outer.adjusted(inset, inset, -inset, -inset))
        c.outline(path, d.pop, width)
    d.stack(d.frame("ust_orta").adjusted(30, 20, -30, -20), d.items(330))
    d.decorate(56)


def _serit(d: _Design) -> None:
    c = d.canvas
    room = d.frame("ust_sol", LEFT)
    items = d.items(480)
    foot = [i for i in items if i.slot in ("fiyat", "not")] or [i for i in items if i.slot == "alt"]
    head = [i for i in items if i not in foot]
    if not foot:
        d.stack(room, head, LEFT)
        return
    split = room.bottom() - max(170, room.height() * (0.2 if len(foot) < 2 else 0.28))
    d.stack(QRectF(room.left(), room.top(), room.width(), split - room.top() - GAP), head, LEFT, 0.55)
    ground, ink = d.pop, d.ground
    band = QRectF(0, split, c.size[0], room.bottom() + GAP / 2 - split)
    c.fill(band, ground)
    d.ground, d.ink = ground, ink
    d.stack(QRectF(room.left(), split + GAP, room.width(), band.bottom() - split - 2 * GAP), foot, LEFT)


_DRAW = {"rakam": _rakam, "vitrin": _vitrin, "dergi": _dergi, "fiyat": _fiyat, "yazi": _yazi, "kutlama": _kutlama,
         "cerceve": _cerceve, "serit": _serit}


def draw(key: str, brand: Brand, post: Post, kind: str) -> Canvas:
    post = post.tidy()
    brand = replace(brand, name=plain(brand.name), line=plain(brand.line))
    try:
        design = _Design(key, brand, post, kind)
        _DRAW[key](design)
        if post.backdrop is not None:
            # Yazıların yeri belli oldu: zemin önce onların altında yumuşakça örtülür, sonra yeniden çizilir.
            words = [box for name, box in design.canvas.boxes if name != "ürün"]
            design = _Design(key, brand, post, kind)
            design.canvas.veil(words, design.ground)
            _DRAW[key](design)
    except DoesNotFit:
        raise DoesNotFit(TOO_LONG) from None
    return design.canvas
