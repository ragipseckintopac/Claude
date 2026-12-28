import threading

import pytest
from PIL import Image
from PySide6.QtWidgets import QApplication, QLabel

from instapaylas.addons.ai import dialog as mod
from instapaylas.addons.ai.accounts import AiAccounts
from instapaylas.addons.ai.cutout import AiCancelled, AiError
from instapaylas.addons.ai.dialog import AiDialog
from instapaylas.addons.ai.maker import AiMaker, Made
from instapaylas.addons.studio.store import StudioStore
from instapaylas.storage import data_dir, new_id


class Cut:
    def __init__(self):
        self.is_ready, self.asked, self.fail = True, 0, None
        self.go = threading.Event()
        self.go.set()

    def ready(self):
        return self.is_ready

    def download(self, progress, cancelled):
        self.asked += 1
        progress(50, 100)
        self.go.wait(3)
        if cancelled():
            raise AiCancelled("iptal")
        if self.fail:
            raise self.fail
        self.is_ready = True


class Maker(AiMaker):
    """Gerçek akış, yalnızca görseli üreten adım sahte."""

    def __init__(self):
        super().__init__(AiAccounts(), StudioStore(), cut=Cut())
        self.requests, self.error = [], None
        self.go = threading.Event()
        self.go.set()

    def make(self, request):
        self.requests.append(request)
        self.go.wait(3)
        if self.error:
            raise self.error
        path = data_dir() / "ai" / f"{new_id()}.yeni.jpg"
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (400, 500), (10 * len(self.requests), 90, 90)).save(path)
        paid = request.provider != "free"
        return Made(path, .04 if paid else None, paid)


@pytest.fixture
def maker():
    m = Maker()
    m.accounts.save("google", "AIzaX")
    yield m
    m.go.set()
    m.cut.go.set()


@pytest.fixture
def open_dialog(qtbot, maker, tmp_path):
    photo = tmp_path / "f.jpg"
    Image.new("RGB", (900, 1200), "red").save(photo)

    def make(path=photo):
        d = AiDialog(maker, path, 1)
        d.got_used, d.got_kept = [], []
        d.used.connect(d.got_used.append)
        d.kept.connect(d.got_kept.append)
        qtbot.addWidget(d)
        d.open()
        return d
    return make


def text(d):
    return " ".join(w.text() for w in d.findChildren(QLabel) if w.isVisibleTo(d))


def run(qtbot, d):
    d.make_button.click()
    qtbot.waitUntil(lambda: not d.busy, timeout=3000)


def left():
    return list((data_dir() / "ai").glob("*.yeni.jpg"))


def test_says_where_photo_goes_and_price_before_pressing(open_dialog, maker):
    d = open_dialog()
    assert "Ücretsiz" in text(d) and "bilgisayarından çıkmaz" in text(d)
    d.choose_provider("google")
    assert "Google Gemini" in d.info_label.text() and "5 sent" in d.info_label.text()
    assert "çıkmaz" not in d.info_label.text() and d.note_edit.isEnabled()
    d.choose_provider("free")
    assert not d.note_edit.isEnabled()
    assert maker.requests == []


def test_last_provider_is_remembered(open_dialog, maker):
    open_dialog().choose_provider("google")
    assert open_dialog().provider() == "google"


def test_request_carries_choices(open_dialog, maker, qtbot):
    d = open_dialog()
    d.choose_provider("google")
    d.scene_buttons["butik"].click()
    d.ratio_buttons["9:16"].click()
    d.note_edit.setText("çiçek")
    run(qtbot, d)
    r = maker.requests[0]
    assert (r.scene.key, r.ratio, r.note, r.provider, r.turns) == ("butik", "9:16", "çiçek", "google", 1)


def test_double_click_is_one_request(open_dialog, maker, qtbot):
    maker.go.clear()
    d = open_dialog()
    d.choose_provider("google")
    d.make_button.click()
    d.make_button.click()
    d.start()
    assert d.busy and not d.make_button.isEnabled()
    maker.go.set()
    qtbot.waitUntil(lambda: not d.busy)
    assert len(maker.requests) == 1


def test_unsure_error_warns_and_never_retries(open_dialog, maker, qtbot):
    maker.error = AiError("Ücret yazılmış olabilir", unsure=True)
    d = open_dialog()
    run(qtbot, d)
    qtbot.wait(100)
    assert "Ücret yazılmış olabilir" in d.message_label.text()
    assert len(maker.requests) == 1 and d.make_button.isEnabled() and not d.use_button.isVisible()


def test_scene_that_needs_account(open_dialog, maker):
    d = open_dialog()
    d.scene_buttons["sokak"].click()
    assert "Cloudflare" in d.info_label.text() and not d.make_button.isEnabled()
    maker.accounts.save("cloudflare", "CF", account_id="a" * 32)
    d.accounts_changed()
    assert d.make_button.isEnabled() and "bilgisayarından çıkmaz" in d.info_label.text()


def test_accounts_button_opens_missing_firm(open_dialog, monkeypatch):
    seen = []

    class Fake:
        def __init__(self, accounts, session, parent, firm=None):
            seen.append(firm)

        def exec(self):
            pass

        def deleteLater(self):
            pass
    monkeypatch.setattr(mod, "AccountsDialog", Fake)
    d = open_dialog()
    d.accounts_button.click()
    d.scene_buttons["sokak"].click()
    d.accounts_button.click()
    assert seen == [None, "cloudflare"]


def test_deleted_account_falls_back_to_free(open_dialog, maker):
    d = open_dialog()
    d.choose_provider("google")
    maker.accounts.delete("google")
    d.accounts_changed()
    assert d.provider() == "free"


# --- indirme ---
def test_asks_before_download(open_dialog, maker, qtbot, monkeypatch):
    maker.cut.is_ready = False
    monkeypatch.setattr(mod, "ask_download", lambda parent: False)
    d = open_dialog()
    d.make_button.click()
    assert maker.cut.asked == 0 and maker.requests == [] and not d.busy
    monkeypatch.setattr(mod, "ask_download", lambda parent: True)
    d.make_button.click()
    qtbot.waitUntil(lambda: len(d.results) == 1)
    assert maker.cut.asked == 1


def test_paid_scene_needs_no_download(open_dialog, maker, qtbot):
    maker.cut.is_ready = False
    d = open_dialog()
    d.choose_provider("google")
    run(qtbot, d)
    assert maker.cut.asked == 0 and len(d.results) == 1


def test_download_error_and_cancel(open_dialog, maker, qtbot, monkeypatch):
    monkeypatch.setattr(mod, "ask_download", lambda parent: True)
    maker.cut.is_ready, maker.cut.fail = False, AiError("yarıda kaldı")
    d = open_dialog()
    run(qtbot, d)
    assert "yarıda kaldı" in d.message_label.text() and maker.requests == []
    maker.cut.fail = None
    maker.cut.go.clear()
    d.make_button.click()
    qtbot.waitUntil(lambda: maker.cut.asked == 2)
    d.cancel_button.click()  # indirme sürerken Vazgeç
    maker.cut.go.set()
    qtbot.waitUntil(lambda: not d.busy)
    assert not maker.cut.is_ready and maker.requests == []


# --- sonuç ---
def test_result_side_by_side_and_use(open_dialog, maker, qtbot):
    d = open_dialog()
    d.choose_provider("google")
    run(qtbot, d)
    assert d.before.image is not None and d.after.image is not None and d.use_button.isVisible()
    assert "0,04 dolar" in text(d) and "aslıyla karşılaştır" in text(d)
    assert "5 sent" in d.make_button.text() and "Yeniden" in d.make_button.text()
    d.use_button.click()
    qtbot.waitUntil(lambda: bool(d.got_used))
    assert maker.store.owns(d.got_used[0]) and not d.isVisible() and left() == []


def test_retry_keeps_earlier_result(open_dialog, maker, qtbot):
    d = open_dialog()
    d.choose_provider("google")
    run(qtbot, d)
    run(qtbot, d)
    assert len(d.results) == 2 and d.index == 1 and "2 / 2" in text(d)
    d.previous_button.click()
    assert d.index == 0
    chosen = d.results[0].raw.name.replace(".yeni", "")
    d.use_button.click()
    qtbot.waitUntil(lambda: bool(d.got_used and d.got_kept))
    assert maker.store.info(d.got_used[0])[0].name == chosen
    assert len(maker.store.list()) == 2  # ödenen öbür sonuç da kaybolmadı


def test_cancel_discards_free_and_keeps_paid(open_dialog, maker, qtbot):
    d = open_dialog()
    run(qtbot, d)
    d.cancel_button.click()
    qtbot.waitUntil(lambda: left() == [])
    assert maker.store.list() == [] and d.got_used == []
    d = open_dialog()
    d.choose_provider("google")
    run(qtbot, d)
    d.close()
    qtbot.waitUntil(lambda: bool(d.got_kept))
    assert len(maker.store.list()) == 1 and d.got_used == []


def test_closing_during_request_keeps_paid_result(open_dialog, maker, qtbot):
    maker.go.clear()
    d = open_dialog()
    d.choose_provider("google")
    d.make_button.click()
    d.cancel_button.click()
    assert not d.isVisible() and d.busy
    maker.go.set()
    qtbot.waitUntil(lambda: bool(d.got_kept))
    qtbot.waitUntil(lambda: not d.busy)
    assert d.got_used == [] and len(maker.store.list()) == 1


def test_failed_request_after_closing_is_reported(open_dialog, maker, qtbot):
    maker.go.clear()
    maker.error = AiError("Ücret yazılmış olabilir", unsure=True)
    d = open_dialog()
    d.choose_provider("google")
    failed = []
    d.failed.connect(failed.append)
    d.make_button.click()
    d.cancel_button.click()
    maker.go.set()
    qtbot.waitUntil(lambda: bool(failed))
    assert failed == ["Ücret yazılmış olabilir"]


def test_keep_error_leaves_dialog_open(open_dialog, maker, qtbot, monkeypatch):
    d = open_dialog()
    run(qtbot, d)

    def fail(raw):
        raise AiError("diskte yer yok")
    monkeypatch.setattr(maker, "keep", fail)
    d.use_button.click()
    qtbot.waitUntil(lambda: not d.busy)
    assert d.isVisible() and "diskte yer yok" in d.message_label.text() and d.got_used == [] and left()


def test_released_after_closing(open_dialog, maker, qtbot):
    d = open_dialog()
    with qtbot.waitSignal(d.released):
        d.cancel_button.click()


def test_unreadable_photo_is_told(open_dialog, tmp_path):
    bad = tmp_path / "bozuk.jpg"
    bad.write_text("x", encoding="utf-8")
    d = open_dialog(bad)
    assert "açılamadı" in d.message_label.text() and not d.make_button.isEnabled()


def test_fits_small_screen_and_long_error(open_dialog, maker, qtbot):
    app = QApplication.instance()
    font, big = app.font(), app.font()
    big.setPixelSize(17)
    app.setFont(big)
    try:
        d = open_dialog()
        d.choose_provider("google")
        run(qtbot, d)
        d.show_error("Bağlantı koptu, cevap alınamadı. Ücret yazılmış olabilir; hesabından kontrol et. " * 2)
        qtbot.wait(20)
        need = d.minimumSizeHint()
        assert need.width() <= 1100 and max(need.height(), d.layout().minimumHeightForWidth(d.width())) <= 640
    finally:
        app.setFont(font)


def test_arrows_cannot_change_choice_while_saving(open_dialog, maker, qtbot, monkeypatch):
    d = open_dialog()
    d.choose_provider("google")
    run(qtbot, d)
    run(qtbot, d)
    go, keep = threading.Event(), maker.keep
    monkeypatch.setattr(maker, "keep", lambda raw: go.wait(3) and keep(raw))
    d.use_button.click()
    assert not d.previous_button.isEnabled()
    d._previous()
    go.set()
    qtbot.waitUntil(lambda: bool(d.got_used and d.got_kept))
    assert d.got_used != d.got_kept and len(maker.store.list()) == 2 and left() == []


def test_arrows_work_again_after_failed_save(open_dialog, maker, qtbot, monkeypatch):
    d = open_dialog()
    run(qtbot, d)
    run(qtbot, d)

    def fail(raw):
        raise AiError("yer yok")
    monkeypatch.setattr(maker, "keep", fail)
    d.use_button.click()
    qtbot.waitUntil(lambda: not d.busy)
    assert d.previous_button.isEnabled() and not d.next_button.isEnabled()
