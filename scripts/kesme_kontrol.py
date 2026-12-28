"""Derlenmiş programda ürün kesmenin çalıştığını doğrular: aracı indirir, örnek görseli keser."""
import os
import sys
import tempfile
import time
from pathlib import Path

# Kullanıcı klasörünün adında Türkçe harf olabilir.
folder = Path(tempfile.mkdtemp()) / "Seçkin Işığ"
os.environ["INSTAPAYLAS_CONFIG"] = str(folder / "c.json")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image, ImageDraw
from PySide6.QtWidgets import QApplication

app = QApplication([])  # asıl programdaki sıra: önce Qt, sonra kesme aracı yüklenir

from instapaylas.addons.ai.cutout import CutModel, place, studio_background
from instapaylas.addons.ai.install import AiHelper  # noqa: F401  (eksik parça varsa burada patlar)
from instapaylas.addons.ai.scenes import SCENES

if getattr(sys, "_MEIPASS", None) and sys.platform == "win32":
    found = {p.name.lower() for p in Path(sys._MEIPASS).rglob("*.dll")}
    print("C++ kitapligi pakette:", {n: n in found for n in ("msvcp140.dll", "vcruntime140_1.dll")})

model = CutModel()
model.download(lambda done, total: None, lambda: False)
photo = Image.new("RGB", (900, 1200), (235, 235, 235))
d = ImageDraw.Draw(photo)
d.polygon([(300, 250), (600, 250), (800, 450), (700, 540), (640, 480), (640, 950), (260, 950), (260, 480),
           (200, 540), (100, 450)], fill=(30, 60, 140))
start = time.time()
mask = model.mask(photo)
seconds = time.time() - start
out = place(photo, mask, studio_background(SCENES[0], (1080, 1350)), (1080, 1350))
middle, corner = mask.getpixel((450, 700)), mask.getpixel((20, 20))
ok = middle > 200 and corner < 40 and out.size == (1080, 1350)
print(f"Kesme {'calisiyor' if ok else 'HATA'}: {seconds:.1f} sn, urun {middle}, fon {corner}")
sys.exit(0 if ok else 1)
