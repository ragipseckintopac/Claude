import pytest

from instapaylas.config import Config, load_config, save_config


@pytest.fixture(autouse=True)
def cfg_path(tmp_path, monkeypatch):
    p = tmp_path / "sub" / "c.json"
    monkeypatch.setenv("INSTAPAYLAS_CONFIG", str(p))
    return p


def test_load_missing_returns_defaults():
    cfg = load_config()
    assert cfg == Config()
    assert cfg.account_id == "17841480675685598"


def test_save_then_load_roundtrip():
    save_config(Config("KEY", "123"))
    assert load_config() == Config("KEY", "123")


def test_corrupt_file_returns_defaults(cfg_path):
    cfg_path.parent.mkdir(parents=True)
    cfg_path.write_text("{bozuk")
    assert load_config() == Config()
