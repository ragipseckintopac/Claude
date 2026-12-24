"""Taslak modeli."""
from instapaylas.addons.draft import DraftStore


def test_draft_roundtrip(tmp_path, images):
    a, b = images(2)
    DraftStore(tmp_path / "d.json").save([a, b], "x")
    d = DraftStore(tmp_path / "d.json").load()
    assert d.paths == [a, b] and d.caption == "x" and d.missing == 0 and d.sharing is False


def test_draft_empty_deletes_file(tmp_path, images):
    s = DraftStore(tmp_path / "d.json")
    s.save(images(1), "x")
    s.save([], "  ")
    assert not (tmp_path / "d.json").exists()
    assert s.load() is None
    s.save([], "")  # dosya yokken de sorun çıkmaz


def test_draft_missing_files_counted(tmp_path, images):
    a, b = images(2)
    s = DraftStore(tmp_path / "d.json")
    s.save([a, b], "")
    b.unlink()
    d = s.load()
    assert d.paths == [a] and d.missing == 1


def test_draft_all_missing_no_caption_is_none(tmp_path, images):
    a, = images(1)
    s = DraftStore(tmp_path / "d.json")
    s.save([a], " ")
    a.unlink()
    assert s.load() is None


def test_draft_sharing_flag(tmp_path, images):
    s = DraftStore(tmp_path / "d.json")
    s.save(images(1), "x", sharing=True)
    assert s.load().sharing is True


def test_draft_clear(tmp_path, images):
    s = DraftStore(tmp_path / "d.json")
    s.save(images(1), "x")
    s.clear()
    assert s.load() is None


def test_draft_corrupt_file(tmp_path):
    p = tmp_path / "draft.json"
    p.write_text("[1,2", encoding="utf-8")
    s = DraftStore(p)
    assert s.load() is None
    assert s.warning and "draft.json okunamadı" in s.warning


def test_draft_save_is_flushed_to_disk(tmp_path, images, monkeypatch):
    import os
    calls = []
    real = os.fsync
    monkeypatch.setattr(os, "fsync", lambda fd: calls.append(fd) or real(fd))
    DraftStore(tmp_path / "d.json").save(images(1), "x", sharing=True)
    assert calls
    assert DraftStore(tmp_path / "d.json").load().sharing is True
