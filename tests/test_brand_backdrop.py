"""Yapay zekâ arka planı: tek istek, mağazanın yazıları gitmez, ödenmiş sonuç kaybolmaz."""
import pytest
from PIL import Image

from instapaylas.addons.ai.accounts import AiAccounts
from instapaylas.addons.ai.cutout import AiError
from instapaylas.addons.ai.services import Result
from instapaylas.addons.brand import backdrop as mod
from instapaylas.addons.brand.backdrop import Backdrops, backdrop_prompt
from instapaylas.addons.brand.kit import Brand
from instapaylas.addons.brand.message import TOPICS

BRAND = Brand("Gizli Butik", "#43132f", "#fff7f4", "#e2472f", line="0532 111 22 33")


@pytest.fixture
def calls(monkeypatch):
    made = []

    def draw(firm, key, prompt, ratio, session, **kw):
        made.append((firm, key, prompt, ratio, kw))
        return Result(Image.new("RGB", (108, 192), "red"), 0.04)

    def scene(account_id, key, prompt, ratio, session):
        made.append(("cloudflare", key, prompt, ratio, {"account": account_id}))
        return Image.new("RGB", (108, 192), "blue")
    monkeypatch.setattr(mod, "draw_image", draw)
    monkeypatch.setattr(mod, "draw_scene", scene)
    return made


@pytest.fixture
def back(calls):
    accounts = AiAccounts()
    accounts.save("google", "AIzaGIZLI")
    accounts.save("cloudflare", "cf-GIZLI", account_id="a" * 32)
    accounts.save("openrouter", "sk-or-GIZLI", model="x/y", ratios="1:1,9:16")
    return Backdrops(accounts)


@pytest.mark.parametrize("topic", TOPICS)
def test_prompt_has_no_shop_text(topic):
    text = backdrop_prompt(topic, BRAND)
    for word in ("Gizli", "Butik", "0532", *topic.sample.top.split(), *topic.sample.big.split()):
        assert word not in text
    for needed in ("#43132f", "#fff7f4", "#e2472f", topic.scene, "No text", "no logo", "No people"):
        assert needed in text


def test_one_request_per_call_and_saved(back, calls):
    made = back.make(TOPICS[0], BRAND, "google")
    assert [c[:2] + c[3:] for c in calls] == [("google", "AIzaGIZLI", "9:16", {})]
    assert (made.cost, made.paid) == (0.04, True)
    assert Image.open(made.path).size == (108, 192)
    assert back.list() == [made.path]


def test_cloudflare_is_free(back, calls):
    made = back.make(TOPICS[0], BRAND, "cloudflare")
    assert calls[0][4] == {"account": "a" * 32}
    assert (made.cost, made.paid) == (None, False)


def test_openrouter_uses_chosen_model(back, calls):
    back.make(TOPICS[0], BRAND, "openrouter")
    assert calls[0][4] == {"model": "x/y", "send_ratio": True}


def test_firms_are_the_added_accounts(back):
    assert set(back.firms()) == {"google", "cloudflare", "openrouter"}
    assert Backdrops(None).firms() == []


def test_newest_first_and_delete(back):
    made = [back.make(TOPICS[0], BRAND, "google").path for _ in range(3)]
    assert set(back.list()) == set(made) and len(back.list()) == 3
    assert back.list() == sorted(made, key=lambda p: p.stat().st_mtime_ns, reverse=True)
    back.delete(made[0])
    assert made[0] not in back.list()
    outside = back.root.parent / "x.jpg"
    outside.write_bytes(b"x")
    back.delete(outside)
    assert outside.exists()


def test_folder_checked_before_paying(back, calls):
    back.root.parent.mkdir(parents=True, exist_ok=True)
    back.root.write_text("klasör değil", encoding="utf-8")
    with pytest.raises(AiError, match="diski kontrol et"):
        back.make(TOPICS[0], BRAND, "google")
    assert calls == []


@pytest.mark.parametrize("firm, unsure", [("google", True), ("cloudflare", False)])
def test_disk_full_after_paying_is_unsure(back, monkeypatch, firm, unsure):
    def full(*_):
        raise OSError("dolu")
    monkeypatch.setattr(mod, "save_jpeg", full)
    with pytest.raises(AiError, match="diskte yer aç") as e:
        back.make(TOPICS[0], BRAND, firm)
    assert e.value.unsure is unsure and back.list() == []


def test_missing_key_is_told(back, calls):
    with pytest.raises(AiError, match="kasada bulunamadı"):
        back.make(TOPICS[0], BRAND, "openai")
    assert calls == []
