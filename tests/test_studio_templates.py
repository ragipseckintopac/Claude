import pytest

from instapaylas.addons.studio.edit import Crop, Recipe, Text
from instapaylas.addons.studio.templates import TemplateStore, apply


def test_builtins_first_and_undeletable():
    s = TemplateStore()
    s.add("Benim", Recipe(style="film"))
    assert [t.name for t in s.list()] == ["Yeni sezon", "İndirim", "Yeni ürün", "Benim"]
    assert [t.builtin for t in s.list()] == [True, True, True, False]
    s.delete(s.list()[0].id)
    assert len(s.list()) == 4


def test_add_persists_and_delete():
    r = Recipe(style="retro", light=70, story_text=Text("Fırsat"))
    t = TemplateStore().add("  Kış   indirimi ", r)
    again = TemplateStore().list()[-1]
    assert (again.id, again.name, again.recipe) == (t.id, "Kış indirimi", r)
    TemplateStore().delete(t.id)
    assert len(TemplateStore().list()) == 3


def test_empty_name_rejected():
    with pytest.raises(ValueError, match="ad"):
        TemplateStore().add("  ", Recipe())


def test_apply_keeps_crop_position_and_rotation():
    current = Recipe(turns=2, feed=Crop("1:1", .2, .3, .5), story=Crop("9:16", .7, .1, .4))
    template = TemplateStore().add("x", Recipe(style="canli", strength=30, contrast=70, turns=1,
                                               feed=Crop("4:5", .9, .9, 1), feed_text=Text("Merhaba")))
    out = apply(template, current)
    assert out.feed == Crop("4:5", .2, .3, .5) and out.story == current.story and out.turns == 2
    assert (out.style, out.strength, out.contrast, out.feed_text.text) == ("canli", 30, 70, "Merhaba")


def test_corrupt_file_backed_up(tmp_path):
    (tmp_path / "templates.json").write_text("{bozuk")
    s = TemplateStore()
    assert len(s.list()) == 3 and s.warning
    assert list(tmp_path.glob("templates.json.bozuk-*"))


def test_failed_save_keeps_list(monkeypatch):
    from instapaylas.addons.studio import templates as mod
    s = TemplateStore()

    def full(*a):
        raise OSError
    monkeypatch.setattr(mod, "write_json", full)
    with pytest.raises(OSError):
        s.add("x", Recipe())
    assert len(s.list()) == 3
