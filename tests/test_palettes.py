import copy

import pytest
from PySide6.QtWidgets import QApplication

from instapaylas import prefs
from instapaylas.addons import palettes as p
from instapaylas.ui.theme import COLORS, PALETTES, apply_theme, contrast, theme_notifier

BOTH = [(n, m) for n in p.NAMES for m in ("light", "dark")]


@pytest.fixture
def app(qapp):
    apply_theme(qapp, "light")
    return qapp


def test_names():
    assert list(p.NAMES) == ["mavi", "mercan", "lavanta", "turkuaz", "fusya", "klasik"]
    assert set(p.SETS) == set(p.NAMES)


@pytest.mark.parametrize("name,mode", BOTH)
def test_all_sets_complete_and_readable(name, mode):
    c = p.SETS[name][mode]
    assert set(c) == set(PALETTES[mode])
    pairs = [(fg, bg) for fg in ("ink", "muted") for bg in ("bg", "card", "soft")]
    pairs += [("accent", "accent_soft"), ("accent", "card"), ("on_accent", "accent"),
              ("on_accent", "grad_start"), ("on_accent", "grad_end"), ("danger", "danger_soft")]
    if name == "klasik":
        return
    bad = {pair: round(contrast(c[pair[0]], c[pair[1]]), 2) for pair in pairs
           if contrast(c[pair[0]], c[pair[1]]) < 4.5}
    assert not bad


def test_classic_is_unchanged():
    assert p.SETS["klasik"]["light"]["bg"] == "#FBF4EC"
    assert p.SETS["klasik"]["dark"]["accent"] == "#8689B8"
    assert p.SETS["klasik"] == {m: PALETTES[m] for m in ("light", "dark")}


def test_apply_updates_in_place(app, qtbot):
    prefs.save_theme("dark")
    same, light = COLORS, PALETTES["light"]
    with qtbot.waitSignal(theme_notifier().changed) as sig:
        p.apply_palette("mercan")
    assert sig.args == ["dark"] and same is COLORS and light is PALETTES["light"]
    assert COLORS == p.SETS["mercan"]["dark"]
    apply_theme(app, "light")
    assert COLORS == p.SETS["mercan"]["light"]
    before = copy.deepcopy(p.SETS["mercan"])
    p.apply_palette("klasik")
    assert p.SETS["mercan"] == before and COLORS["accent"] == p.SETS["klasik"]["dark"]["accent"]


def test_pref_kept_with_theme(app):
    assert p.load_palette() == "mavi"
    prefs.save_theme("dark")
    p.save_palette("fusya")
    assert p.load_palette() == "fusya" and prefs.load_theme() == "dark"
    prefs.save_theme("light")
    assert p.load_palette() == "fusya"
    p.save_palette("olmayan")
    assert p.load_palette() == "mavi"


def test_installed(win):
    from instapaylas.addons import install_addons
    p.save_palette("turkuaz")
    prefs.save_theme("light")
    install_addons(win)
    assert COLORS["accent"] == p.SETS["turkuaz"]["light"]["accent"]


def test_palettes_do_not_leak_between_tests():
    assert PALETTES["light"]["bg"] == "#FBF4EC"
