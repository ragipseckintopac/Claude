"""Marka kimliği: logo, renk önerisi, düz fonu saydamlaştırma ve hesap başına kayıt."""
import json

import pytest
from PIL import Image, ImageDraw

from instapaylas.addons.brand.kit import (
    Brand, BrandStore, contrast, open_logo, plain_background, suggest_colors,
)
from instapaylas.addons.studio.edit import EditError


def near(a, b, limit=48):
    rgb = [[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b)]
    return max(abs(x - y) for x, y in zip(*rgb)) <= limit


def logo(ink="#43132f", ground=None, size=400):
    """Halka: ortasındaki boşluğa kenardan ulaşılmaz."""
    img = Image.new("RGBA", (size, size), ground or (0, 0, 0, 0))
    k = size / 400
    ImageDraw.Draw(img).ellipse((60 * k, 60 * k, 340 * k, 340 * k), outline=ink, width=round(60 * k))
    return img


# --- renkler ---
def test_colors_come_from_logo():
    img = logo("#43132f")
    ImageDraw.Draw(img).rectangle((150, 150, 250, 250), fill="#e2472f")
    dark, light, accent = suggest_colors(img)
    assert near(dark, "#43132f") and near(accent, "#e2472f")
    assert contrast(dark, light) >= 7


@pytest.mark.parametrize("ink", ["#000000", "#ffffff", "#808080", "#f5c9cf", "#ffe600", "#1133ff"])
def test_any_single_color_logo_gives_usable_colors(ink):
    dark, light, accent = suggest_colors(logo(ink))
    assert contrast(dark, light) >= 7
    assert accent not in (dark, light)


def test_grey_logo_keeps_default_accent():
    assert suggest_colors(logo("#000000"))[2] == Brand("x").accent


def test_white_ground_is_not_a_brand_color():
    assert near(suggest_colors(logo("#1133ff", "#ffffff"))[2], "#1133ff", 90)


# --- fon ---
def test_plain_background():
    img = logo("#43132f", "#ffffff")
    out = plain_background(img)
    assert out.getpixel((2, 2))[3] == 0
    assert out.getpixel((30, 140)) == (0x43, 0x13, 0x2F, 255)
    assert out.getpixel((140, 140)) == (255, 255, 255, 255)  # harfin içi


def test_removed_ground_leaves_no_halo():
    big = logo("#43132f", "#ffffff", 1200).convert("RGB").resize((300, 300), Image.Resampling.LANCZOS)
    out = plain_background(big)
    over = Image.new("RGBA", out.size, "#101010")
    over.alpha_composite(out)
    outside = [over.getpixel((x, 150)) for x in range(0, 60)]
    assert max(max(p[:3]) for p in outside) < 120


def test_photo_or_transparent_logo_is_left_alone():
    photo = Image.linear_gradient("L").resize((300, 300)).convert("RGBA")
    assert plain_background(photo) is None
    assert plain_background(logo()) is None


def test_winding_ground_is_fully_removed():
    img = Image.new("RGB", (200, 200), "white")
    d = ImageDraw.Draw(img)
    for i in range(20, 180, 20):  # yılankavi yol
        d.line((0 if i % 40 else 20, i, 180 if i % 40 else 200, i), fill="black", width=4)
    out = plain_background(_padded(img))
    assert out.getpixel((100, 72))[3] == 0  # kenar boşluğu kırpılmış


def _padded(img):
    big = Image.new("RGB", (img.width + 20, img.height + 20), "white")
    big.paste(img, (10, 10))
    return big


# --- logo dosyası ---
def test_logo_edge_cases(tmp_path):
    for size in ((4000, 40), (8, 8)):
        Image.new("RGB", size, "red").save(tmp_path / "l.png")
        out = open_logo(tmp_path / "l.png")
        assert out.mode == "RGBA" and max(out.size) <= 1024 and min(out.size) >= 1
    Image.new("RGBA", (50, 50), (0, 0, 0, 0)).save(tmp_path / "bos.png")
    with pytest.raises(EditError, match="Logo boş görünüyor"):
        open_logo(tmp_path / "bos.png")
    (tmp_path / "yazi.png").write_text("x", encoding="utf-8")
    with pytest.raises(EditError, match="açılamadı"):
        open_logo(tmp_path / "yazi.png")


def test_transparent_margin_is_trimmed(tmp_path):
    logo().save(tmp_path / "l.png")
    assert open_logo(tmp_path / "l.png").size == pytest.approx((281, 281), abs=2)


def test_cmyk_jpeg_logo(tmp_path):
    Image.new("CMYK", (60, 60), (0, 255, 255, 0)).save(tmp_path / "l.jpg")
    assert open_logo(tmp_path / "l.jpg").getpixel((30, 30))[0] > 200


# --- kayıt ---
def test_each_account_has_own_brand():
    store = BrandStore()
    assert store.get("a") is None
    store.save("a", Brand("Seçkin Butik", "#111111", line="Sipariş için DM"), logo=logo("#ff0000"))
    store.save("b", Brand("Mavi Köşk", font="modern"))
    a, b = BrandStore().get("a"), BrandStore().get("b")
    assert (a.name, a.dark, a.line) == ("Seçkin Butik", "#111111", "Sipariş için DM")
    assert Image.open(a.logo).size == (400, 400)
    assert (b.name, b.font, b.logo) == ("Mavi Köşk", "modern", None)


def test_logo_kept_or_removed():
    store = BrandStore()
    store.save("a", Brand("x"), logo=logo())
    assert store.save("a", Brand("y")).logo.is_file()
    assert store.save("a", Brand("y"), keep_logo=False).logo is None
    assert store.get("a").logo is None


def test_delete_removes_logo():
    store = BrandStore()
    path = store.save("a", Brand("x"), logo=logo()).logo
    store.delete("a")
    assert not path.exists() and store.get("a") is None
    store.delete("a")


def test_profile_id_cannot_leave_folder(tmp_path):
    store = BrandStore()
    made = store.save("../../x", Brand("x"), logo=logo()).logo
    assert store.root in made.parents and ".." not in str(made)


def test_ids():
    store = BrandStore()
    store.save("a", Brand("x"))
    store.save("b", Brand("x"))
    assert store.ids() == {"a", "b"}


def test_broken_brand_file_is_ignored():
    store = BrandStore()
    store.save("a", Brand("x"), logo=logo())
    file = store.root / "a" / "brand.json"
    file.write_text(json.dumps({"name": 5, "dark": "kırmızı", "light": "#fff", "accent": "#12ab34",
                                "font": "yok", "line": None}), encoding="utf-8")
    b = store.get("a")
    assert (b.name, b.dark, b.light, b.accent, b.font, b.line) == (
        "", Brand("").dark, Brand("").light, "#12ab34", "zarif", "")
    (store.root / "a" / "logo.png").unlink()
    assert store.get("a").logo is None
    file.write_text("{bozuk", encoding="utf-8")
    assert store.get("a") is None


def test_ring_and_spiral_logos_open_quickly():
    import math
    import time
    img = Image.new("RGB", (1024, 1024), "white")
    g = ImageDraw.Draw(img)
    points = [(512 + (t / 9) * math.cos(t / 57), 512 + (t / 9) * math.sin(t / 57)) for t in range(0, 4300, 3)]
    g.line(points, fill="#43132f", width=6)
    for r in range(20, 480, 26):  # iç içe, birbirine açılan yaylar
        g.arc((512 - r, 512 - r, 512 + r, 512 + r), r, r + 330, fill="#43132f", width=5)
    begin = time.perf_counter()
    out = plain_background(img)
    assert time.perf_counter() - begin < 3
    assert out is not None and (out.getchannel("A").getextrema() == (0, 255))


def test_reached_matches_simple_flood():
    import numpy as np

    from instapaylas.addons.brand.kit import _reached
    free = np.random.default_rng(3).random((60, 47)) < .62
    seen, todo = np.zeros_like(free), [(y, x) for y in range(60) for x in range(47)
                                       if free[y, x] and (y in (0, 59) or x in (0, 46))]
    while todo:
        y, x = todo.pop()
        if 0 <= y < 60 and 0 <= x < 47 and free[y, x] and not seen[y, x]:
            seen[y, x] = True
            todo += [(y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)]
    assert (_reached(free) == seen).all()
    for flat in (np.ones((9, 9), bool), np.zeros((9, 9), bool)):
        assert (_reached(flat) == flat).all()
