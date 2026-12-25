"""Derlenmiş programda görsel yazısının çizilebildiğini doğrular (GitHub derlemesinde çalışır)."""
import sys
from pathlib import Path

from PIL import Image, ImageChops

from instapaylas.addons.studio.edit import FONT, Recipe, Text, render, save_jpeg
from instapaylas.addons.studio.page import StudioPage  # noqa: F401  (eksik parça varsa burada patlar)

photo = Image.new("RGB", (900, 1600), "navy")
plain = render(photo, Recipe(), "story")
written = render(photo, Recipe(story_text=Text("İNDİRİM ğüşıöç")), "story")
ok = FONT.is_file() and ImageChops.difference(plain, written).getbbox() is not None
if len(sys.argv) > 1:
    save_jpeg(written, Path(sys.argv[1]))
print("Studyo calisiyor" if ok else "HATA")
sys.exit(0 if ok else 1)
