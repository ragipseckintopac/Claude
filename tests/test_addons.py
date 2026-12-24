"""Eklenti girişi: hatalar yutulur, program her durumda açılır."""
from pathlib import Path


def test_install_addons_swallows_errors(win, monkeypatch):
    import instapaylas.addons as a

    def boom(w):
        raise RuntimeError("x")

    monkeypatch.setattr(a, "ADDONS", [("bozuk", boom), ("iyi", lambda w: "ok")])
    assert a.install_addons(win) == ["bozuk"]
    assert win._addons["iyi"] == "ok"


def test_main_calls_install_addons():
    src = (Path(__file__).parent.parent / "instapaylas" / "__main__.py").read_text(encoding="utf-8")
    assert "install_addons(window)" in src
