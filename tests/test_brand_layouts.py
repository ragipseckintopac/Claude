"""Sekiz tasarım: hiçbir yazı taşmaz, üst üste binmez, okunur."""
import itertools

import numpy as np
import pytest
from PIL import Image, ImageDraw

from instapaylas.addons.brand import layouts
from instapaylas.addons.brand.kit import Brand, BrandStore, contrast
from instapaylas.addons.brand.layouts import LOGO_PLACES, TEXT_ONLY, WITH_PRODUCT, Post, choices, draw
from instapaylas.addons.brand.message import Lines
from instapaylas.addons.brand.paint import DoesNotFit, to_pil

KEYS = [x.key for x in (*WITH_PRODUCT, *TEXT_ONLY)]
SECKIN = Brand("Seçkin Butik", "#43132f", "#fff7f4", "#e2472f", "zarif", "Sipariş için DM")
MAVI = Brand("Mavi Köşk", "#0d2b45", "#f2f7fb", "#3b8ea5", "guclu", "")
SHORT = dict(lines=Lines("Kışlıklarda", "%30", "indirim"), note="31 Ocak'a kadar", price="")
LONG = dict(lines=Lines("Mağazamızdaki bütün kışlık ürünlerde", "Büyük kış indirimi başladı",
                        "Şişli ve Göztepe şubelerimizde"), note="31 Ocak akşamına kadar geçerlidir", price="1.249,90 TL")


def product(w=400, h=600, cut=True):
    if not cut:
        return Image.linear_gradient("L").resize((w, h)).convert("RGB")
    img = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0))
    img.paste("#3355aa", (20, 20, 20 + w, 20 + h))
    return img


def post(key, cut=True, size=(400, 600), **over):
    has = key in [x.key for x in WITH_PRODUCT]
    return Post("indirim", **{**SHORT, "product": product(*size, cut) if has else None, "cut": cut, **over})


def named(canvas, *names):
    return [b for n, b in canvas.boxes if n in names]


def assert_tidy(key, canvas):
    for name, box in canvas.boxes:
        if name in ("yazı", "vurgu", "fiyat", "logo"):
            assert canvas.safe.adjusted(-1, -1, 1, 1).contains(box), (key, name, box)
    for (a, x), (b, y) in itertools.combinations(canvas.boxes, 2):
        both = x.adjusted(1, 1, -1, -1).intersected(y.adjusted(1, 1, -1, -1))
        if both.isEmpty():
            continue
        assert key == "rakam" and {a, b} == {"vurgu", "ürün"}, (key, a, b)
        big = named(canvas, "vurgu")[0]
        assert both.width() * both.height() <= 0.3 * big.width() * big.height()


@pytest.mark.parametrize("key", KEYS)
@pytest.mark.parametrize("kind", ["feed", "story"])
@pytest.mark.parametrize("style", ["zarif", "modern", "el", "guclu"])
@pytest.mark.parametrize("words", [SHORT, LONG])
def test_nothing_overlaps_or_leaves_safe_area(qapp, key, kind, style, words):
    brand = Brand("Seçkin Butik", "#43132f", "#fff7f4", "#e2472f", style, "Sipariş için DM: 0532 000 00 00")
    canvas = draw(key, brand, post(key, **words), kind)
    assert_tidy(key, canvas)
    texts = [x for x in (*vars(words["lines"]).values(), words["note"], words["price"], brand.line) if x]
    assert len(named(canvas, "yazı", "vurgu", "fiyat")) >= len(texts)


@pytest.mark.parametrize("key", [x.key for x in WITH_PRODUCT])
@pytest.mark.parametrize("size", [(100, 900), (900, 200), (500, 500)])
@pytest.mark.parametrize("cut", [True, False])
def test_any_product_shape(qapp, key, size, cut):
    for kind in ("feed", "story"):
        canvas = draw(key, SECKIN, post(key, cut, size), kind)
        assert_tidy(key, canvas)
        box = named(canvas, "ürün")[0]
        assert max(box.width(), box.height()) > 400


class Spy(layouts.Canvas):
    """Her yazının rengini ve çizilmeden önceki zeminini yazar."""
    seen: list = []

    def fill(self, path, color, opacity=1.0):
        if opacity == 1.0 and getattr(self, "writing", False):
            Spy.seen.append((color, self.grounds(path.boundingRect()), path.boundingRect().height()))
        super().fill(path, color, opacity)

    def veil(self, *args):
        Spy.seen = []  # arka plan varken ilk çizim yalnızca ölçmek için
        super().veil(*args)

    def write(self, *args, **kw):
        self.writing = True
        try:
            return super().write(*args, **kw)
        finally:
            self.writing = False


@pytest.mark.parametrize("key", KEYS)
@pytest.mark.parametrize("back", [None, "white", "black", "karisik"])
def test_text_is_readable(qapp, monkeypatch, key, back):
    monkeypatch.setattr(layouts, "Canvas", Spy)
    if back == "karisik":
        backdrop = Image.effect_noise((270, 480), 120).resize((1080, 1920)).convert("RGB")
    else:
        backdrop = back and Image.new("RGB", (1080, 1920), back)
    for brand, swap in itertools.product((SECKIN, MAVI), range(3)):
        Spy.seen = []
        draw(key, brand, post(key, backdrop=backdrop, swap=swap), "feed")
        assert Spy.seen
        for color, grounds, height in Spy.seen:
            need = 3 if height > 40 else 4.4
            assert min(contrast(color, g) for g in grounds) >= need, (swap, color, grounds)


@pytest.mark.parametrize("key", KEYS)
def test_empty_lines_leave_no_gap(qapp, key):
    full = draw(key, SECKIN, post(key), "feed")
    bare = draw(key, SECKIN, post(key, lines=Lines("", "%30", ""), note=""), "feed")
    assert_tidy(key, bare)
    names = lambda c: len(named(c, "yazı", "vurgu", "fiyat"))
    assert names(bare) == names(full) - 3
    assert named(bare, "vurgu")[0].height() >= named(full, "vurgu")[0].height() - 1


@pytest.mark.parametrize("key", KEYS)
def test_price_shown_once(qapp, key):
    without = draw(key, SECKIN, post(key, lines=Lines("", "Yeni", "")), "feed")
    with_price = draw(key, SECKIN, post(key, lines=Lines("", "Yeni", ""), price="749 ₺"), "feed")
    assert len(named(with_price, "yazı", "vurgu", "fiyat")) == len(named(without, "yazı", "vurgu", "fiyat")) + 1


@pytest.mark.parametrize("key", KEYS)
def test_every_logo_place(qapp, key):
    for place, kind in itertools.product(LOGO_PLACES, ("feed", "story")):
        canvas = draw(key, SECKIN, post(key, logo_place=place), kind)
        assert_tidy(key, canvas)
        x, y = named(canvas, "logo")[0].center().toTuple()
        w, h = canvas.size
        if place != "auto":
            assert (y < h / 2) == place.startswith("ust")
        if place == "ust_sol":
            assert x < w / 2 - 50
        if place == "ust_sag":
            assert x > w / 2 + 50


def pixels(canvas):
    return np.asarray(to_pil(canvas.image)).astype(int)


@pytest.mark.parametrize("key", KEYS)
def test_swaps_and_topics_differ(qapp, key):
    a, b, c = (pixels(draw(key, SECKIN, post(key, swap=i), "feed")) for i in range(3))
    assert min(np.abs(a - b).mean(), np.abs(b - c).mean(), np.abs(a - c).mean()) > 10


def test_drawing_is_repeatable(qapp):
    for key in KEYS:
        assert (pixels(draw(key, SECKIN, post(key), "feed")) == pixels(draw(key, SECKIN, post(key), "feed"))).all()


def test_four_choices_look_different_and_follow_product():
    assert len(choices(post("yazi"))) == len(choices(post("rakam"))) == 4
    assert choices(post("yazi")) != choices(post("rakam"))
    party = Post("ozel_gun", Lines("", "Mutlu yıllar", ""))
    assert choices(party)[0].key == "kutlama"


@pytest.mark.parametrize("key", KEYS)
def test_two_brands_look_different(qapp, key):
    logo = Image.new("RGBA", (300, 120), (0, 0, 0, 0))
    ImageDraw.Draw(logo).ellipse((0, 0, 299, 119), fill="#ff00ff")
    first = BrandStore().save("a", SECKIN, logo=logo)
    a, b = pixels(draw(key, first, post(key), "feed")), pixels(draw(key, MAVI, post(key), "feed"))
    assert np.abs(a - b).mean() > 10
    for color in ((0x43, 0x13, 0x2F), (0xE2, 0x47, 0x2F), (255, 0, 255)):
        assert (np.abs(a - color).max(axis=2) < 3).any()
        assert not (np.abs(b - color).max(axis=2) < 3).any()


@pytest.mark.parametrize("key", KEYS)
def test_impossible_text_is_told(qapp, key):
    with pytest.raises(DoesNotFit, match="Yazı sığmadı. Mesajı kısalt."):
        draw(key, SECKIN, post(key, lines=Lines("", "a" * 90, "")), "feed")


def test_no_shop_name_no_line(qapp):
    for key in KEYS:
        canvas = draw(key, Brand(""), post(key), "feed")
        assert_tidy(key, canvas)
        assert named(canvas, "logo") == []


def test_nothing_written_yet(qapp):
    for key in KEYS:
        draw(key, SECKIN, post(key, lines=Lines(), note=""), "feed")


@pytest.mark.parametrize("key", [x.key for x in WITH_PRODUCT])
@pytest.mark.parametrize("kind", ["feed", "story"])
def test_uncut_photo_is_not_cropped_much(qapp, key, kind):
    box = named(draw(key, SECKIN, post(key, False, (600, 800)), kind), "ürün")[0]
    shape = box.width() / box.height()
    assert 0.75 / 1.45 <= shape <= 0.75 * 1.45


def test_backdrop_stays_visible_and_logo_undimmed(qapp):
    red = Image.new("RGB", (1080, 1920), "#00ff00")
    for key in KEYS:
        data = pixels(draw(key, SECKIN, post(key, backdrop=red), "feed"))
        assert (data[:, :, 1] > data[:, :, 0] + 90).mean() > 0.12, key


# --- inceleme bulguları ---
@pytest.mark.parametrize("key", KEYS)
@pytest.mark.parametrize("cut", [True, False])
def test_emoji_only_is_like_nothing_written(qapp, key, cut):
    brand = Brand("Seçkin", line="🎉")
    odd = post(key, cut=cut, lines=Lines("🎉", "🎉🎉", " 💃 "), note="🎁", price="💸")
    none = post(key, cut=cut, lines=Lines("", "", ""), note="", price="")
    assert not odd.written()
    a, b = draw(key, brand, odd, "feed"), draw(key, Brand("Seçkin"), none, "feed")
    assert a.boxes == b.boxes and a.image == b.image


@pytest.mark.parametrize("key", KEYS)
def test_price_in_message_too_is_shown_once_and_fits(qapp, key):
    c = draw(key, Brand("Seçkin"), post(key, lines=Lines("Keten elbise", "749 ₺", ""), note="", price="749 ₺"), "feed")
    assert len(named(c, "vurgu")) == 1 and not named(c, "fiyat")


def test_same_text_in_two_lines_fits(qapp):
    draw("serit", Brand("Seçkin"), post("serit", lines=Lines("", "Yeni", ""), note="Yeni", price=""), "feed")


@pytest.mark.parametrize("kind", ["feed", "story"])
def test_uncut_photo_does_not_cover_the_big_text(qapp, kind):
    c = draw("rakam", Brand("Seçkin"), post("rakam", cut=False), kind)
    big, photo = named(c, "vurgu")[0], named(c, "ürün")[0]
    assert not big.intersects(photo)
