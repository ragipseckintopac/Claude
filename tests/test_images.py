import random

import pytest
from PIL import Image

from instapaylas.images import MAX_BYTES, ImageError, prepare_image


def _save(img, path, **kw):
    img.save(path, **kw)
    return path


def test_square_jpeg_kept_size(tmp_path):
    src = _save(Image.new("RGB", (1000, 1000), "red"), tmp_path / "a.jpg")
    out = prepare_image(src, tmp_path / "out")
    with Image.open(out) as im:
        assert im.format == "JPEG"
        assert im.size == (1000, 1000)


def test_tall_image_padded_to_4_5(tmp_path):
    src = _save(Image.new("RGB", (1000, 2000), "red"), tmp_path / "a.png")
    out = prepare_image(src, tmp_path / "out")
    with Image.open(out) as im:
        w, h = im.size
        assert h == 2000
        assert abs(w / h - 0.8) <= 0.01
        r, g, b = im.convert("RGB").getpixel((2, h // 2))
        assert min(r, g, b) >= 250


def test_wide_image_padded_to_1_91(tmp_path):
    src = _save(Image.new("RGB", (3000, 1000), "blue"), tmp_path / "a.png")
    out = prepare_image(src, tmp_path / "out")
    with Image.open(out) as im:
        w, h = im.size
        assert abs(w / h - 1.91) <= 0.01


def test_png_transparency_becomes_white(tmp_path):
    src = _save(Image.new("RGBA", (500, 500), (0, 0, 0, 0)), tmp_path / "t.png")
    out = prepare_image(src, tmp_path / "out")
    with Image.open(out) as im:
        r, g, b = im.convert("RGB").getpixel((250, 250))
        assert min(r, g, b) >= 250


def test_exif_orientation_applied(tmp_path):
    img = Image.new("RGB", (400, 300), "green")
    exif = Image.Exif()
    exif[0x0112] = 6  # 90 derece döndür
    src = _save(img, tmp_path / "rot.jpg", exif=exif)
    out = prepare_image(src, tmp_path / "out")
    with Image.open(out) as im:
        w, h = im.size
        assert h > w


def test_output_under_8mb(tmp_path):
    rnd = random.Random(0)
    img = Image.frombytes("RGB", (4000, 4000), rnd.randbytes(4000 * 4000 * 3))
    src = _save(img, tmp_path / "noise.png")
    out = prepare_image(src, tmp_path / "out")
    assert out.stat().st_size <= MAX_BYTES


def test_unreadable_file_raises(tmp_path):
    src = tmp_path / "a.jpg"
    src.write_bytes(b"x")
    with pytest.raises(ImageError) as e:
        prepare_image(src, tmp_path / "out")
    assert "a.jpg" in str(e.value)


@pytest.mark.parametrize("size", [(800, 1003), (1001, 100), (999, 2001), (3001, 1003)])
def test_odd_sizes_stay_within_ratio_limits(tmp_path, size):
    src = _save(Image.new("RGB", size, "red"), tmp_path / "odd.png")
    out = prepare_image(src, tmp_path / "out")
    with Image.open(out) as im:
        w, h = im.size
        assert 0.8 <= w / h <= 1.91
