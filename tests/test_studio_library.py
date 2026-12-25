import os

import pytest
from PIL import Image
from PySide6.QtCore import QPoint, Qt

from instapaylas.addons.studio import library as lib
from instapaylas.addons.studio.edit import Crop, Recipe
from instapaylas.addons.studio.store import StudioStore


@pytest.fixture
def folder(tmp_path):
    d = tmp_path / "ürünler"
    d.mkdir()
    return d


def put(folder, name, age=0, size=(60, 80)):
    p = folder / name
    Image.new("RGB", size, "red").save(p)
    os.utime(p, (1_000_000 - age, 1_000_000 - age))
    return p


@pytest.fixture
def panel(qtbot):
    p = lib.LibraryPanel(StudioStore())
    qtbot.addWidget(p)
    p.resize(330, 700)
    p.show()
    yield p
    p.shutdown()


def test_scan_filters_sorts_searches(folder):
    a, b, c = put(folder, "elbise_1.jpg", 5), put(folder, "Etek.PNG", 1), put(folder, "şal.webp", 9)
    (folder / "not.txt").write_text("x")
    (folder / "._elbise.jpg").write_text("x")
    (folder / "a.heic").write_text("x")
    (folder / "b.HEIF").write_text("x")
    (folder / "alt").mkdir()
    put(folder / "alt", "alt.jpg")
    assert lib.scan(folder) == ([b, a, c], 2)
    assert lib.scan(folder, "ELBİSE")[0] == [a]
    assert lib.scan(folder, " ŞAL ")[0] == [c]


def test_folder_remembered(panel, folder):
    assert lib.load_folder() is None
    put(folder, "a.jpg")
    panel.set_folder(folder)
    assert lib.load_folder() == folder
    assert panel.tabs["folder"].text() == "Klasörüm (1)"
    other = lib.LibraryPanel(StudioStore())
    assert other.folder_grid.model().rowCount() == 1
    other.shutdown()


def test_missing_folder_message(panel, folder, tmp_path):
    panel.set_folder(folder)
    folder.rename(tmp_path / "gitti")
    panel.refresh()
    assert panel.message.text() == "Klasör bulunamadı, yeniden seç."
    assert panel.message.isVisible()


def test_empty_and_heic_messages(panel, folder):
    panel.set_folder(folder)
    assert "fotoğraf yok" in panel.message.text()
    (folder / "a.heic").write_text("x")
    put(folder, "a.jpg")
    panel.refresh()
    assert "1 iPhone (HEIC) fotoğrafı" in panel.message.text()


def test_search_box(panel, folder):
    put(folder, "etek.jpg")
    put(folder, "elbise.jpg")
    panel.set_folder(folder)
    panel.search.setText("etek")
    assert panel.folder_grid.model().rowCount() == 1


def test_new_file_appears_by_itself(panel, folder, qtbot):
    panel.set_folder(folder)
    put(folder, "yeni.jpg")
    qtbot.waitUntil(lambda: panel.folder_grid.model().rowCount() == 1, timeout=4000)


def test_store_roundtrip(tmp_path):
    s = StudioStore()
    img = Image.new("RGB", (30, 30), "blue")
    r = Recipe(style="film", feed=Crop("4:5"))
    a = s.add(img, tmp_path / "x.jpg", r)
    b = s.add(img, tmp_path / "x.jpg", r)
    assert a != b and a.parent == tmp_path / "studio"
    assert s.info(a) == (tmp_path / "x.jpg", r)
    assert s.list() == [b, a]
    a.with_suffix(".json").write_text("{bozuk")
    assert s.info(a) is None and s.info(tmp_path / "x.jpg") is None
    s.delete(b)
    assert s.list() == [a] and not b.with_suffix(".json").exists()


def test_store_failure_leaves_no_half_file(tmp_path, monkeypatch):
    from instapaylas.addons.studio import store as mod
    s = StudioStore()

    def full(*a):
        raise OSError("disk dolu")
    monkeypatch.setattr(mod, "write_json", full)
    with pytest.raises(OSError):
        s.add(Image.new("RGB", (5, 5)), tmp_path / "x.jpg", Recipe())
    assert s.list() == []


def test_store_never_deletes_outside(tmp_path, folder):
    p = put(folder, "asıl.jpg")
    StudioStore().delete(p)
    assert p.exists()


def test_large_folder_is_lazy(panel, folder, qtbot):
    src = put(folder, "0.jpg").read_bytes()
    for i in range(1, 500):
        (folder / f"{i}.jpg").write_bytes(src)
    panel.set_folder(folder)
    model = panel.folder_grid.model()
    qtbot.waitUntil(lambda: model.loaded > 0)
    qtbot.wait(150)
    assert model.rowCount() == 500 and 0 < model.requested < 60


def test_broken_photo_shows_warning_tile(panel, folder, qtbot):
    (folder / "bozuk.jpg").write_bytes(b"x")
    panel.set_folder(folder)
    model = panel.folder_grid.model()
    qtbot.waitUntil(lambda: model.data(model.index(0), lib.BROKEN) is True)
    panel.grab()


def test_circle_toggles_tile_opens(panel, folder, qtbot):
    p = put(folder, "a.jpg")
    panel.set_folder(folder)
    grid = panel.folder_grid
    rect = grid.visualRect(grid.model().index(0))
    opened, toggled = [], []
    panel.opened.connect(opened.append)
    panel.toggled.connect(toggled.append)
    qtbot.mouseClick(grid.viewport(), Qt.LeftButton, pos=rect.center())
    assert opened == [p] and toggled == []
    qtbot.mouseClick(grid.viewport(), Qt.LeftButton, pos=rect.topRight() + QPoint(-16, 16))
    assert opened == [p] and toggled == [p]


def test_marks_and_made_tab(panel, tmp_path):
    a = panel.store.add(Image.new("RGB", (30, 30)), tmp_path / "x.jpg", Recipe())
    panel.refresh()
    panel.set_marks({a})
    model = panel.made_grid.model()
    assert model.rowCount() == 1 and model.data(model.index(0), lib.MARKED) is True


def test_templates_tab(panel, qtbot):
    panel.set_templates([("t1", "Yeni sezon", True), ("t2", "Benim", False)])
    chosen, removed = [], []
    panel.template_chosen.connect(chosen.append)
    panel.template_delete.connect(removed.append)
    panel.template_buttons["t1"].click()
    assert chosen == ["t1"]
    assert set(panel.template_delete_buttons) == {"t2"}
    panel.template_delete_buttons["t2"].click()
    assert removed == ["t2"]


def test_half_copied_photo_recovers(panel, folder, qtbot):
    path = folder / "yeni.jpg"
    path.write_bytes(b"yarim")
    panel.set_folder(folder)
    model = panel.folder_grid.model()
    qtbot.waitUntil(lambda: model.data(model.index(0), lib.BROKEN) is True)
    put(folder, "yeni.jpg")
    panel.refresh()
    qtbot.waitUntil(lambda: model.data(model.index(0), lib.BROKEN) is False
                    and model.data(model.index(0), Qt.DecorationRole) is not None)
