"""Ekran görüntülerinde yakalanan taşmalar geri gelmesin."""
import pytest
from PySide6.QtGui import QFont, QFontDatabase, QFontMetrics

from instapaylas.addons.studio import page as mod
from instapaylas.addons.studio.edit import FONT
from instapaylas.ui.theme import apply_theme


@pytest.fixture
def real_look(qapp):
    """Gerçek tema ve programla gelen yazı tipi: ölçüler her bilgisayarda aynı çıkar."""
    font, sheet, palette = qapp.font(), qapp.styleSheet(), qapp.palette()
    number = QFontDatabase.addApplicationFont(str(FONT))
    assert number >= 0
    qapp.setFont(QFont(QFontDatabase.applicationFontFamilies(number)[0]))
    apply_theme(qapp, "light")
    yield
    qapp.setStyleSheet(sheet)
    qapp.setPalette(palette)
    qapp.setFont(font)


@pytest.fixture
def page(real_look, win, qtbot, images):
    p = mod.StudioPage(win)
    qtbot.addWidget(p)
    mod.attach(p)
    p.resize(1180, 760)
    p.show()
    p.open_path(images(1)[0])
    qtbot.wait(20)
    yield p
    p.shutdown()


def test_style_names_fit_at_minimum_width(page):
    for card in page.style_panel.cards.values():
        assert QFontMetrics(card.name_font()).horizontalAdvance(card.text()) <= card.width() - 6


def test_text_field_usable_at_minimum_width(page, qtbot):
    page.tools.text_button.setChecked(True)
    qtbot.wait(20)
    assert page.text_bar.edit.width() >= 115
    assert page.minimumSizeHint().width() <= 1180


def test_right_column_fits_without_scrolling_at_normal_height(page, qtbot):
    page.resize(1440, 880)
    qtbot.wait(20)
    qtbot.waitUntil(lambda: page.right_scroll.verticalScrollBar().maximum() == 0)


def test_slider_handle_not_clipped(page):
    assert all(s.height() >= 18 for s in page.style_panel.sliders.values())


def test_saved_captions_replace_the_box(page, qtbot):
    page.resize(1440, 880)
    page.add_current()
    qtbot.waitUntil(lambda: not page.rendering)
    page.captions_button.click()
    qtbot.wait(20)
    assert page.captions_panel.isVisible() and not page.caption_edit.isVisible()
    qtbot.waitUntil(lambda: page.right_scroll.verticalScrollBar().maximum() == 0)
    page.captions_button.click()
    assert page.caption_edit.isVisible()


def test_made_photos_show_the_source_name(page, qtbot):
    page.add_current()
    qtbot.waitUntil(lambda: not page.rendering)
    model = page.library.made_grid.model()
    assert model.data(model.index(0)) == page.session.photo.name
