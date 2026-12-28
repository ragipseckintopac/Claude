import hashlib

import numpy as np
import pytest
import requests
from PIL import Image, ImageDraw

from instapaylas.addons.ai import cutout
from instapaylas.addons.ai.cutout import AiCancelled, AiError, CutModel, place, studio_background
from instapaylas.addons.ai.scenes import RATIOS, SCENES, edit_prompt, empty_prompt

BY_KEY = {s.key: s for s in SCENES}
SIZE = (1080, 1350)


def product(size, box, color=(20, 20, 60)):
    img, mask = Image.new("RGB", size, "white"), Image.new("L", size, 0)
    ImageDraw.Draw(img).rectangle(box, fill=color)
    ImageDraw.Draw(mask).rectangle(box, fill=255)
    return img, mask


def drawn_box(img, color):
    """Rengi ürüne yakın piksellerin çevresi."""
    near = np.abs(np.asarray(img).astype(int) - color).max(axis=2) < 25
    ys, xs = np.nonzero(near)
    return xs.min(), ys.min(), xs.max(), ys.max()


def test_scenes():
    assert [s.key for s in SCENES] == ["krem", "beyaz", "pudra", "gri", "butik", "sokak", "doga", "sahil", "yilbasi"]
    assert all(s.backdrop for s in SCENES[:4]) and not any(s.backdrop for s in SCENES[4:])
    assert RATIOS == {"4:5": (1080, 1350), "1:1": (1080, 1080), "9:16": (1080, 1920)}


def test_edit_prompt_protects_product_and_adds_note():
    p = edit_prompt(BY_KEY["butik"], "  yanına çiçek koy ")
    for word in ("exactly", "color", "pattern", "face", "body", "no text"):
        assert word in p.lower()
    assert BY_KEY["butik"].prompt in p and p.endswith("yanına çiçek koy")
    assert edit_prompt(BY_KEY["butik"], "  ").endswith(".")
    assert "no people" in empty_prompt(BY_KEY["butik"]).lower()


def test_place_keeps_product_pixels():
    img, mask = product((1000, 1250), (300, 300, 700, 900))
    out = place(img, mask, Image.new("RGB", SIZE, (200, 180, 160)), SIZE)
    assert out.size == SIZE
    x0, y0, x1, y1 = drawn_box(out, (20, 20, 60))
    assert out.getpixel(((x0 + x1) // 2, (y0 + y1) // 2)) == (20, 20, 60)
    assert out.getpixel((2, 2)) == (200, 180, 160)


@pytest.mark.parametrize("size", [(3000, 300), (300, 3000)])
def test_place_fits_wide_and_tall(size):
    w, h = size
    img, mask = product(size, (w // 20, h // 20, w - w // 20, h - h // 20))
    out = place(img, mask, Image.new("RGB", SIZE, (200, 180, 160)), SIZE)
    x0, y0, x1, y1 = drawn_box(out, (20, 20, 60))
    assert y0 >= SIZE[1] * .04 - 2 and y1 < SIZE[1] * .97 and x0 > SIZE[0] * .03 and x1 < SIZE[0] * .97


def test_subject_cut_by_photo_edge_does_not_float():
    img, mask = product((1000, 1250), (300, 300, 700, 1249))
    out = place(img, mask, Image.new("RGB", SIZE, (200, 180, 160)), SIZE)
    assert drawn_box(out, (20, 20, 60))[3] >= SIZE[1] - 2
    assert out.getpixel((540, 1)) == (200, 180, 160)  # gölge öbür kenardan çıkmaz


def test_no_white_halo():
    img, mask = Image.new("RGB", (1200, 1200), "white"), Image.new("L", (1200, 1200), 0)
    ImageDraw.Draw(img).ellipse((300, 300, 900, 900), fill=(20, 20, 60))
    ImageDraw.Draw(mask).ellipse((297, 297, 903, 903), fill=255)  # maske biraz taşmış
    img, mask = img.resize((600, 600)), mask.resize((600, 600))
    out = place(img, mask, Image.new("RGB", SIZE, (40, 40, 40)), SIZE)
    assert np.asarray(out).max() < 200


@pytest.mark.parametrize("fill", [0, 255])
def test_empty_or_full_mask_is_told(fill):
    with pytest.raises(AiError, match="Ürün fotoğraftan ayrılamadı"):
        place(Image.new("RGB", (100, 100)), Image.new("L", (100, 100), fill), Image.new("RGB", SIZE), SIZE)


def test_studio_background_uses_scene_color():
    light, dark = (studio_background(BY_KEY[k], SIZE) for k in ("beyaz", "gri"))
    assert light.size == SIZE and np.asarray(light).mean() > np.asarray(dark).mean() + 30


# --- indirme ---
DATA = b"model" * 1000


class Resp:
    def __init__(self, chunks, status=200):
        self.chunks, self.status_code = chunks, status

    def iter_content(self, size):
        for c in self.chunks:
            if isinstance(c, Exception):
                raise c
            yield c

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass


@pytest.fixture
def small_model(monkeypatch):
    monkeypatch.setattr(cutout, "MODEL_SHA256", hashlib.sha256(DATA).hexdigest())
    monkeypatch.setattr(cutout, "MODEL_SIZE", len(DATA))


def model(tmp_path, *chunks, status=200):
    return CutModel(tmp_path, get=lambda url, **kw: Resp(chunks, status))


def files(tmp_path):
    return [p.name for p in tmp_path.rglob("*") if p.is_file()]


def test_download_verifies_hash(tmp_path, small_model):
    m, seen = model(tmp_path, DATA[:2000], DATA[2000:]), []
    assert not m.ready()
    m.download(lambda done, total: seen.append((done, total)), lambda: False)
    assert m.ready() and seen[-1] == (len(DATA), len(DATA))
    bad = model(tmp_path / "b", b"x" * len(DATA))
    with pytest.raises(AiError, match="bozuk"):
        bad.download(lambda *a: None, lambda: False)
    assert not bad.ready() and files(tmp_path / "b") == []


@pytest.mark.parametrize("bad", [requests.ConnectionError("GIZLI"), None])
def test_download_interrupted_leaves_no_model(tmp_path, small_model, bad):
    m = model(tmp_path, DATA[:2000], *([bad] if bad else []))
    with pytest.raises(AiError) as e:
        m.download(lambda *a: None, lambda: False)
    assert "GIZLI" not in str(e.value) and files(tmp_path) == []


def test_download_refused(tmp_path, small_model):
    with pytest.raises(AiError):
        model(tmp_path, DATA, status=503).download(lambda *a: None, lambda: False)


def test_download_cancel(tmp_path, small_model):
    with pytest.raises(AiCancelled):
        model(tmp_path, DATA[:2000], DATA[2000:]).download(lambda *a: None, lambda: True)
    assert files(tmp_path) == []


def test_disk_full_is_told(tmp_path, small_model, monkeypatch):
    def full(*a):
        raise OSError(28, "No space")
    monkeypatch.setattr(cutout.os, "replace", full)
    with pytest.raises(AiError, match="yer"):
        model(tmp_path, DATA).download(lambda *a: None, lambda: False)
    assert files(tmp_path) == []


def ready_model(tmp_path, small_model):
    m = model(tmp_path, DATA)
    m.download(lambda *a: None, lambda: False)
    return m


def test_corrupt_model_is_removed_and_told(tmp_path, small_model):
    m = ready_model(tmp_path, small_model)
    m.path.write_bytes(b"x" * len(DATA))
    with pytest.raises(AiError, match="yeniden indir"):
        m.mask(Image.new("RGB", (50, 80)))
    assert not m.ready()


def test_good_model_that_cannot_open_is_kept(tmp_path, small_model, monkeypatch):
    m = ready_model(tmp_path, small_model)

    def fail(path):
        raise RuntimeError("bad allocation")
    monkeypatch.setattr(cutout, "_session", fail)
    with pytest.raises(AiError, match="bellek"):
        m.mask(Image.new("RGB", (50, 80)))
    assert m.ready()


def test_mask_has_photo_size_and_full_range(tmp_path, small_model, monkeypatch):
    class Fake:
        top = .9

        def get_inputs(self):
            return [type("I", (), {"name": "x"})]

        def run(self, _, feed):
            x = feed["x"]
            assert x.shape == (1, 3, 1024, 1024) and x.dtype == np.float32
            assert x.min() >= -.5 and x.max() <= .5
            return [(x[:, :1] + .5) * self.top]
    m = ready_model(tmp_path, small_model)
    monkeypatch.setattr(cutout, "_session", lambda path: Fake())
    img = Image.new("RGB", (300, 500), "black")
    img.paste("white", (100, 100, 200, 400))
    out = m.mask(img)
    assert out.mode == "L" and out.size == (300, 500)
    assert out.getpixel((150, 250)) == 255 and out.getpixel((5, 5)) == 0
    Fake.top = .02  # model "burada ürün yok" diyor
    with pytest.raises(AiError, match="Ürün fotoğraftan ayrılamadı"):
        cutout.check_mask(m.mask(img))


@pytest.mark.parametrize("ratio", list(RATIOS))
def test_subject_cut_on_both_sides_has_no_floating_edges(ratio):
    img, mask = product((900, 1200), (0, 150, 899, 1199))
    size = RATIOS[ratio]
    out = place(img, mask, Image.new("RGB", size, (200, 180, 160)), size)
    x0, y0, x1, y1 = drawn_box(out, (20, 20, 60))
    assert x0 <= 2 and x1 >= size[0] - 3 and y1 >= size[1] - 3
    assert y0 >= size[1] * .03  # baş kesilmez, taşan kısım alttan gider


@pytest.mark.parametrize("ratio", list(RATIOS))
def test_subject_cut_at_top_and_bottom_has_no_floating_edges(ratio):
    img, mask = product((900, 1200), (150, 0, 750, 1199))
    size = RATIOS[ratio]
    out = place(img, mask, Image.new("RGB", size, (200, 180, 160)), size)
    _, y0, _, y1 = drawn_box(out, (20, 20, 60))
    assert y0 <= 2 and y1 >= size[1] - 3


def test_unsure_spots_inside_product_keep_fabric_color():
    """Modelin kumaşın içinde tam emin olmadığı yerler eski rengini korur; benek ya da çizgi çıkmaz."""
    fabric = Image.new("RGB", (400, 500), (28, 28, 48))
    mask = Image.new("L", (400, 500), 0)
    d = ImageDraw.Draw(mask)
    d.rectangle((50, 50, 349, 449), fill=255)
    d.rectangle((150, 150, 250, 350), fill=235)
    out = cutout._spread_color(fabric, mask)
    inner = np.asarray(out.crop((60, 60, 340, 440))).astype(int)
    assert abs(inner - (28, 28, 48)).max() <= 1


def test_subject_cut_everywhere_keeps_the_top():
    """Dört yandan kesik fotoğraf kareye sığmazsa fazlası alttan gider; baş kesilmez."""
    img = Image.new("RGB", (600, 1200), (20, 20, 60))
    ImageDraw.Draw(img).rectangle((0, 0, 599, 120), fill=(250, 0, 0))
    out = place(img, Image.new("L", (600, 1200), 240), Image.new("RGB", (1080, 1080), "white"), (1080, 1080))
    r, g, _ = out.getpixel((540, 30))
    assert r > 200 and g < 60


def test_mask_without_confident_area_is_empty(monkeypatch):
    class Vague:
        def get_inputs(self):
            return [type("I", (), {"name": "x"})()]

        def run(self, _, feed):
            out = np.zeros((1, 1, cutout.SIDE, cutout.SIDE), dtype=np.float32)
            out[..., 300:700, 300:700] = .4
            out[..., :20, :20] = .9
            return [out]
    monkeypatch.setattr(cutout, "_session", lambda path: Vague())
    with pytest.raises(AiError, match="Ürün fotoğraftan ayrılamadı"):
        cutout.check_mask(CutModel().mask(Image.new("RGB", (300, 400))))
