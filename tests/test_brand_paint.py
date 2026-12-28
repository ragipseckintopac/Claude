"""Yazı, logo ve ürünün tuvale yerleştirilmesi."""
import numpy as np
import pytest
from PIL import Image, ImageDraw
from PySide6.QtCore import QRectF, Qt

from instapaylas.addons.brand.kit import Brand, BrandStore, contrast
from instapaylas.addons.brand.paint import FEED, STORY, Canvas, DoesNotFit, readable, to_pil, to_qimage


def ink(canvas, ground=(255, 255, 255)):
    """Zeminden farklı piksellerin sınırı (sol, üst, sağ, alt)."""
    data = np.asarray(to_pil(canvas.image)).astype(int)
    ys, xs = np.nonzero(np.abs(data - ground).max(axis=2) > 12)
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def white(size=FEED):
    return Canvas(size, "#ffffff")


@pytest.mark.parametrize("style", ["zarif", "modern", "el", "guclu"])
@pytest.mark.parametrize("text", ["Kışlıklarda", "İĞÜŞ", "gğşçy", "%30", "Mutlu yıllar"])
@pytest.mark.parametrize("align", [Qt.AlignCenter, Qt.AlignLeft | Qt.AlignTop, Qt.AlignRight | Qt.AlignBottom])
def test_text_never_leaves_its_box(qapp, style, text, align):
    c = white()
    box = QRectF(200, 300, 500, 180)
    drawn = c.text(text, box, style, "display", ["#000000"], 400, align=align)
    left, top, right, bottom = ink(c)
    assert left >= 199 and top >= 299 and right <= 701 and bottom <= 481
    assert box.adjusted(-1, -1, 1, 1).contains(drawn)
    assert (left, top, right, bottom) == pytest.approx(
        (drawn.left(), drawn.top(), drawn.right(), drawn.bottom()), abs=2)


def test_text_uses_the_room_it_has(qapp):
    c = white()
    drawn = c.text("%30", QRectF(100, 100, 800, 400), "modern", "display", ["#000000"], 2000)
    assert drawn.width() > 790 or drawn.height() > 390


def test_long_text_wraps_then_shrinks(qapp):
    text = "Yeni sezon ürünlerimiz mağazamızda sizi bekliyor"
    box = QRectF(100, 100, 600, 200)
    one = white().text(text, box, "modern", "body", ["#000000"], 60, min_px=10, lines=1)
    three = white().text(text, box, "modern", "body", ["#000000"], 60, min_px=10, lines=3)
    assert three.height() > 2 * one.height()


def test_unfittable_text_is_refused(qapp):
    c = white()
    with pytest.raises(DoesNotFit):
        c.text("a" * 60, QRectF(0, 0, 300, 100), "modern", "display", ["#000000"], 100)
    assert c.boxes == []


def test_emoji_and_blank_text(qapp):
    c = white()
    assert c.text(" 🎉 ", QRectF(0, 0, 300, 100), "modern", "body", ["#000000"], 50).isEmpty()
    assert c.boxes == []


def test_decomposed_letters_keep_their_marks(qapp):
    a, b = white(), white()
    for canvas, text in ((a, "Kış"), (b, "Kıs\u0327")):
        canvas.text(text, QRectF(0, 0, 500, 200), "modern", "display", ["#000000"], 100)
    assert to_pil(a.image).tobytes() == to_pil(b.image).tobytes()


def test_turkish_capitals(qapp):
    a, b = white(), white()
    a.text("indirim ışık", QRectF(0, 0, 900, 200), "modern", "body", ["#000000"], 60, upper=True)
    b.text("İNDİRİM IŞIK", QRectF(0, 0, 900, 200), "modern", "body", ["#000000"], 60)
    assert to_pil(a.image).tobytes() == to_pil(b.image).tobytes()


def test_readable_color():
    assert readable(["#f5c9cf"], ["#ffffff", "#43132f"]) == "#43132f"
    assert readable(["#808080"], ["#909090"]) in ("#000000", "#ffffff")
    assert readable(["#ffffff"], ["#e2472f", "#000000"], need=3) == "#e2472f"


def test_text_color_follows_what_is_really_behind(qapp):
    dark = Image.new("RGB", FEED, "#101010")
    c = Canvas(FEED, "#ffffff", dark)
    c.text("Yeni", QRectF(100, 100, 800, 300), "modern", "display", ["#222222", "#ffffff"], 200)
    assert np.asarray(to_pil(c.image)).max() > 240


def test_story_safe_area():
    assert Canvas(STORY, "#ffffff").safe == QRectF(72, 250, 936, 1920 - 250 - 340)
    assert Canvas(FEED, "#ffffff").safe.top() < 100


# --- logo ---
def brand_with(ink_color, size=(300, 200)):
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse((0, 0, size[0] - 1, size[1] - 1), fill=ink_color)
    return BrandStore().save("a", Brand("Seçkin"), logo=img)


def pixel(canvas, x, y):
    return to_pil(canvas.image).getpixel((round(x), round(y)))


def test_logo_gets_plate_only_when_lost(qapp):
    brand = brand_with("#ffffff")
    light, dark = white(), Canvas(FEED, "#101010")
    for c in (light, dark):
        c.logo(brand, QRectF(100, 100, 300, 200))
    box = light.boxes[0][1]
    assert max(pixel(light, box.left() + box.width() / 2, box.top() + 4)) < 120  # koyu plaka
    left, *_ = ink(dark, (0x10, 0x10, 0x10))
    assert pixel(dark, 104, 104) == (0x10, 0x10, 0x10) and left >= 99


def test_logo_keeps_shape(qapp):
    c = white()
    c.logo(brand_with("#ff0000", (400, 100)), QRectF(100, 100, 300, 300))
    left, top, right, bottom = ink(c)
    assert (right - left) / (bottom - top) == pytest.approx(4, abs=0.1)
    assert c.boxes[0][0] == "logo"


def test_square_logo_with_own_ground_gets_no_plate(qapp):
    store = BrandStore()
    brand = store.save("a", Brand("x"), logo=Image.new("RGBA", (200, 200), "#ffffff"))
    c = white()
    c.logo(brand, QRectF(100, 100, 200, 200))
    assert np.asarray(to_pil(c.image)).min() == 255


def test_shop_name_replaces_missing_logo(qapp):
    c = white()
    c.logo(Brand("Mavi Köşk Butik"), QRectF(100, 100, 300, 80))
    assert c.boxes[0][0] == "logo"
    left, top, right, bottom = ink(c)
    assert left >= 99 and right <= 401 and bottom <= 181
    c = white()
    c.logo(Brand(""), QRectF(100, 100, 300, 80))
    assert c.boxes == []


# --- ürün ---
@pytest.mark.parametrize("size", [(100, 900), (900, 100), (500, 500)])
def test_cut_product_keeps_shape_and_stands_on_the_floor(qapp, size):
    c = white()
    product = Image.new("RGBA", (size[0] + 80, size[1] + 80), (0, 0, 0, 0))
    product.paste("#0000ff", (40, 40, 40 + size[0], 40 + size[1]))
    drawn = c.photo(product, QRectF(200, 200, 600, 700), cut=True)
    assert drawn.width() / drawn.height() == pytest.approx(size[0] / size[1], rel=0.03)
    assert drawn.bottom() == pytest.approx(900, abs=2) and drawn.center().x() == pytest.approx(500, abs=2)
    assert QRectF(199, 199, 602, 702).contains(drawn)
    assert pixel(c, drawn.center().x(), drawn.center().y()) == (0, 0, 255)


@pytest.mark.parametrize("shape", ["kemer", "kutu", "yuvarlak"])
def test_framed_photo_fills_its_frame(qapp, shape):
    c = white()
    box = QRectF(200, 200, 500, 700) if shape != "yuvarlak" else QRectF(200, 200, 500, 500)
    c.photo(Image.new("RGB", (800, 300), "#0000ff"), box, cut=False, shape=shape)
    assert ink(c) == pytest.approx((200, 200, 700, box.bottom()), abs=2)
    corner = pixel(c, 202, 202)
    assert corner == (255, 255, 255)
    assert pixel(c, 450, 500) == (0, 0, 255)


def test_image_round_trip(qapp):
    img = Image.linear_gradient("L").resize((37, 21)).convert("RGB")  # satır sonu dolgusu olan genişlik
    assert to_pil(to_qimage(img)).tobytes() == img.tobytes()


def test_overlapping_strokes_have_no_holes(qapp):
    """Jost'ta 4 ve 7 gibi harfler üst üste binen parçalardan oluşuyor."""
    c = white()
    path, _ = c.shape("749", 900, 500, "modern", "display", 400)
    assert path.fillRule() == Qt.WindingFill


# --- inceleme bulguları: açık zeminde kaybolan logolar ---
def contrast_seen(c, box, share):
    """Logonun kapladığı yerde, zeminden belirgin ayrışan piksellerin payı yeterli mi?"""
    data = np.asarray(to_pil(c.image).convert("L")).astype(int)
    part = data[int(box.top()):int(box.bottom()), int(box.left()):int(box.right())]
    return (part < 170).mean() > share


def test_thin_white_logo_gets_a_plate(qapp):
    img = Image.new("RGBA", (1000, 1000), (255, 255, 255, 0))
    ImageDraw.Draw(img).ellipse((100, 100, 900, 900), outline="white", width=10)
    c = Canvas(FEED, "#fff7f4")
    box = c.logo(Brand("x", logo=img), QRectF(100, 100, 330, 120))
    assert contrast_seen(c, box, .5)


def test_small_white_name_under_emblem_gets_a_plate(qapp):
    img = Image.new("RGBA", (600, 600), (255, 255, 255, 0))
    g = ImageDraw.Draw(img)
    g.ellipse((100, 20, 500, 420), fill="#c8102e")
    for x in range(100, 500, 60):
        g.rectangle((x, 470, x + 30, 530), fill="white")
    c = Canvas(FEED, "#fff7f4")
    c.logo(Brand("x", logo=img), QRectF(100, 100, 330, 120))
    below = np.asarray(to_pil(c.image).convert("L")).astype(int)[192:196, 230:300]
    assert below.max() - below.min() > 100


def test_visible_logo_gets_no_plate(qapp):
    img = Image.new("RGBA", (400, 400), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse((40, 40, 360, 360), fill="#43132f")
    c = Canvas(FEED, "#fff7f4")
    c.logo(Brand("x", logo=img), QRectF(100, 100, 330, 120))
    assert ink(c, (255, 247, 244))[3] <= 210
