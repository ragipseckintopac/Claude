import itertools
from dataclasses import replace

import pytest
from PIL import Image, ImageChops

from instapaylas.addons.studio import edit as e
from instapaylas.addons.studio.edit import Crop, Recipe, Text


def photo(w=800, h=800):
    img = Image.linear_gradient("L").resize((w, h))
    return Image.merge("RGB", (img, img.transpose(Image.Transpose.ROTATE_180), Image.new("L", (w, h), 90)))


def differs(a, b):
    return ImageChops.difference(a, b).getbbox() is not None


def mean(img):
    px = img.convert("L").resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))
    return px


def test_neutral_recipe_keeps_pixels():
    img = photo()
    out = e.render(img, Recipe(), "feed")
    assert out.size == (800, 800) and not differs(img, out)


def test_ratios():
    img = photo(1200, 1600)
    assert e.render(img, Recipe(), "feed").size == (1200, 1200)
    w, h = e.render(img, Recipe(feed=Crop("4:5")), "feed").size
    assert abs(w / h - 0.8) < 0.002
    assert e.render(img, Recipe(feed=Crop("ozgun")), "feed").size == (1200, 1600)
    assert e.render(img, Recipe(), "story").size == (1080, 1920)
    assert e.render(photo(3000, 3000), Recipe(), "feed").size == (1440, 1440)
    assert e.render(img, Recipe(), "story", max_width=270).size == (270, 480)


@pytest.mark.parametrize("cx,cy,scale,ratio", list(itertools.product(
    (0, .5, 1), (0, .5, 1), (.2, 1), ("1:1", "4:5", "9:16", "ozgun"))))
def test_crop_box_stays_inside(cx, cy, scale, ratio):
    l, t, r, b = e.crop_box((1000, 700), Crop(ratio, cx, cy, scale))
    assert 0 <= l < r <= 1000 and 0 <= t < b <= 700
    want = {"1:1": 1, "4:5": .8, "9:16": 9 / 16, "ozgun": 1000 / 700}[ratio]
    assert abs((r - l) / (b - t) - want) < 0.03


def test_tiny_photo_does_not_crash():
    assert e.render(photo(1, 1), Recipe(style="film"), "feed").size == (1, 1)


def test_strength_zero_is_original():
    img = photo()
    for style in e.STYLES:
        assert not differs(img, e.grade(img, Recipe(style=style, strength=0)))


def test_black_white_has_no_colour():
    r, g, b = e.grade(photo(), Recipe(style="siyah_beyaz")).split()
    assert not differs(r, g) and not differs(g, b)


def test_light_and_contrast_direction():
    img = photo()
    assert mean(e.grade(img, Recipe(light=80))) > mean(img) > mean(e.grade(img, Recipe(light=20)))

    def spread(i):
        lo, hi = i.convert("L").getextrema()
        return hi - lo
    assert spread(e.grade(img, Recipe(contrast=90))) > spread(e.grade(img, Recipe(contrast=10)))
    assert differs(e.grade(img, Recipe(vivid=0)), img)


def test_every_style_changes_image():
    img = photo()
    results = [img] + [e.grade(img, Recipe(style=s)) for s in e.STYLES]
    assert len(e.STYLES) == 6
    for a, b in itertools.combinations(results, 2):
        assert differs(a, b)


def test_text_is_drawn_turkish_and_emoji_dropped():
    img = photo()
    plain = e.render(img, Recipe(), "feed")
    out = e.render(img, Recipe(feed_text=Text("YENİ SEZON ŞĞ")), "feed")
    assert differs(plain, out)
    assert not differs(plain, e.render(img, Recipe(feed_text=Text("✨😍❤️")), "feed"))
    assert e.printable("Yeni ✨ sezon 😍") == "Yeni sezon"
    # yazı yalnızca kendi hedefinde
    assert not differs(e.render(img, Recipe(), "story"),
                       e.render(img, Recipe(feed_text=Text("A")), "story"))


@pytest.mark.parametrize("text", ["uzun " * 40, "W" * 200, "satır\n" * 12])
@pytest.mark.parametrize("x,y", [(.5, .8), (0, 0), (1, 1)])
def test_long_text_stays_inside(text, x, y):
    img = Image.new("RGB", (500, 500), "black")
    out = e.render(img, Recipe(feed_text=Text(text, x, y, .2)), "feed")
    box = ImageChops.difference(img, out).getbbox()
    assert box[0] >= 5 and box[1] >= 5 and box[2] <= 495 and box[3] <= 495


def test_plate_is_drawn():
    img = photo()
    a = e.render(img, Recipe(feed_text=Text("İndirim")), "feed")
    assert differs(a, e.render(img, Recipe(feed_text=Text("İndirim", plate=True)), "feed"))


def test_rotation():
    img = photo(1200, 800)
    r = Recipe(turns=1, feed=Crop("ozgun"))
    assert e.render(img, r, "feed").size == (800, 1200)
    assert e.render(img, replace(r, turns=4), "feed").size == (1200, 800)


def test_exif_rotation(tmp_path):
    p = tmp_path / "a.jpg"
    exif = Image.Exif()
    exif[0x0112] = 6
    photo(400, 300).save(p, exif=exif)
    assert e.open_photo(p).size == (300, 400)
    small = e.open_photo(p, max_side=100)
    assert max(small.size) == 100 and small.height > small.width


def test_transparent_png_on_white(tmp_path):
    p = tmp_path / "a.png"
    Image.new("RGBA", (50, 50), (0, 0, 0, 0)).save(p)
    assert e.open_photo(p).getpixel((5, 5)) == (255, 255, 255)


def test_broken_file_raises_edit_error(tmp_path):
    p = tmp_path / "bozuk.jpg"
    p.write_bytes(b"degil")
    with pytest.raises(e.EditError, match="bozuk.jpg"):
        e.open_photo(p)
    with pytest.raises(e.EditError):
        e.open_photo(tmp_path / "yok.jpg")


def test_truncated_and_huge_files_raise_edit_error(tmp_path, monkeypatch):
    p = tmp_path / "yarim.jpg"
    photo(400, 400).save(p)
    p.write_bytes(p.read_bytes()[:3000])
    with pytest.raises(e.EditError):
        e.open_photo(p)
    q = tmp_path / "dev.png"
    photo(400, 400).save(q)
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)
    with pytest.raises(e.EditError):
        e.open_photo(q)


def test_recipe_roundtrip():
    r = Recipe(style="retro", strength=40, light=60, turns=3, feed=Crop("4:5", .3, .4, .5),
               story_text=Text("Merhaba", .2, .3, .1, "#000000", True))
    assert Recipe.from_dict(r.to_dict()) == r


@pytest.mark.parametrize("bad", [None, [], {"style": "olmayan", "feed": 5, "light": "x"},
                                 {"feed": {"ratio": "7:3", "scale": "a"}, "story_text": {"text": 4, "color": "kırmızı"}}])
def test_bad_dict_gives_defaults(bad):
    assert Recipe.from_dict(bad) == Recipe()


def test_out_of_range_values_are_clamped():
    r = Recipe.from_dict({"light": 900, "strength": -5, "feed": {"ratio": "1:1", "cx": 9, "scale": 0}})
    assert (r.light, r.strength, r.feed.cx, r.feed.scale) == (100, 0, 1, .2)


def test_save_jpeg_replaces_atomically(tmp_path):
    p = tmp_path / "x.jpg"
    e.save_jpeg(photo(), p)
    with Image.open(p) as im:
        assert im.format == "JPEG" and im.size == (800, 800)
    assert [f.name for f in tmp_path.iterdir()] == ["x.jpg"]


def test_long_unbroken_text_is_fast():
    import time
    img = Image.new("RGB", (600, 600), "black")
    start = time.perf_counter()
    e.render(img, Recipe(feed_text=Text("Wm" * 150, size=.2)), "feed")
    assert time.perf_counter() - start < 1.5
