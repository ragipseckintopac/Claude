"""Kullanıcı ayarları: Windsor API anahtarı ve Instagram hesap ID'si."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

DEFAULT_ACCOUNT_ID = "17841480675685598"


@dataclass
class Config:
    api_key: str = ""
    account_id: str = DEFAULT_ACCOUNT_ID


def config_path() -> Path:
    override = os.environ.get("INSTAPAYLAS_CONFIG")
    if override:
        return Path(override)
    return Path.home() / ".instapaylas" / "config.json"


def load_config() -> Config:
    try:
        data = json.loads(config_path().read_text(encoding="utf-8"))
        return Config(
            api_key=str(data.get("api_key", "")),
            account_id=str(data.get("account_id", DEFAULT_ACCOUNT_ID)),
        )
    except (OSError, ValueError, AttributeError):
        return Config()


def save_config(cfg: Config) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
