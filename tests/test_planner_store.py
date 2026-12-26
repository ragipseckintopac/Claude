import json
import shutil
from datetime import datetime, timedelta, timezone

import pytest

from instapaylas.addons.planner import store as mod
from instapaylas.addons.planner.store import (FAILED, MISSED, SENDING, UNSURE, WAITING, PlanBusy,
                                              PlanStore)

TR = timezone(timedelta(hours=3))
EIGHT = datetime(2026, 12, 26, 20, 0, tzinfo=TR)


def add(store, images, due=EIGHT, n=1, caption="Merhaba"):
    return store.add(images(n), caption, due, "p1", "111", "@alfa")


def test_add_copies_images_and_survives_restart(images):
    store = PlanStore()
    files = images(2)
    plan = store.add(files, "Yeni sezon", EIGHT, "p1", "111", "@alfa")
    for f in files:
        f.unlink()
    again = PlanStore()
    assert again.list() == [plan] and again.warning is None
    assert plan.state == WAITING and plan.when == EIGHT and plan.caption == "Yeni sezon"
    assert [p.is_file() for p in again.paths(plan)] == [True, True]


def test_list_is_sorted_by_time(images):
    store = PlanStore()
    late = add(store, images, EIGHT + timedelta(days=1))
    early = add(store, images, EIGHT.astimezone(timezone.utc))
    assert [p.id for p in store.list()] == [early.id, late.id]


def test_copy_failure_leaves_nothing(images, tmp_path):
    store = PlanStore()
    with pytest.raises(OSError):
        store.add(images(1) + [tmp_path / "yok.jpg"], "", EIGHT, "p1", "111", "@alfa")
    assert store.list() == [] and list(store.root.iterdir()) == []


def test_index_failure_removes_copies(images, monkeypatch):
    store = PlanStore()
    monkeypatch.setattr(mod, "_write_durable", full)
    with pytest.raises(OSError):
        add(store, images)
    assert store.list() == [] and list(store.root.iterdir()) == []


def full(*a):
    raise OSError("disk dolu")


def test_due_within_grace(images):
    store = PlanStore()
    plan = add(store, images)
    assert store.due(EIGHT - timedelta(minutes=1)) is None
    for late in (0, 10):
        assert store.due(EIGHT + timedelta(minutes=late)) == plan
        assert store.mark_missed(EIGHT + timedelta(minutes=late)) == []
    too_late = EIGHT + timedelta(minutes=10, seconds=1)
    assert store.due(too_late) is None
    assert [p.id for p in store.mark_missed(too_late)] == [plan.id]
    assert store.get(plan.id).state == MISSED and store.mark_missed(too_late) == []


def test_mark_missed_works_when_disk_full(images, monkeypatch):
    store = PlanStore()
    add(store, images)
    monkeypatch.setattr(mod, "_write_durable", full)
    late = EIGHT + timedelta(hours=1)
    assert len(store.mark_missed(late)) == 1 and store.mark_missed(late) == []


def test_claim_is_written_before_return(images):
    store = PlanStore()
    plan = add(store, images)
    assert store.claim(plan.id).state == SENDING
    assert PlanStore().get(plan.id).state == UNSURE


def test_claim_fails_when_disk_full(images, monkeypatch):
    store = PlanStore()
    plan = add(store, images)
    monkeypatch.setattr(mod, "_write_durable", full)
    with pytest.raises(OSError):
        store.claim(plan.id)
    assert store.get(plan.id).state == WAITING


def test_sending_plan_cannot_change(images):
    store = PlanStore()
    plan = add(store, images)
    store.claim(plan.id)
    for change in (lambda: store.reschedule(plan.id, EIGHT), lambda: store.remove(plan.id),
                   lambda: store.claim(plan.id)):
        with pytest.raises(PlanBusy):
            change()


def test_unsure_plan_needs_the_users_answer(images):
    """Paylaşılmış olabilir: kullanıcı söylemeden yeniden planlanamaz, düzenlenemez, silinemez."""
    store = PlanStore()
    plan = add(store, images)
    store.claim(plan.id)
    store.finish(plan.id, UNSURE, "belli değil")
    for change in (lambda: store.claim(plan.id), lambda: store.reschedule(plan.id, EIGHT),
                   lambda: store.remove(plan.id), lambda: store.remove(plan.id, keep_files=True)):
        with pytest.raises(PlanBusy):
            change()
    assert store.get(plan.id).state == UNSURE and store.get(plan.id).error == "belli değil"
    store.finish(plan.id, FAILED)
    new = store.reschedule(plan.id, EIGHT + timedelta(days=1))
    assert (new.state, new.error) == (WAITING, "") and store.claim(plan.id).state == SENDING


def test_finish_keeps_result_in_memory_when_disk_full(images, monkeypatch):
    store = PlanStore()
    plan = add(store, images)
    store.claim(plan.id)
    monkeypatch.setattr(mod, "_write_durable", full)
    store.finish(plan.id, FAILED, "internet yok")
    assert store.get(plan.id).state == FAILED


def test_complete_and_remove(images, monkeypatch):
    store = PlanStore()
    a, b, c = add(store, images), add(store, images), add(store, images)
    store.claim(a.id)
    store.complete(a.id)
    store.remove(b.id)
    store.remove(c.id, keep_files=True)
    assert store.list() == [] == PlanStore().list()
    assert [d.name for d in store.root.iterdir()] == [c.id]


def test_complete_when_disk_full_is_unsure_after_restart(images, monkeypatch):
    store = PlanStore()
    plan = add(store, images)
    store.claim(plan.id)
    with monkeypatch.context() as m:
        m.setattr(mod, "_write_durable", full)
        store.complete(plan.id)
    assert store.list() == [] and PlanStore().get(plan.id).state == UNSURE


def test_corrupt_file_keeps_images(images):
    store = PlanStore()
    plan = add(store, images)
    store.path.write_text("{bozuk", encoding="utf-8")
    again = PlanStore()
    assert again.warning and again.list() == []
    again.clean([])
    assert (store.root / plan.id).is_dir()


def test_clean_removes_only_unused(images):
    store = PlanStore()
    kept, used, gone = add(store, images), add(store, images), add(store, images)
    in_use = store.paths(used)
    store.remove(used.id, keep_files=True)
    store.remove(gone.id, keep_files=True)
    (store.root / "baska").mkdir()
    store.clean(in_use)
    assert {d.name for d in store.root.iterdir()} == {kept.id, used.id, "baska"}


def test_bad_entries_skipped(images):
    store = PlanStore()
    plan = add(store, images)
    raw = json.loads(store.path.read_text(encoding="utf-8"))
    good = raw[0]
    raw += [good | {"id": ".."}, good | {"id": "../../x"}, 5,
            good | {"id": "20261226-200000-aaaaaa", "due": "yarın"},
            good | {"id": "20261226-200000-bbbbbb", "due": "2026-12-26T20:00:00"},
            good | {"id": "20261226-200000-cccccc", "images": ["../../gizli.jpg"]},
            good | {"id": "20261226-200000-dddddd", "state": "uydurma"}]
    store.path.write_text(json.dumps(raw), encoding="utf-8")
    again = PlanStore()
    assert [p.id for p in again.list()] == [plan.id]
    # Okunamayan kayıt vardı: klasörler temizlenmez, belki elle kurtarılır.
    shutil.copytree(store.root / plan.id, store.root / "20261226-200000-aaaaaa")
    again.clean([])
    assert (store.root / "20261226-200000-aaaaaa").is_dir()
