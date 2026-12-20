import pytest

from instapaylas.captions import CaptionStore, normalize, tr_fold


@pytest.fixture
def store(tmp_path):
    return CaptionStore(tmp_path / "captions.json")


def test_add_list_newest_used_first(store):
    a = store.add("Yeni sezon")
    store.add("İndirim")
    assert [c.text for c in store.list()] == ["İndirim", "Yeni sezon"]
    store.touch(a.id)
    assert store.list()[0].id == a.id


def test_add_blank_is_ignored(store):
    assert store.add("  \n ") is None and store.list() == []


def test_duplicate_only_touches(store):
    a = store.add("Merhaba\r\ndünya  ")
    again = store.add("  Merhaba\ndünya")
    assert again.id == a.id and len(store.list()) == 1


def test_search_is_turkish_case_insensitive(store):
    store.add("İSTANBUL kargo")
    store.add("ılık kahve")
    assert [c.text for c in store.list("istanbul")] == ["İSTANBUL kargo"]
    assert [c.text for c in store.list("ILIK")] == ["ılık kahve"]


def test_update_and_delete_persist(store):
    a = store.add("eski")
    store.update(a.id, "yeni")
    assert [c.text for c in CaptionStore(store.path).list()] == ["yeni"]
    store.delete(a.id)
    assert CaptionStore(store.path).list() == []


def test_update_to_existing_text_rejected(store):
    a = store.add("bir")
    store.add("iki")
    with pytest.raises(ValueError, match="zaten var"):
        store.update(a.id, "iki")


def test_update_blank_rejected(store):
    a = store.add("bir")
    with pytest.raises(ValueError, match="boş"):
        store.update(a.id, "   ")


def test_normalize_and_fold():
    assert normalize("  a  \r\nb \n") == "a\nb"
    assert tr_fold("IİıiÇ") == "ıiıiç"


def test_corrupt_file_sets_warning(tmp_path):
    p = tmp_path / "captions.json"
    p.write_text("[bozuk", encoding="utf-8")
    s = CaptionStore(p)
    assert s.list() == [] and "okunamadı" in s.warning
