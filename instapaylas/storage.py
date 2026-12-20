"""Programın veri klasörü ve güvenli (atomik) JSON okuma/yazma."""
from __future__ import annotations

import json
import os
import secrets
from datetime import datetime
from pathlib import Path

from .config import config_path


def data_dir() -> Path:
    return config_path().parent


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def new_id() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3)


def read_json(path: Path, default):
    """(değer, uyarı) döndürür. Bozuk dosya yedeklenir, varsayılan değerle devam edilir."""
    path = Path(path)
    if not path.exists():
        return default, None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if type(value) is not type(default):
            raise ValueError("beklenmeyen tür")
        return value, None
    except (OSError, ValueError):
        backup = path.with_name(f"{path.name}.bozuk-{datetime.now():%Y%m%d-%H%M%S}")
        try:
            os.replace(path, backup)
        except OSError:
            pass
        return default, f"{path.name} okunamadı; yedeği alındı, boş liste ile devam ediliyor."


def write_json(path: Path, data) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)
