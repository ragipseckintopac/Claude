"""Etiket grubu modeli ve birleştirme kuralı."""
import pytest

from instapaylas.addons.tag_groups import TagGroupStore, extract_tags, merge


def test_store_add_update_delete(tmp_path):
    s = TagGroupStore(tmp_path / "t.json")
    g = s.add("Mağaza", "#seckinbutika  ")
    assert [(x.name, x.text) for x in TagGroupStore(tmp_path / "t.json").list()] == [("Mağaza", "#seckinbutika")]
    s.add("Kış", "#kis")
    s.update(g.id, "Butik", "#butik")
    assert [x.name for x in s.list()] == ["Butik", "Kış"]
    s.delete(g.id)
    assert [x.name for x in TagGroupStore(tmp_path / "t.json").list()] == ["Kış"]


def test_store_rejects_empty(tmp_path):
    s = TagGroupStore(tmp_path / "t.json")
    for name, text in ((" ", "#a"), ("A", "  ")):
        with pytest.raises(ValueError, match="Grup adı ve içeriği boş olamaz."):
            s.add(name, text)
    g = s.add("A", "#a")
    with pytest.raises(ValueError):
        s.update(g.id, "A", "")


def test_store_corrupt_file(tmp_path):
    p = tmp_path / "tag_groups.json"
    p.write_text("{bozuk", encoding="utf-8")
    s = TagGroupStore(p)
    assert s.list() == []
    assert "tag_groups.json okunamadı" in s.warning


def test_extract_tags():
    assert extract_tags("a #b c#d #e_f") == ["#b", "#e_f"]


def test_merge_into_empty():
    assert merge("", "#a #b") == ("#a #b", 2)


def test_merge_appends_after_blank_line():
    assert merge("Yeni ürün", "#a #b") == ("Yeni ürün\n\n#a #b", 2)


def test_merge_skips_existing_tags_turkish_case():
    assert merge("Gel #İstanbul", "#istanbul #moda") == ("Gel #İstanbul\n\n#moda", 1)


def test_merge_nothing_new():
    assert merge("x #a", "#A") == ("x #a", 0)


def test_merge_sentence_and_tags():
    assert merge("Elbise", "Sipariş için DM 📩\n#moda") == ("Elbise\n\nSipariş için DM 📩\n#moda", 1)


def test_merge_sentence_not_repeated():
    assert merge("Elbise\n\nSipariş için DM 📩", "Sipariş için DM 📩\n#moda") == (
        "Elbise\n\nSipariş için DM 📩\n\n#moda", 1)


def test_merge_normalizes_whitespace():
    assert merge("Elbise  \n\n", "#a  \r\n#b\r\n") == ("Elbise\n\n#a\n#b", 2)
