"""Derlenmiş programda marka tasarımlarının çizilebildiğini doğrular (GitHub derlemesinde çalışır)."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QFontInfo, QFontMetrics
from PySide6.QtWidgets import QApplication

app = QApplication([])

from instapaylas.addons.brand import fonts
from instapaylas.addons.brand.install import BrandHelper  # noqa: F401  (eksik parça varsa burada patlar)
from instapaylas.addons.brand.kit import Brand
from instapaylas.addons.brand.layouts import Post, draw
from instapaylas.addons.brand.message import split

fonts.load()
problems, families, pictures = [], set(), []
for style in fonts.STYLES:
    font = fonts.font(style, "display", 80)
    families.add(QFontInfo(font).family())
    metrics = QFontMetrics(font)
    problems += [f"{style}: harf yok" for c in "ğüşıöçĞÜŞİÖÇ₺%" if not metrics.inFontUcs4(ord(c))]
    post = Post("indirim", split("Kışlıklarda %30 indirim ğüşıöç"))
    pictures.append(draw("yazi", Brand("Seçkin Işığ", font=style), post, "feed").image)
if len(families) != len(fonts.STYLES):
    problems.append(f"yazı tipleri ayrışmadı: {len(families)}")
if any(a == b for i, a in enumerate(pictures) for b in pictures[i + 1:]):
    problems.append("tasarımlar aynı")
print("HATA" if problems else "Marka tasarimlari calisiyor", len(problems))
for text in problems:
    print(text.encode("ascii", "replace").decode())
sys.exit(1 if problems else 0)
