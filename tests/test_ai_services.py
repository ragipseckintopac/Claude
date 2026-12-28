import base64
import io
import json
import logging
import traceback

import pytest
import requests
import responses
from PIL import Image

from instapaylas.addons.ai import services
from instapaylas.addons.ai.cutout import AiError
from instapaylas.addons.ai.services import check, draw_scene, edit_photo, openrouter_models

KEY = "sk-GIZLI-anahtar"
ACCOUNT = "0123456789abcdef0123456789abcdef"
GOOGLE = "https://generativelanguage.googleapis.com/v1beta/models/gemini-nano-banana-3:generateContent"
OPENAI = "https://api.openai.com/v1/images/edits"
ROUTER = "https://openrouter.ai/api/v1/images"
CLOUD = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/ai/run/@cf/black-forest-labs/flux-2-klein-4b"
URLS = {"google": GOOGLE, "openai": OPENAI, "openrouter": ROUTER}


def png(size=(64, 80), color="red"):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()


def good(firm, b64=None):
    b64 = b64 or png()
    if firm == "google":
        return {"candidates": [{"content": {"parts": [
            {"thought": True, "inlineData": {"data": png(color="blue")}}, {"text": "işte"},
            {"inlineData": {"mimeType": "image/png", "data": b64}}]}}]}
    if firm == "cloudflare":
        return {"result": {"image": b64}, "success": True}
    return {"data": [{"b64_json": b64}], "usage": {"cost": .04}}


def edit(firm, **kw):
    return edit_photo(firm, KEY, b"JPEG", "istem", "4:5", requests.Session(), **kw)


def only_call():
    assert len(responses.calls) == 1
    r = responses.calls[0].request
    assert KEY not in r.url
    return r


@responses.activate
def test_google_request():
    responses.post(GOOGLE, json=good("google"))
    out = edit("google")
    r = only_call()
    body = json.loads(r.body)
    assert r.headers["x-goog-api-key"] == KEY
    assert body["contents"][0]["parts"] == [
        {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(b"JPEG").decode()}}, {"text": "istem"}]
    assert body["generationConfig"] == {"responseModalities": ["TEXT", "IMAGE"],
                                        "imageConfig": {"aspectRatio": "4:5", "imageSize": "2K"}}
    assert out.image.size == (64, 80) and out.image.getpixel((5, 5)) == (255, 0, 0) and out.cost is None


@responses.activate
def test_openai_request():
    responses.post(OPENAI, json=good("openai"))
    assert edit("openai").image.size == (64, 80)
    r = only_call()
    assert r.headers["Authorization"] == f"Bearer {KEY}"
    for part in (b'name="model"\r\n\r\ngpt-image-2.6-sunburst', b'name="quality"\r\n\r\nhigh',
                 b'name="size"\r\n\r\n1024x1280', b'name="output_format"\r\n\r\njpeg', b'name="prompt"', b"JPEG"):
        assert part in r.body


@responses.activate
@pytest.mark.parametrize("send_ratio", [True, False])
def test_openrouter_request(send_ratio):
    responses.post(ROUTER, json=good("openrouter"))
    out = edit("openrouter", model="x/y", send_ratio=send_ratio)
    r = only_call()
    body = json.loads(r.body)
    assert r.headers["Authorization"] == f"Bearer {KEY}" and body["model"] == "x/y"
    assert body.get("aspect_ratio") == ("4:5" if send_ratio else None) and "4:5" in body["prompt"]
    assert body["input_references"] == [{"type": "image_url", "image_url": {
        "url": "data:image/jpeg;base64," + base64.b64encode(b"JPEG").decode()}}]
    assert out.cost == .04


@responses.activate
def test_cloudflare_draws_empty_scene():
    responses.post(CLOUD, json=good("cloudflare"))
    assert draw_scene(ACCOUNT, KEY, "boş", "9:16", requests.Session()).size == (64, 80)
    r = only_call()
    assert r.headers["Authorization"] == f"Bearer {KEY}"
    assert b'name="prompt"' in r.body and b"filename" not in r.body
    assert b"576" in r.body and b"1024" in r.body


@responses.activate
def test_bad_account_id():
    for bad in ("", "abc", ACCOUNT + "/../x", ACCOUNT[:-1] + "ğ"):
        with pytest.raises(AiError, match="[Hh]esap kimliği"):
            draw_scene(bad, KEY, "boş", "1:1", requests.Session())
    assert not responses.calls


@responses.activate
@pytest.mark.parametrize("key", ["ğğğ", "a b", "a\nb", ""])
def test_unusable_key_is_never_sent(key):
    with pytest.raises(AiError) as e:
        edit_photo("google", key, b"J", "i", "1:1", requests.Session())
    assert not responses.calls and (not key or key not in str(e.value))


# --- hatalar ---
CASES = [
    (401, {}, "geçersiz", False), (403, {}, "geçersiz", False), (402, {}, "[Bb]akiye", False),
    (429, {}, "sınır", False), (400, {}, "kabul etmedi", False), (404, {}, "model", False),
    (302, {}, "kabul etmedi", False),
    (408, {}, "[Üü]cret", True), (500, {}, "[Üü]cret", True), (503, {}, "[Üü]cret", True),
    (200, "bozuk", "[Üü]cret", True), (200, {}, "işlemedi", False),
]


@responses.activate
@pytest.mark.parametrize("firm", list(URLS))
@pytest.mark.parametrize("status,body,text,unsure", CASES)
def test_status_errors(firm, status, body, text, unsure):
    responses.post(URLS[firm], status=status, headers={"Location": "https://kotu.example/"} if status == 302 else {},
                   **({"body": body} if isinstance(body, str) else {"json": body}))
    with pytest.raises(AiError, match=text) as e:
        edit(firm)
    assert e.value.unsure is unsure and len(responses.calls) == 1


@responses.activate
@pytest.mark.parametrize("firm,status,body,text", [
    ("google", 400, {"error": {"details": [{"reason": "API_KEY_INVALID"}]}}, "geçersiz"),
    ("google", 400, {"error": {"status": "FAILED_PRECONDITION"}}, "faturalandırma"),
    ("google", 200, {"promptFeedback": {"blockReason": "SAFETY"}}, "işlemedi"),
    ("openai", 429, {"error": {"code": "insufficient_quota"}}, "[Bb]akiye"),
    ("openai", 400, {"error": {"code": "billing_hard_limit_reached"}}, "[Bb]akiye"),
    ("openai", 400, {"error": {"code": "moderation_blocked"}}, "işlemedi"),
    ("openai", 403, {"error": {"message": "organization must be verified"}}, "doğrula"),
])
def test_specific_errors(firm, status, body, text):
    responses.post(URLS[firm], status=status, json=body)
    with pytest.raises(AiError, match=text):
        edit(firm)


@responses.activate
def test_cloudflare_daily_limit():
    responses.post(CLOUD, status=429, json={"errors": [{"code": 3036}]})
    with pytest.raises(AiError, match="Bugünkü ücretsiz hak"):
        draw_scene(ACCOUNT, KEY, "boş", "1:1", requests.Session())


@responses.activate
def test_cloudflare_never_mentions_cost():
    responses.post(CLOUD, status=500)
    with pytest.raises(AiError) as e:
        draw_scene(ACCOUNT, KEY, "boş", "1:1", requests.Session())
    assert "cret yaz" not in str(e.value) and not e.value.unsure


@responses.activate
@pytest.mark.parametrize("exc", [requests.ReadTimeout(KEY), requests.ConnectionError(KEY),
                                 requests.exceptions.ChunkedEncodingError(KEY)])
def test_lost_answer_is_unsure(exc):
    responses.post(GOOGLE, body=exc)
    with pytest.raises(AiError, match="[Üü]cret") as e:
        edit("google")
    assert e.value.unsure and len(responses.calls) == 1


def test_no_internet_is_not_unsure(monkeypatch):
    s = requests.Session()
    s.trust_env = False
    monkeypatch.setitem(services.EDIT_URLS, "google", "http://127.0.0.1:9/x")
    with pytest.raises(AiError, match="[İi]nternet") as e:
        edit_photo("google", KEY, b"J", "i", "1:1", s)
    assert not e.value.unsure


@responses.activate
def test_errors_never_contain_key(caplog):
    caplog.set_level(logging.DEBUG, "instapaylas")
    responses.post(GOOGLE, body=requests.ConnectionError(KEY))
    responses.post(OPENAI, status=401, json={"error": {"code": KEY, "message": f"Incorrect API key: {KEY}"}})
    for firm in ("google", "openai"):
        with pytest.raises(AiError) as e:
            edit(firm)
        text = "".join(traceback.format_exception(e.value))
        assert KEY not in text and e.value.__context__ is None
    assert KEY not in caplog.text


@responses.activate
def test_huge_or_broken_image(monkeypatch):
    responses.post(GOOGLE, json=good("google", base64.b64encode(b"resim degil").decode()))
    with pytest.raises(AiError) as e:
        edit("google")
    assert e.value.unsure
    monkeypatch.setattr(services, "MAX_PIXELS", 1000)
    responses.replace(responses.POST, GOOGLE, json=good("google"))
    with pytest.raises(AiError):
        edit("google")


# --- anahtar denemesi ---
@responses.activate
@pytest.mark.parametrize("firm,url", [
    ("google", "https://generativelanguage.googleapis.com/v1beta/models"),
    ("openai", "https://api.openai.com/v1/models"),
    ("openrouter", "https://openrouter.ai/api/v1/key"),
    ("cloudflare", f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/ai/models/search"),
])
def test_check_is_free_and_told(firm, url):
    responses.get(url, json={})
    check(firm, KEY, requests.Session(), account_id=ACCOUNT)
    only_call()
    responses.replace(responses.GET, url, status=401)
    with pytest.raises(AiError, match="geçersiz"):
        check(firm, KEY, requests.Session(), account_id=ACCOUNT)
    responses.replace(responses.GET, url, status=500)
    with pytest.raises(services.CheckUnavailable) as e:
        check(firm, KEY, requests.Session(), account_id=ACCOUNT)
    assert "cret yaz" not in str(e.value)


@responses.activate
def test_openrouter_models_that_take_photos():
    def m(id_, refs, **p):
        return {"id": id_, "name": id_.upper(), "supported_parameters": {**({"input_references": refs} if refs else {}), **p}}
    responses.get("https://openrouter.ai/api/v1/images/models", json={"data": [
        m("a/yalnizca-yazi", None), m("b/foto", {"min": 0, "max": 4}),
        m("google/gemini-nano-banana-3", {"max": 14}, aspect_ratio={"type": "enum", "values": ["1:1", "4:5", "9:16"]}),
        m("c/sifir", {"max": 0}), "bozuk", {"id": 3}]})
    models = openrouter_models(requests.Session())
    assert [x.id for x in models] == ["google/gemini-nano-banana-3", "b/foto"]  # önerilen başta
    assert models[0].name == "GOOGLE/GEMINI-NANO-BANANA-3"
    assert models[0].ratios == ("1:1", "4:5", "9:16") and models[1].ratios == ()


# --- fotoğrafsız çizim ---
OPENAI_NEW = "https://api.openai.com/v1/images/generations"
NEW_URLS = {**URLS, "openai": OPENAI_NEW}


def paint(firm, **kw):
    return services.draw_image(firm, KEY, "istem", "9:16", requests.Session(), **kw)


@responses.activate
@pytest.mark.parametrize("firm", URLS)
def test_draw_image_requests(firm):
    responses.post(NEW_URLS[firm], json=good(firm))
    out = paint(firm, **({"model": "x/y", "send_ratio": True} if firm == "openrouter" else {}))
    assert out.image.getpixel((5, 5))[0] > 200
    r = only_call()
    body = json.loads(r.body)
    assert not {"input_references", "image", "images"} & set(body) and "inlineData" not in str(body)
    if firm == "google":
        assert r.headers["x-goog-api-key"] == KEY
        assert body["contents"] == [{"parts": [{"text": "istem"}]}]
        assert body["generationConfig"]["imageConfig"]["aspectRatio"] == "9:16"
    else:
        assert r.headers["Authorization"] == f"Bearer {KEY}"
    if firm == "openai":
        assert body == {"model": "gpt-image-2.6-sunburst", "prompt": "istem", "quality": "high",
                        "size": "1008x1792", "output_format": "jpeg"}
    if firm == "openrouter":
        assert (body["model"], body["aspect_ratio"], out.cost) == ("x/y", "9:16", .04)


@responses.activate
@pytest.mark.parametrize("firm", URLS)
@pytest.mark.parametrize("answer", [
    {"status": 401}, {"status": 402}, {"status": 429}, {"status": 500}, {"status": 200, "body": "bozuk"},
    {"status": 200, "json": [1]}, {"body": requests.ReadTimeout(KEY)}])
def test_draw_image_errors_match_edit(firm, answer):
    responses.post(NEW_URLS[firm], **answer)
    if firm == "openai":
        responses.post(OPENAI, **answer)
    errors = []
    for call in (paint, edit):
        with pytest.raises(AiError) as e:
            call(firm)
        errors.append((str(e.value), e.value.unsure))
    assert errors[0] == errors[1]
    assert KEY not in errors[0][0]


@responses.activate
def test_refused_drawing_does_not_talk_about_a_photo():
    responses.post(GOOGLE, json={"candidates": []})
    responses.post(OPENAI_NEW, json={"error": {"code": "moderation_blocked"}}, status=400)
    responses.post(ROUTER, json={}, status=418)
    for firm in URLS:
        with pytest.raises(AiError) as e:
            paint(firm)
        assert "fotoğraf" not in str(e.value)
