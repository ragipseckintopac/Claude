"""Profil deposu."""
import json

import pytest

from instapaylas.addons.profiles import ProfileStore, clean_username


@pytest.fixture
def path(tmp_path):
    return tmp_path / "profiles.json"


def test_persist_and_active(path):
    s = ProfileStore(path)
    assert s.active() is None
    a = s.add("Seçkin Butika", "@seckinbutika", "1")
    b = s.add("Diğer", "diger", "2")
    s2 = ProfileStore(path)
    assert [p.label for p in s2.list()] == ["Seçkin Butika", "Diğer"]
    assert s2.list()[0].username == "seckinbutika" and s2.list()[0].provider == "windsor"
    assert s2.active().id == b.id
    s2.set_active(a.id)
    assert ProfileStore(path).active().id == a.id


@pytest.mark.parametrize("args,msg", [
    (("Yeni", "yeni", "1"), "Bu hesap zaten ekli."),
    ((" ", "yeni", "3"), "Mağaza adı boş olamaz."),
    (("Yeni", "yeni", " "), "Hesap ID'si boş olamaz."),
])
def test_add_rejects(path, args, msg):
    s = ProfileStore(path)
    s.add("A", "a", "1")
    with pytest.raises(ValueError, match=msg):
        s.add(*args)
    assert len(s.list()) == 1


def test_rename(path):
    s = ProfileStore(path)
    p = s.add("A", "a", "1")
    s.rename(p.id, " B ", "@b.c")
    assert (s.active().label, s.active().username) == ("B", "b.c")
    with pytest.raises(ValueError):
        s.rename(p.id, "", "b")


def test_delete_moves_active(path):
    s = ProfileStore(path)
    a, b = s.add("A", "a", "1"), s.add("B", "b", "2")
    s.delete(b.id)
    assert s.active().id == a.id
    s.delete(a.id)
    assert s.active() is None and ProfileStore(path).active() is None


def test_corrupt_file(path):
    path.write_text("{bozuk", encoding="utf-8")
    s = ProfileStore(path)
    assert s.list() == [] and s.warning


def test_bad_entries_and_active(path):
    path.write_text(json.dumps({"active": "yok", "profiles": [
        3, {"id": "x"}, {"id": "a", "label": "A", "username": "a", "account_id": "1"}]}), encoding="utf-8")
    s = ProfileStore(path)
    assert [p.id for p in s.list()] == ["a"] and s.active().id == "a"


def test_failed_write_keeps_state(path, monkeypatch):
    import instapaylas.addons.profiles as mod
    s = ProfileStore(path)
    s.add("A", "a", "1")

    def boom(*a):
        raise OSError
    monkeypatch.setattr(mod, "write_json", boom)
    with pytest.raises(OSError):
        s.add("B", "b", "2")
    assert [p.label for p in s.list()] == ["A"] and s.active().label == "A"


def test_clean_username():
    assert clean_username(" @seckin.b ") == "seckin.b"
    for bad in ("a<b", "a b", "", "ş", "a" * 31):
        with pytest.raises(ValueError, match="Kullanıcı adında yalnızca"):
            clean_username(bad)


def test_account_id_prefix_removed_and_digits_only(path):
    s = ProfileStore(path)
    assert s.add("A", "a", " instagram__123 ").account_id == "123"
    with pytest.raises(ValueError, match="zaten ekli"):
        s.add("B", "b", "123")
    with pytest.raises(ValueError, match="yalnızca rakam"):
        s.add("B", "b", "seckinbutika")
