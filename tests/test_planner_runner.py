import threading
from datetime import datetime, timedelta, timezone

import pytest
from conftest import FakeClient

from instapaylas.addons import profile_bar
from instapaylas.addons.planner import runner as mod
from instapaylas.addons.planner.store import FAILED, MISSED, UNSURE, PlanStore
from instapaylas.windsor import WindsorError

TR = timezone(timedelta(hours=3))
EIGHT = datetime(2026, 12, 26, 20, 0, tzinfo=TR)


class Clock:
    def __init__(self):
        self.value = EIGHT - timedelta(minutes=5)

    def __call__(self):
        return self.value


class CountingClient(FakeClient):
    def __init__(self, error=None, gate=None, upload_error=None):
        super().__init__(error, gate)
        self.posts, self.upload_error = [], upload_error

    def upload_images(self, paths):
        if self.upload_error:
            raise self.upload_error
        return super().upload_images(paths)

    def create_post(self, urls, caption):
        self.posts.append(caption)
        return super().create_post(urls, caption)


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def fake():
    return CountingClient()


@pytest.fixture
def runner(win, clock, fake, monkeypatch):
    monkeypatch.setattr(mod, "client_for", lambda w, p: fake)
    r = mod.PlanRunner(win, PlanStore(), now=clock)
    r.log_shared, r.log_problem = [], []
    r.shared.connect(r.log_shared.append)
    r.problem.connect(r.log_problem.append)
    yield r
    r.wait()


def add(runner, images, due=EIGHT, caption="Merhaba", n=1):
    return runner.store.add(images(n), caption, due, "p1", "111", "@alfa")


def settle(runner, qtbot):
    qtbot.waitUntil(lambda: not runner.sending)


def test_shares_when_due(runner, clock, fake, images, win, qtbot):
    add(runner, images, n=2)
    runner.tick()
    assert not runner.sending and fake.posts == []
    clock.value = EIGHT
    with qtbot.waitSignal(win.history_saved):
        runner.tick()
        assert runner.sending
    settle(runner, qtbot)
    runner.tick()
    assert fake.posts == ["Merhaba"] and len(fake.posted[0]) == 2 and runner.store.list() == []
    entry = win.history.list()[0]
    assert (entry.account_id, entry.caption, len(entry.images)) == ("111", "Merhaba", 2)
    assert len(runner.log_shared) == 1 and win.captions.list()[0].text == "Merhaba"


def test_screen_is_untouched(runner, clock, fake, images, win, qtbot):
    add(runner, images)
    mine = images(1)
    win.load_post(mine, "yazıyorum")
    before = win.config
    clock.value = EIGHT
    runner.tick()
    assert not win._busy
    settle(runner, qtbot)
    assert win.image_paths == mine and win.caption_edit.toPlainText() == "yazıyorum"
    assert win.config is before and win.status_label.text() == "Hazır"


def test_wakes_after_sleep(runner, clock, fake, images, qtbot):
    for i in range(3):
        add(runner, images, EIGHT + timedelta(minutes=i))
    clock.value = EIGHT + timedelta(hours=3)
    runner.tick()
    runner.tick()
    qtbot.wait(50)
    assert fake.posts == [] and {p.state for p in runner.store.list()} == {MISSED}
    assert len(runner.log_problem) == 3


def test_one_at_a_time(runner, clock, fake, images, qtbot):
    fake.gate = threading.Event()
    add(runner, images, caption="a")
    add(runner, images, caption="b")
    clock.value = EIGHT
    runner.tick()
    runner.tick()
    assert [p.state for p in runner.store.list()].count("paylasiliyor") == 1
    fake.gate.set()
    qtbot.waitUntil(lambda: len(fake.posts) == 2 and not runner.sending)
    assert sorted(fake.posts) == ["a", "b"]


def test_waits_for_manual_share(runner, clock, fake, images, win, qtbot):
    add(runner, images)
    clock.value = EIGHT
    win._set_busy(True)
    runner.tick()
    assert not runner.sending
    win._set_busy(False)
    qtbot.waitUntil(lambda: fake.posts == ["Merhaba"])
    settle(runner, qtbot)


def test_ambiguous_error_is_unsure_and_not_retried(runner, clock, fake, images, qtbot):
    fake.error = WindsorError("zaman aşımı", ambiguous=True)
    add(runner, images)
    clock.value = EIGHT
    runner.tick()
    settle(runner, qtbot)
    for _ in range(3):
        runner.tick()
    settle(runner, qtbot)
    plan = runner.store.list()[0]
    assert plan.state == UNSURE and len(fake.posts) == 1 and not runner.share_now(plan.id)
    assert runner.log_problem == [plan]


def test_definite_error_is_failed(runner, clock, fake, images, qtbot):
    fake.upload_error = WindsorError("Bağlantı yok", ambiguous=True)
    add(runner, images)
    clock.value = EIGHT
    runner.tick()
    settle(runner, qtbot)
    runner.tick()
    plan = runner.store.list()[0]
    assert plan.state == FAILED and "Bağlantı yok" in plan.error and fake.posts == []
    assert len(runner.log_problem) == 1


@pytest.mark.parametrize("where, state", [("error", UNSURE), ("upload_error", FAILED)])
def test_unexpected_error_hides_details(runner, clock, fake, images, qtbot, where, state):
    setattr(fake, where, RuntimeError("GIZLI"))
    add(runner, images)
    clock.value = EIGHT
    runner.tick()
    settle(runner, qtbot)
    plan = runner.store.list()[0]
    assert plan.state == state and plan.error and "GIZLI" not in plan.error


def test_account_problem_fails_without_sharing(runner, clock, fake, images, monkeypatch):
    def gone(*a):
        raise mod.AccountGone("Bu planın hesabı silinmiş.")
    monkeypatch.setattr(mod, "client_for", gone)
    add(runner, images)
    clock.value = EIGHT
    runner.tick()
    plan = runner.store.list()[0]
    assert (plan.state, plan.error) == (FAILED, "Bu planın hesabı silinmiş.") and fake.posts == []


def test_no_share_when_claim_fails(runner, clock, fake, images, monkeypatch, qtbot):
    from instapaylas.addons.planner import store as store_mod
    add(runner, images)

    def full(*a):
        raise OSError("disk dolu")
    monkeypatch.setattr(store_mod, "_write_durable", full)
    clock.value = EIGHT
    runner.tick()
    runner.tick()
    qtbot.wait(50)
    assert fake.posts == [] and len(runner.log_problem) == 1
    assert "Disk" in runner.log_problem[0].error


def test_history_failure_still_completes(runner, clock, fake, images, win, monkeypatch, qtbot):
    def broken(*a):
        raise OSError("dolu")
    monkeypatch.setattr(win.history, "record", broken)
    add(runner, images)
    clock.value = EIGHT
    runner.tick()
    settle(runner, qtbot)
    assert runner.store.list() == [] and "Geçmiş" in runner.log_shared[0].error


def test_disabled_runner_never_shares(runner, clock, fake, images):
    plan = add(runner, images)
    runner.enabled = False
    clock.value = EIGHT
    runner.tick()
    assert not runner.share_now(plan.id) and not runner.sending
    clock.value += timedelta(days=1)
    runner.tick()
    assert runner.log_problem == []


def test_share_now_ignores_time(runner, fake, images, qtbot):
    plan = add(runner, images, EIGHT + timedelta(days=3))
    assert runner.share_now(plan.id) and not runner.share_now(plan.id)
    settle(runner, qtbot)
    assert fake.posts == ["Merhaba"]


# --- hesap ---
@pytest.fixture
def manager(win):
    m = profile_bar.install(win)
    a, b = m.store.add("Alfa", "alfa", "111"), m.store.add("Beta", "beta", "222")
    m.save_key(a.id, "KEY-A")
    m.save_key(b.id, "KEY-B")
    m.apply()
    m.a, m.b = a, b
    return m


def plan_of(images, profile, account=None):
    return PlanStore().add(images(1), "", EIGHT, profile.id, account or profile.account_id, "@alfa")


def test_uses_plan_account_not_active(win, manager, images):
    assert manager.store.active().id == manager.b.id
    client = mod.client_for(win, plan_of(images, manager.a))
    assert (client.api_key, client.account_id) == ("KEY-A", "111")


def test_account_changes_are_refused(win, manager, images):
    with pytest.raises(mod.AccountGone):
        mod.client_for(win, plan_of(images, manager.a, "999"))
    plan = plan_of(images, manager.a)
    manager.forget_key(manager.a.id)
    with pytest.raises(mod.AccountGone, match="API anahtarı yok"):
        mod.client_for(win, plan)
    manager.store.delete(manager.a.id)
    with pytest.raises(mod.AccountGone, match="silinmiş"):
        mod.client_for(win, plan)


def test_old_mode_uses_window_account(win, client, images):
    account = win.config.account_id
    plan = PlanStore().add(images(1), "", EIGHT, "", account, "@x")
    assert mod.client_for(win, plan) is client
    other = PlanStore().add(images(1), "", EIGHT, "", "999", "@x")
    with pytest.raises(mod.AccountGone):
        mod.client_for(win, other)


def test_stopped_runner_never_shares(runner, clock, fake, images, win, qtbot):
    plan = add(runner, images)
    clock.value = EIGHT
    runner.stop()
    win._set_busy(True)
    win._set_busy(False)
    qtbot.wait(30)
    assert not runner.share_now(plan.id) and fake.posts == []
