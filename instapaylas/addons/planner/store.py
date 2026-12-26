"""Planlar: ``plans.json`` ve görsel kopyaları (``plans/<id>/``). Arayüzden bağımsız.

En önemli kural: "paylaşılıyor" bilgisi istek gönderilmeden önce diske kalıcı yazılır. Program o
sırada kapanırsa plan açılışta "belirsiz" olur ve kendiliğinden yeniden gönderilmez.
"""
from __future__ import annotations

import re
import shutil
import threading
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterable

from ...storage import data_dir, new_id, now_iso, read_json
from ..draft import _write_durable

WAITING, SENDING, MISSED = "bekliyor", "paylasiliyor", "kacti"
FAILED, UNSURE = "basarisiz", "belirsiz"
STATES = {WAITING, SENDING, MISSED, FAILED, UNSURE}
GRACE = timedelta(minutes=10)
INTERRUPTED = "Program paylaşım sırasında kapandı."

_ID = re.compile(r"[0-9]{8}-[0-9]{6}-[0-9a-f]{6}")
_IMAGE = re.compile(r"[0-9]+(\.[a-z0-9]+)?")


class PlanBusy(Exception):
    """Plan şu anda değiştirilemez ya da paylaşılamaz."""


@dataclass(frozen=True)
class Plan:
    id: str
    due: str
    caption: str
    images: tuple[str, ...]
    profile_id: str
    account_id: str
    account_name: str
    state: str = WAITING
    error: str = ""
    created: str = ""
    sources: tuple[str, ...] = ()  # kopyaların asılları; yalnızca düzenlerken kullanılır

    @property
    def when(self) -> datetime:
        return datetime.fromisoformat(self.due)


def _read(item) -> Plan | None:
    try:
        plan = Plan(
            id=str(item["id"]), due=str(item["due"]), caption=str(item["caption"]),
            images=tuple(str(x) for x in item["images"]), profile_id=str(item["profile_id"]),
            account_id=str(item["account_id"]), account_name=str(item["account_name"]),
            state=str(item["state"]), error=str(item.get("error", "")),
            created=str(item.get("created", "")),
            sources=tuple(str(x) for x in item.get("sources") or ()))
        valid = (_ID.fullmatch(plan.id) and plan.when.tzinfo is not None and plan.state in STATES
                 and plan.images and all(_IMAGE.fullmatch(n) for n in plan.images))
    except (KeyError, TypeError, ValueError, AttributeError):
        return None
    if not valid:
        return None
    if plan.state == SENDING:
        return replace(plan, state=UNSURE, error=INTERRUPTED)
    return plan


class PlanStore:
    def __init__(self, root: Path | None = None) -> None:
        base = Path(root) if root else data_dir()
        self.path, self.root = base / "plans.json", base / "plans"
        self._lock = threading.RLock()
        raw, self.warning = read_json(self.path, [])
        plans = [_read(item) for item in raw]
        # Okunamayan kayıt varsa görselleri belki elle kurtarılır: klasörler temizlenmez.
        self._keep_all = bool(self.warning) or None in plans
        self._items: list[Plan] = [p for p in plans if p is not None]

    def _save(self, items: list[Plan]) -> None:
        """Önce diske, sonra belleğe: yazılamazsa hiçbir şey değişmemiş olur."""
        _write_durable(self.path, [asdict(p) for p in items])
        self._items = items

    def _save_or_keep(self, items: list[Plan]) -> None:
        """Olmuş bitmiş bir sonuç: diske yazılamasa da bellekte geçerlidir."""
        try:
            self._save(items)
        except OSError:
            self._items = items

    def _with(self, plan: Plan) -> list[Plan]:
        return [plan if p.id == plan.id else p for p in self._items]

    def _need(self, id: str) -> Plan:
        """Değiştirilebilir plan. Belirsiz plan da değiştirilemez: pencere açıkken gönderilmiş
        olabilir; önce kullanıcı Instagram'da olup olmadığını söyler."""
        plan = self.get(id)
        if plan is None or plan.state in (SENDING, UNSURE):
            raise PlanBusy(id)
        return plan

    # --- okuma ---
    def list(self) -> list[Plan]:
        with self._lock:
            return sorted(self._items, key=lambda p: (p.when, p.id))

    def get(self, id: str) -> Plan | None:
        with self._lock:
            return next((p for p in self._items if p.id == id), None)

    def paths(self, plan: Plan) -> list[Path]:
        return [self.root / plan.id / name for name in plan.images]

    def due(self, now: datetime) -> Plan | None:
        return next((p for p in self.list()
                     if p.state == WAITING and p.when <= now <= p.when + GRACE), None)

    # --- değiştirme ---
    def add(self, paths, caption: str, due: datetime, profile_id: str, account_id: str,
            account_name: str) -> Plan:
        plan_id = new_id()
        part, folder = self.root / f"{plan_id}.part", self.root / plan_id
        names = []
        try:
            part.mkdir(parents=True)
            for i, src in enumerate(paths, start=1):
                name = f"{i}{Path(src).suffix.lower()}"
                shutil.copy2(src, part / name)
                names.append(name)
            part.rename(folder)
            plan = Plan(plan_id, due.isoformat(timespec="seconds"), caption, tuple(names),
                        profile_id, account_id, account_name, created=now_iso(),
                        sources=tuple(str(p) for p in paths))
            with self._lock:
                self._save(self._items + [plan])
        except OSError:
            shutil.rmtree(part, ignore_errors=True)
            shutil.rmtree(folder, ignore_errors=True)
            raise
        return plan

    def reschedule(self, id: str, due: datetime) -> Plan:
        with self._lock:
            plan = replace(self._need(id), due=due.isoformat(timespec="seconds"), state=WAITING, error="")
            self._save(self._with(plan))
            return plan

    def claim(self, id: str) -> Plan:
        """Paylaşmadan hemen önce çağrılır. Diske yazılamazsa hata verir ve paylaşılmaz."""
        with self._lock:
            plan = replace(self._need(id), state=SENDING, error="")
            self._save(self._with(plan))
            return plan

    def finish(self, id: str, state: str, error: str = "") -> None:
        with self._lock:
            plan = self.get(id)
            if plan is not None:
                self._save_or_keep(self._with(replace(plan, state=state, error=error)))

    def complete(self, id: str) -> None:
        with self._lock:
            self._save_or_keep([p for p in self._items if p.id != id])
        shutil.rmtree(self.root / id, ignore_errors=True)

    def remove(self, id: str, keep_files: bool = False) -> None:
        with self._lock:
            self._need(id)
            self._save([p for p in self._items if p.id != id])
        if not keep_files:
            shutil.rmtree(self.root / id, ignore_errors=True)

    def mark_missed(self, now: datetime) -> list[Plan]:
        with self._lock:
            late = [replace(p, state=MISSED) for p in self._items
                    if p.state == WAITING and now > p.when + GRACE]
            if late:
                by_id = {p.id: p for p in late}
                self._save_or_keep([by_id.get(p.id, p) for p in self._items])
            return sorted(late, key=lambda p: p.when)

    def clean(self, in_use: Iterable[Path]) -> None:
        """Planı kalmamış görsel klasörlerini siler; ekranda ya da taslakta duranlara dokunmaz."""
        if self._keep_all or not self.root.is_dir():
            return
        keep = {p.id for p in self.list()} | {Path(p).parent.name for p in in_use}
        for folder in self.root.iterdir():
            if _ID.fullmatch(folder.name.removesuffix(".part")) and folder.name not in keep:
                shutil.rmtree(folder, ignore_errors=True)
