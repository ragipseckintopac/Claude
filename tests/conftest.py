"""Yeni arayüz testlerinin ortak hazırlıkları (test_ui.py kendi yerel hazırlıklarını kullanır)."""
import pytest
from PIL import Image

from instapaylas.config import Config
from instapaylas.ui.main_window import MainWindow

_COLORS = ["red", "green", "blue", "yellow", "purple", "orange", "pink", "gray", "cyan", "brown"]


@pytest.fixture(autouse=True)
def isolated_config(tmp_path, monkeypatch):
    monkeypatch.setenv("INSTAPAYLAS_CONFIG", str(tmp_path / "c.json"))


@pytest.fixture
def images(tmp_path):
    counter = [0]

    def make(n):
        paths = []
        for _ in range(n):
            i = counter[0]
            counter[0] += 1
            p = tmp_path / f"g{i}.jpg"
            Image.new("RGB", (40, 50), _COLORS[i % len(_COLORS)]).save(p, "JPEG")
            paths.append(p)
        return paths
    return make


class FakeClient:
    def __init__(self, error=None, gate=None):
        self.error = error
        self.gate = gate
        self.posted = None

    def upload_images(self, paths):
        if self.gate:
            self.gate.wait(5)
        return [f"https://w/{i}.jpg" for i in range(len(paths))]

    def create_post(self, urls, caption):
        if self.error:
            raise self.error
        self.posted = (urls, caption)
        return {"id": "M1"}


@pytest.fixture
def client():
    return FakeClient()


@pytest.fixture
def win(qtbot, client):
    w = MainWindow(Config(api_key="KEY"), client_factory=lambda cfg: client)
    qtbot.addWidget(w)
    yield w
    w.wait_for_background()
