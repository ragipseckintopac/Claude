import json
from urllib.parse import parse_qs, urlparse

import pytest
import requests
import responses

from instapaylas.windsor import ACTIONS_URL, WindsorClient, WindsorError


@pytest.fixture
def client():
    return WindsorClient("KEY", "ACC")


def _body(call):
    return json.loads(call.request.body)


@responses.activate
def test_create_post_single_uses_image_post(client):
    responses.post(ACTIONS_URL, json={"data": {"id": "M1"}})
    result = client.create_post(["https://x/1.jpg"], "c")
    call = responses.calls[0]
    assert _body(call) == {
        "action": "create_image_post",
        "account": "ACC",
        "params": {"image_url": "https://x/1.jpg", "caption": "c"},
    }
    assert parse_qs(urlparse(call.request.url).query)["api_key"] == ["KEY"]
    assert result == {"data": {"id": "M1"}}


@responses.activate
def test_create_post_many_uses_carousel(client):
    responses.post(ACTIONS_URL, json={"ok": True})
    urls = ["https://x/1.jpg", "https://x/2.jpg", "https://x/3.jpg"]
    client.create_post(urls, "c")
    body = _body(responses.calls[0])
    assert body["action"] == "create_carousel_post"
    assert body["params"]["image_urls"] == urls
    assert body["params"]["caption"] == "c"


@responses.activate
def test_upload_images_returns_urls_in_order(client, tmp_path):
    a, b = tmp_path / "a.jpg", tmp_path / "b.jpg"
    a.write_bytes(b"A")
    b.write_bytes(b"B")
    responses.post(
        ACTIONS_URL,
        json={"data": {"links": [{"url": "https://w/a.jpg"}, {"url": "https://w/b.jpg"}]}},
    )
    assert client.upload_images([a, b]) == ["https://w/a.jpg", "https://w/b.jpg"]
    req = responses.calls[0].request
    assert req.headers["Content-Type"].startswith("multipart/form-data")
    body = req.body
    assert b'name="action"' in body and b"upload_image" in body
    assert b'name="account"' in body and b"ACC" in body
    assert body.count(b'name="file"') == 2


@responses.activate
def test_upload_count_mismatch_raises(client, tmp_path):
    a = tmp_path / "a.jpg"
    a.write_bytes(b"A")
    responses.post(ACTIONS_URL, json={"data": {}})
    with pytest.raises(WindsorError):
        client.upload_images([a])


@responses.activate
def test_http_error_raises_windsor_error(client):
    responses.post(ACTIONS_URL, status=400, json={"error": "Invalid token"})
    with pytest.raises(WindsorError) as e:
        client.create_post(["https://x/1.jpg"], "c")
    assert "Invalid token" in str(e.value)


@responses.activate
def test_timeout_raises_windsor_error(client):
    responses.post(ACTIONS_URL, body=requests.Timeout())
    with pytest.raises(WindsorError) as e:
        client.create_post(["https://x/1.jpg"], "c")
    assert "Windsor'a ulaşılamadı" in str(e.value)
