import pytest
from PIL import Image

from instapaylas.history import HistoryStore

COLORS = ["red", "green", "blue", "yellow", "purple"]


@pytest.fixture
def images(tmp_path):
    counter = [0]

    def make(n):
        paths = []
        for _ in range(n):
            i = counter[0]
            counter[0] += 1
            p = tmp_path / f"g{i}.JPG"
            Image.new("RGB", (40, 50), COLORS[i % len(COLORS)]).save(p, "JPEG")
            paths.append(p)
        return paths
    return make


@pytest.fixture
def hstore(tmp_path):
    return HistoryStore(tmp_path / "history")


def test_record_copies_images_in_order(hstore, images):
    src = images(3)
    e = hstore.record(src, "açıklama", "178", "M1")
    paths = hstore.image_paths(e)
    assert [p.name for p in paths] == ["1.jpg", "2.jpg", "3.jpg"]
    assert [p.read_bytes() for p in paths] == [s.read_bytes() for s in src]
    src[0].unlink()
    assert not hstore.missing(e)


def test_list_newest_first_and_persist(hstore, images):
    a = hstore.record(images(1), "a", "1", None)
    b = hstore.record(images(1), "b", "1", "M2")
    loaded = HistoryStore(hstore.root).list()
    assert [x.id for x in loaded] == [b.id, a.id]
    assert loaded[0].post_id == "M2" and loaded[1].post_id is None


def test_search_caption(hstore, images):
    hstore.record(images(1), "Kış İNDİRİMİ", "1", None)
    hstore.record(images(1), "yaz", "1", None)
    assert [e.caption for e in hstore.list("indirimi")] == ["Kış İNDİRİMİ"]


def test_delete_removes_folder(hstore, images):
    e = hstore.record(images(2), "", "1", None)
    hstore.delete(e.id)
    assert hstore.list() == [] and not (hstore.root / e.id).exists()
    assert HistoryStore(hstore.root).list() == []


def test_record_failure_leaves_no_folder(hstore, images, tmp_path):
    good = images(1)[0]
    with pytest.raises(OSError):
        hstore.record([good, tmp_path / "yok.jpg"], "x", "1", None)
    assert hstore.list() == []
    assert [p for p in hstore.root.iterdir() if p.is_dir()] == []


def test_missing_and_disk_usage(hstore, images):
    e = hstore.record(images(2), "", "1", None)
    assert hstore.disk_usage() > 0
    hstore.image_paths(e)[1].unlink()
    assert hstore.missing(e)


def test_get(hstore, images):
    e = hstore.record(images(1), "x", "1", None)
    assert hstore.get(e.id) == e and hstore.get("yok") is None
