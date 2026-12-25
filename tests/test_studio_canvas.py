import pytest
from PIL import Image
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent

from instapaylas.addons.studio.canvas import Canvas, StylePanel, TextBar, ToolBar
from instapaylas.addons.studio.edit import Crop, EditError, Recipe, Text
from instapaylas.addons.studio.session import EditSession


@pytest.fixture
def photo(tmp_path):
    p = tmp_path / "foto.jpg"
    Image.linear_gradient("L").convert("RGB").resize((600, 800)).save(p)
    return p


@pytest.fixture
def session(qtbot, photo):
    s = EditSession()
    s.open(photo)
    return s


@pytest.fixture
def canvas(qtbot, session):
    c = Canvas(session)
    qtbot.addWidget(c)
    c.resize(500, 500)
    c.show()
    return c


def test_set_undo_reset(session):
    for light in (60, 70, 80):
        session.set(light=light)
        session.commit()
    session.undo()
    session.undo()
    assert session.recipe.light == 60 and session.can_undo()
    session.undo()
    assert session.recipe == Recipe() and not session.can_undo()
    session.undo()
    session.set(style="film")
    session.commit()
    session.reset()
    assert session.recipe == Recipe()
    session.undo()
    assert session.recipe.style == "film"


def test_continuous_change_is_one_undo_step(session):
    for v in range(51, 90):
        session.set(light=v)
    session.commit()
    session.commit()
    session.undo()
    assert session.recipe.light == 50 and not session.can_undo()


def test_undo_without_commit_reverts_live_change(session):
    session.set(light=90)
    session.undo()
    assert session.recipe.light == 50


def test_dirty_until_saved(session, tmp_path):
    assert session.dirty
    session.mark_saved(tmp_path / "s.jpg", session.recipe)
    assert not session.dirty and session.saved == tmp_path / "s.jpg"
    session.set(light=60)
    assert session.dirty
    session.set(light=50)
    assert not session.dirty
    assert not EditSession().dirty


def test_saved_version_differs_when_edited_meanwhile(session, tmp_path):
    old = session.recipe
    session.set(light=60)
    session.mark_saved(tmp_path / "s.jpg", old)
    assert session.dirty


def test_open_broken_keeps_old_photo(session, photo, tmp_path):
    bad = tmp_path / "bozuk.jpg"
    bad.write_bytes(b"x")
    session.set(light=70)
    with pytest.raises(EditError):
        session.open(bad)
    assert session.photo == photo and session.recipe.light == 70


def test_open_new_photo_starts_clean(session, photo):
    session.set(light=70)
    session.commit()
    session.open(photo)
    assert session.recipe == Recipe() and not session.can_undo()


def test_drag_moves_crop_inside_photo(canvas, session, qtbot):
    box = canvas.crop_rect()
    start = box.center().toPoint()
    qtbot.mousePress(canvas, Qt.LeftButton, pos=start)
    qtbot.mouseMove(canvas, start + QPoint(0, 40))
    qtbot.mouseMove(canvas, start + QPoint(0, 400))
    qtbot.mouseRelease(canvas, Qt.LeftButton, pos=start + QPoint(0, 400))
    moved = canvas.crop_rect()
    assert moved.top() > box.top()
    assert canvas.photo_rect().adjusted(-1, -1, 1, 1).contains(moved)
    assert session.recipe.story == Crop("9:16")
    session.undo()
    assert session.recipe.feed == Crop()


@pytest.mark.parametrize("ratio", ["1:1", "4:5", "ozgun"])
def test_corner_resize_keeps_ratio(canvas, session, qtbot, ratio):
    session.set_ratio(ratio)
    box = canvas.crop_rect()
    want = box.width() / box.height()
    p = box.bottomRight().toPoint()
    qtbot.mousePress(canvas, Qt.LeftButton, pos=p)
    qtbot.mouseMove(canvas, p - QPoint(20, 20))
    qtbot.mouseMove(canvas, p - QPoint(120, 100))
    qtbot.mouseRelease(canvas, Qt.LeftButton, pos=p - QPoint(120, 100))
    new = canvas.crop_rect()
    assert new.width() < box.width() - 50
    assert abs(new.width() / new.height() - want) < 0.03
    assert abs(new.left() - box.left()) < 3 and abs(new.top() - box.top()) < 3


def test_target_switch_edits_own_crop(canvas, session):
    session.set_target("story")
    r = canvas.crop_rect()
    assert abs(r.width() / r.height() - 9 / 16) < 0.02
    session.set_crop(Crop("9:16", .3, .5, .5))
    assert session.recipe.feed == Crop() and session.recipe.story.scale == .5


def test_ratio_menu(session, qtbot):
    bar = ToolBar(session)
    qtbot.addWidget(bar)
    bar.ratio_actions["4:5"].trigger()
    assert session.recipe.feed.ratio == "4:5" and session.target == "feed"
    bar.ratio_actions["9:16"].trigger()
    assert session.target == "story" and session.recipe.feed.ratio == "4:5"
    bar.ratio_actions["ozgun"].trigger()
    assert session.target == "feed" and session.recipe.feed.ratio == "ozgun"


def test_rotate_and_undo_buttons(session, qtbot):
    bar = ToolBar(session)
    qtbot.addWidget(bar)
    assert not bar.undo_button.isEnabled()
    for _ in range(5):
        bar.rotate_button.click()
    assert session.recipe.turns == 1
    bar.undo_button.click()
    assert session.recipe.turns == 0


def test_text_bar_edits_current_target(session, qtbot, canvas):
    bar = TextBar(session)
    qtbot.addWidget(bar)
    bar.edit.setText("Merhaba")
    assert session.recipe.feed_text.text == "Merhaba" and session.recipe.story_text.text == ""
    session.set_target("story")
    assert bar.edit.text() == ""
    bar.edit.setText("Hikâye")
    bar.plate.click()
    bar.color_buttons["#1A1A22"].click()
    t = session.recipe.story_text
    assert (t.text, t.plate, t.color) == ("Hikâye", True, "#1A1A22")
    bar.edit.setText("✨")
    assert "Emoji" in bar.hint.text()
    bar.clear_button.click()
    assert session.recipe.story_text.text == "" and session.recipe.feed_text.text == "Merhaba"


def test_drag_text(canvas, session, qtbot):
    session.set(feed_text=Text("Merhaba", .5, .8, .1))
    session.commit()
    canvas.flush()
    p = canvas.text_rect().center().toPoint()
    qtbot.mousePress(canvas, Qt.LeftButton, pos=p)
    qtbot.mouseMove(canvas, p - QPoint(0, 60))
    qtbot.mouseMove(canvas, p - QPoint(0, 120))
    qtbot.mouseRelease(canvas, Qt.LeftButton, pos=p - QPoint(0, 120))
    assert session.recipe.feed_text.y < .6 and session.recipe.feed == Crop()


def test_style_card_click_and_sliders(session, qtbot):
    panel = StylePanel(session)
    qtbot.addWidget(panel)
    assert not panel.sliders["strength"].isEnabled()
    panel.cards["altin"].click()
    assert (session.recipe.style, session.recipe.strength) == ("altin", 60)
    panel.cards["siyah_beyaz"].click()
    assert session.recipe.strength == 100
    panel.cards["siyah_beyaz"].click()
    assert session.recipe.style == "yok"
    panel.sliders["light"].setValue(80)
    assert session.recipe.light == 80 and panel.values["light"].text() == "80"
    session.undo()
    assert panel.sliders["light"].value() == 50
    panel.reset_button.click()
    assert session.recipe == Recipe()


def test_add_button_texts(session, qtbot):
    panel = StylePanel(session)
    qtbot.addWidget(panel)
    panel.set_state(in_post=False, can_add=True)
    assert panel.add_button.text() == "Gönderiye ekle" and panel.add_button.isEnabled()
    panel.set_state(in_post=True, can_add=False)
    assert panel.add_button.text() == "Gönderiyi güncelle" and not panel.add_button.isEnabled()


def test_no_photo_controls_disabled(qtbot):
    s = EditSession()
    panel, bar, c = StylePanel(s), ToolBar(s), Canvas(s)
    for w in (panel, bar, c):
        qtbot.addWidget(w)
    assert not panel.cards["film"].isEnabled() and not bar.crop_button.isEnabled()
    c.resize(300, 300)
    c.grab()
    qtbot.mouseClick(c, Qt.LeftButton)


def test_preview_follows_recipe(session):
    a = session.preview("feed")
    session.set(light=90)
    b = session.preview("feed")
    assert a != b and a.width() == a.height()
    s = session.preview("story")
    assert abs(s.width() / s.height() - 9 / 16) < .01
    # Instagram'ın sığdırdığı beyaz kenar, özgün oranlı önizlemede de görünür
    session.set_ratio("ozgun")
    o = session.preview("feed")
    assert abs(o.width() / o.height() - .8) < .01


def test_drop_opens_files(canvas, photo):
    got = []
    canvas.dropped.connect(got.append)
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(photo))])
    canvas.dropEvent(QDropEvent(QPointF(5, 5), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier))
    assert got == [photo]


def test_compare_shows_original(canvas, session):
    session.set(light=90)
    canvas.flush()
    after = canvas.grab().toImage()
    canvas.set_compare(True)
    assert canvas.grab().toImage() != after
