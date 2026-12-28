"""Marka yazı tipleri ve mesajın üst satır, vurgu, alt satır olarak bölünmesi."""
import pytest
from PySide6.QtGui import QFontInfo, QFontMetrics, QPainterPath

from instapaylas.addons.brand.fonts import STYLES, font
from instapaylas.addons.brand.message import TOPICS, Lines, split

FAMILIES = {"zarif": "Playfair Display", "modern": "Jost", "el": "Great Vibes", "guclu": "Archivo Black"}


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("role", ["display", "body"])
def test_every_font_has_turkish_and_lira(qapp, style, role):
    f = font(style, role, 60)
    assert QFontInfo(f).family() == (FAMILIES[style] if role == "display" else "Jost")
    metrics = QFontMetrics(f)
    assert [c for c in "ğüşıöçĞÜŞİÖÇ₺%0123456789’'" if not metrics.inFontUcs4(ord(c))] == []


def test_elegant_digits_are_full_height(qapp):
    def height(text):
        path = QPainterPath()
        path.addText(0, 0, font("zarif", "display", 200), text)
        return path.boundingRect().height()
    assert height("1") > 0.9 * height("H")


@pytest.mark.parametrize("message, expected", [
    ("Kışlıklarda %30 indirim", ("Kışlıklarda", "%30", "indirim")),
    ("Yeni elbise 749 ₺", ("Yeni elbise", "749 ₺", "")),
    ("749TL'ye elbise", ("", "749TL'ye", "elbise")),
    ("Elbise 1.249,90 TL", ("Elbise", "1.249,90 TL", "")),
    ("Elbiseler 999 TL yerine 749 TL", ("Elbiseler 999 TL yerine", "749 TL", "")),
    ("%20 - %50 indirim", ("", "%20 - %50", "indirim")),
    ("Sepette 20% indirim", ("Sepette", "20%", "indirim")),
    ("3 al 2 öde", ("", "3 al 2 öde", "")),
    ("Mutlu yıllar", ("", "Mutlu yıllar", "")),
    ("31 Aralık'ta kapalıyız", ("", "31 Aralık'ta kapalıyız", "")),
    ("Yeni sezon geldi. Hepinizi mağazamıza bekliyoruz", ("", "Yeni sezon geldi.", "Hepinizi mağazamıza bekliyoruz")),
    ("Pazar günü saat ondan akşam sekize kadar açığız",
     ("", "Pazar günü saat ondan", "akşam sekize kadar açığız")),
    ("Yeni sezon\nmağazamızda sizi bekliyor", ("", "Yeni sezon", "mağazamızda sizi bekliyor")),
    ("", ("", "", "")),
    (" \n ", ("", "", "")),
])
def test_split_message(message, expected):
    assert split(message) == Lines(*expected)


@pytest.mark.parametrize("message", ["%30 %50 bir iki", "a 5 TL b 6 TL c", "bir iki üç dört beş altı yedi 8 dokuz"])
def test_split_keeps_every_word(message):
    s = split(message)
    assert f"{s.top} {s.big} {s.bottom}".split() == message.split()


def test_topics():
    assert [t.key for t in TOPICS] == ["indirim", "yeni_urun", "yeni_sezon", "duyuru", "ozel_gun"]
    assert all(t.name and t.sample.big and t.scene for t in TOPICS)
