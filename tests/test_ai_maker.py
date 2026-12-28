import io
import json

import pytest
from PIL import Image

from instapaylas.addons.ai import maker as mod
from instapaylas.addons.ai.accounts import AiAccounts
from instapaylas.addons.ai.cutout import AiError
from instapaylas.addons.ai.maker import AiMaker, Request
from instapaylas.addons.ai.scenes import SCENES
from instapaylas.addons.ai.services import Result
from instapaylas.addons.studio.store import StudioStore
from instapaylas.storage import data_dir

BY_KEY = {s.key: s for s in SCENES}


class FakeCut:
    def __init__(self, is_ready=True):
        self.is_ready = is_ready

    def ready(self):
        return self.is_ready

    def mask(self, img):
        m = Image.new("L", img.size, 0)
        m.paste(255, (img.width // 4, img.height // 4, img.width * 3 // 4, img.height * 3 // 4))
        return m


@pytest.fixture
def calls(monkeypatch):
    seen = []

    def edit(firm, key, jpeg, prompt, ratio, session, **kw):
        seen.append(("edit", firm, key, jpeg, prompt, ratio, kw))
        return Result(Image.new("RGB", (800, 1000), "green"), .04)

    def draw(account_id, key, prompt, ratio, session):
        seen.append(("draw", account_id, key, prompt, ratio))
        return Image.new("RGB", (816, 1024), "green")
    monkeypatch.setattr(mod, "edit_photo", edit)
    monkeypatch.setattr(mod, "draw_scene", draw)
    return seen


@pytest.fixture
def photo(tmp_path):
    path = tmp_path / "foto.jpg"
    exif = Image.Exif()
    exif[0x0112] = 6  # yan çekilmiş
    exif.get_ifd(0x8825)[1] = "N"  # konum
    Image.new("RGB", (3000, 2000), "red").save(path, exif=exif)
    return path


@pytest.fixture
def maker():
    return AiMaker(AiAccounts(), StudioStore(), cut=FakeCut())


def req(photo, scene="krem", provider="free", ratio="4:5", **kw):
    return Request(photo, kw.get("turns", 0), BY_KEY[scene], ratio, kw.get("note", ""), provider)


def raws():
    return sorted(p.name for p in (data_dir() / "ai").glob("*.jpg"))


def test_free_studio_scene_makes_no_request(maker, photo, calls):
    made = maker.make(req(photo))
    assert calls == [] and made.cost is None
    with Image.open(made.raw) as img:
        assert img.size == (1080, 1350)


def test_free_scene_never_sends_photo(maker, photo, calls):
    maker.accounts.save("cloudflare", "CF", account_id="a" * 32)
    maker.make(req(photo, "sokak", note="özel not"))
    assert len(calls) == 1 and calls[0][:3] == ("draw", "a" * 32, "CF")
    assert not any(isinstance(x, bytes) for x in calls[0])


def test_free_quota_not_spent_when_cut_fails(maker, photo, calls):
    maker.accounts.save("cloudflare", "CF", account_id="a" * 32)
    maker.cut.mask = lambda img: Image.new("L", img.size, 0)
    with pytest.raises(AiError, match="ayrılamadı"):
        maker.make(req(photo, "sokak"))
    assert calls == []


def test_paid_sends_upright_photo_without_exif_gps(maker, photo, calls):
    maker.accounts.save("google", "AIzaX")
    made = maker.make(req(photo, "butik", "google", note="çiçek koy"))
    _, firm, key, jpeg, prompt, ratio, _ = calls[0]
    with Image.open(io.BytesIO(jpeg)) as sent:
        assert sent.size == (1365, 2048) and not sent.getexif()
        assert "icc_profile" not in sent.info
    assert (firm, key, ratio, made.cost) == ("google", "AIzaX", "4:5", .04) and "çiçek koy" in prompt
    maker.make(req(photo, "butik", "google", turns=1))
    with Image.open(io.BytesIO(calls[1][3])) as sent:
        assert sent.size == (2048, 1365)


def test_openrouter_model_and_ratio(maker, photo, calls):
    maker.accounts.save("openrouter", "sk-or-1", model="x/y", ratios="1:1,4:5")
    maker.make(req(photo, "butik", "openrouter"))
    maker.make(req(photo, "butik", "openrouter", ratio="9:16"))
    assert [c[6] for c in calls] == [{"model": "x/y", "send_ratio": True}, {"model": "x/y", "send_ratio": False}]


def test_missing_key_is_told_before_request(maker, photo, calls, vault):
    maker.accounts.save("google", "AIzaX")
    vault._given.data.clear()
    with pytest.raises(AiError, match="[Aa]nahtar"):
        maker.make(req(photo, "butik", "google"))
    assert calls == []


def test_result_is_on_disk_before_return(maker, photo, calls):
    maker.accounts.save("google", "AIzaX")
    made = maker.make(req(photo, "butik", "google"))
    assert made.raw.is_file() and made.raw.name.endswith(".yeni.jpg")


def test_disk_full_after_paid_result_is_told(maker, photo, calls, monkeypatch):
    maker.accounts.save("google", "AIzaX")

    def full(*a):
        raise OSError(28, "dolu")
    monkeypatch.setattr(mod, "save_jpeg", full)
    with pytest.raises(AiError, match="diske yazılamadı.*[Üü]cret") as e:
        maker.make(req(photo, "butik", "google"))
    assert e.value.unsure
    with pytest.raises(AiError) as e:
        maker.make(req(photo))
    assert "cret" not in str(e.value)


def test_folder_checked_before_paying(maker, photo, calls):
    maker.accounts.save("google", "AIzaX")
    (data_dir() / "ai").write_text("klasör değil", encoding="utf-8")
    with pytest.raises(AiError):
        maker.make(req(photo, "butik", "google"))
    assert calls == []


def test_unreadable_photo(maker, tmp_path, calls):
    bad = tmp_path / "b.jpg"
    bad.write_text("x", encoding="utf-8")
    with pytest.raises(AiError, match="açılamadı"):
        maker.make(req(bad))


def test_keep_makes_editable_image(maker, photo, calls):
    for ratio, crop in (("4:5", "4:5"), ("1:1", "1:1"), ("9:16", "4:5")):
        path = maker.keep(maker.make(req(photo, ratio=ratio)).raw)
        source, recipe = maker.store.info(path)
        assert source.is_file() and source.parent == data_dir() / "ai" and not source.name.endswith(".yeni.jpg")
        assert recipe.feed.ratio == crop and path in maker.store.list()


def test_keep_twice_gives_same_image(maker, photo):
    raw = maker.make(req(photo)).raw
    assert maker.keep(raw) == maker.keep(raw) and len(maker.store.list()) == 1


def test_keep_failure_leaves_raw_recoverable(maker, photo, monkeypatch):
    raw = maker.make(req(photo)).raw

    def full(*a):
        raise OSError(28, "dolu")
    monkeypatch.setattr(maker.store, "add", full)
    with pytest.raises(AiError):
        maker.keep(raw)
    assert raw.is_file()


def test_discard(maker, photo):
    raw = maker.make(req(photo)).raw
    maker.discard(raw)
    assert raws() == []


def test_clean_recovers_results_left_by_a_crash(maker, photo):
    maker.make(req(photo))
    fresh = AiMaker(AiAccounts(), StudioStore(), cut=FakeCut())
    fresh.clean()
    assert len(fresh.store.list()) == 1 and not any(".yeni." in n for n in raws())


def test_clean_keeps_used_and_everything_if_unreadable(maker, photo):
    used, unused = maker.keep(maker.make(req(photo)).raw), maker.keep(maker.make(req(photo)).raw)
    source = maker.store.info(used)[0]
    maker.store.delete(unused)
    note = used.with_suffix(".json")
    text = note.read_text(encoding="utf-8")
    note.write_text("{bozuk", encoding="utf-8")
    maker.clean()
    assert len(raws()) == 2 and note.read_text(encoding="utf-8") == "{bozuk"
    note.write_text(text)
    maker.clean()
    assert raws() == [source.name]


def test_needs(maker):
    assert maker.needs(BY_KEY["krem"], "free") == ""
    assert "Cloudflare" in maker.needs(BY_KEY["sokak"], "free")
    maker.accounts.save("cloudflare", "CF", account_id="a" * 32)
    assert maker.needs(BY_KEY["sokak"], "free") == ""
    assert maker.needs(BY_KEY["sokak"], "google") != ""
    maker.accounts.save("google", "AIzaX")
    assert maker.needs(BY_KEY["krem"], "google") == ""


def test_exit_while_keeping_never_loses_result(maker, photo, monkeypatch):
    raw = maker.make(req(photo)).raw

    class Exit(BaseException):
        pass

    def die(*a):
        raise Exit
    with monkeypatch.context() as m, pytest.raises(Exit):
        m.setattr(maker.store, "add", die)
        maker.keep(raw)
    fresh = AiMaker(AiAccounts(), StudioStore(), cut=FakeCut())
    assert fresh.clean() == 1 and len(fresh.store.list()) == 1


def test_exit_after_store_but_before_rename_makes_no_copy(maker, photo):
    raw = maker.make(req(photo)).raw
    kept = maker.keep(raw)
    source = maker.store.info(kept)[0]
    source.replace(raw)
    fresh = AiMaker(AiAccounts(), StudioStore(), cut=FakeCut())
    assert fresh.clean() == 0
    assert fresh.store.list() == [kept] and source.is_file() and not raw.exists()
