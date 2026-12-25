"""Yeni arayüz testlerinin ortak hazırlıkları (test_ui.py kendi yerel hazırlıklarını kullanır)."""
import pytest
from PIL import Image

from instapaylas.config import Config
from instapaylas.ui.main_window import MainWindow

_COLORS = ["red", "green", "blue", "yellow", "purple", "orange", "pink", "gray", "cyan", "brown"]


@pytest.fixture(autouse=True)
def isolated_config(tmp_path, monkeypatch):
    monkeypatch.setenv("INSTAPAYLAS_CONFIG", str(tmp_path / "c.json"))


@pytest.fixture(autouse=True)
def original_palettes():
    """Palet eklentisi PALETTES'i yerinde değiştirir; her testten sonra geri alınır."""
    import copy
    from instapaylas.ui import theme
    saved, colors = copy.deepcopy(theme.PALETTES), dict(theme.COLORS)
    yield
    for mode, values in saved.items():
        theme.PALETTES[mode].clear()
        theme.PALETTES[mode].update(values)
    theme.COLORS.clear()
    theme.COLORS.update(colors)


class MemoryBackend:
    """Bellek içi kasa arka ucu: testler gerçek kasaya dokunmaz."""

    def __init__(self, broken=False):
        self.data = {}
        self.broken = broken

    def _check(self):
        if self.broken:
            raise RuntimeError("GIZLI")

    def get_password(self, service, name):
        self._check()
        return self.data.get((service, name))

    def set_password(self, service, name, value):
        self._check()
        self.data[(service, name)] = value

    def delete_password(self, service, name):
        self._check()
        del self.data[(service, name)]


@pytest.fixture(autouse=True)
def vault(monkeypatch):
    from instapaylas.addons import vault as mod
    v = mod.KeyringVault(MemoryBackend())
    monkeypatch.setattr(mod, "default_vault", lambda: v)
    return v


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
