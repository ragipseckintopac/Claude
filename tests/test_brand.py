"""Ekrandaki mağaza adı dışarıdan değiştirilebilir."""


def test_default_name_unchanged(win):
    win.caption_edit.setPlainText("merhaba")
    assert "@seckinbutika · hazır" in win.connection_chip.text()
    assert "<b>seckinbutika</b>" in win.preview._name.text()
    assert "<b>seckinbutika</b> merhaba" in win.preview.caption_label.text()


def test_chip_uses_brand_user(win):
    win.brand_user = "digerhesap"
    win._update_chip()
    assert "@digerhesap · hazır" in win.connection_chip.text()


def test_preview_uses_escaped_brand_user(win):
    win.caption_edit.setPlainText("merhaba")
    win.preview.brand_user = "a<b"
    win.preview._recolor()
    assert "<b>a&lt;b</b>" in win.preview._name.text()
    assert "<b>a&lt;b</b> merhaba" in win.preview.caption_label.text()
