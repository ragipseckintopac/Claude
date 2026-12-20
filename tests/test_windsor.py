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
def test_upload_images_sends_action_and_account(client, tmp_path):
    a = tmp_path / "a.jpg"
    a.write_bytes(b"A")
    responses.post(ACTIONS_URL, json={"data": {"links": [{"url": "https://w/a.jpg"}]}})
    assert client.upload_images([a]) == ["https://w/a.jpg"]
    req = responses.calls[0].request
    assert req.headers["Content-Type"].startswith("multipart/form-data")
    assert b'name="action"' in req.body and b"upload_image" in req.body
    assert b'name="account"' in req.body and b"ACC" in req.body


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


@responses.activate
def test_upload_sends_one_file_per_request(client, tmp_path):
    a, b = tmp_path / "a.jpg", tmp_path / "b.jpg"
    a.write_bytes(b"A")
    b.write_bytes(b"B")
    responses.post(ACTIONS_URL, json={"url": "https://w/a.jpg"})
    responses.post(ACTIONS_URL, json={"url": "https://w/b.jpg"})
    assert client.upload_images([a, b]) == ["https://w/a.jpg", "https://w/b.jpg"]
    assert len(responses.calls) == 2
    for call in responses.calls:
        assert call.request.body.count(b'name="file"') == 1


@responses.activate
def test_2xx_with_error_body_raises(client):
    responses.post(ACTIONS_URL, json={"success": False, "error": "Media expired"})
    with pytest.raises(WindsorError) as e:
        client.create_post(["https://x/1.jpg"], "c")
    assert "Media expired" in str(e.value)


@responses.activate
def test_timeout_and_5xx_are_ambiguous_4xx_is_not(client):
    responses.post(ACTIONS_URL, body=requests.Timeout())
    responses.post(ACTIONS_URL, status=502, body="bad gateway")
    responses.post(ACTIONS_URL, status=400, json={"error": "x"})
    flags = []
    for _ in range(3):
        with pytest.raises(WindsorError) as e:
            client.create_post(["https://x/1.jpg"], "c")
        flags.append(e.value.ambiguous)
    assert flags == [True, True, False]


@responses.activate
def test_errors_never_contain_api_key(tmp_path):
    c = WindsorClient("SECRETKEY", "ACC")
    responses.post(ACTIONS_URL, body=requests.ConnectionError("https://connectors.windsor.ai/?api_key=SECRETKEY"))
    responses.post(ACTIONS_URL, status=500, body="api_key=SECRETKEY")
    for _ in range(2):
        with pytest.raises(WindsorError) as e:
            c.create_post(["https://x/1.jpg"], "c")
        assert "SECRETKEY" not in str(e.value)


@responses.activate
def test_upload_link_repeated_in_result_text_counts_once(client, tmp_path):
    a = tmp_path / "a.jpg"
    a.write_bytes(b"A")
    responses.post(
        ACTIONS_URL,
        json={
            "result": "Uploaded 1 image for Instagram: https://w/a.jpg",
            "data": {"urls": ["https://w/a.jpg"]},
        },
    )
    assert client.upload_images([a]) == ["https://w/a.jpg"]


@responses.activate
def test_upload_prefers_data_over_result_text(client, tmp_path):
    a = tmp_path / "a.jpg"
    a.write_bytes(b"A")
    responses.post(
        ACTIONS_URL,
        json={
            "result": "Uploaded. See https://windsor.ai/documentation/x",
            "data": {"links": [{"url": "https://w/a.jpg"}]},
        },
    )
    assert client.upload_images([a]) == ["https://w/a.jpg"]


@responses.activate
def test_upload_sends_empty_params_field(client, tmp_path):
    a = tmp_path / "a.jpg"
    a.write_bytes(b"A")
    responses.post(ACTIONS_URL, json={"data": {"url": "https://w/a.jpg"}})
    client.upload_images([a])
    body = responses.calls[0].request.body
    assert b'name="params"' in body and b"{}" in body


@responses.activate
def test_upload_same_link_under_two_keys_counts_once(client, tmp_path):
    a = tmp_path / "a.jpg"
    a.write_bytes(b"A")
    responses.post(ACTIONS_URL, json={"result": "ok", "data": {"urls": ["https://w/a.jpg"], "links": ["https://w/a.jpg"]}})
    assert client.upload_images([a]) == ["https://w/a.jpg"]


@responses.activate
def test_upload_prefers_url_key_over_other_links(client, tmp_path):
    a = tmp_path / "a.jpg"
    a.write_bytes(b"A")
    responses.post(
        ACTIONS_URL,
        json={"result": "ok", "data": {"files": [{"url": "https://w/a.jpg", "preview": "https://w/a-thumb.jpg"}]}},
    )
    assert client.upload_images([a]) == ["https://w/a.jpg"]


@responses.activate
def test_upload_ambiguous_error_shows_response(client, tmp_path):
    a = tmp_path / "a.jpg"
    a.write_bytes(b"A")
    responses.post(ACTIONS_URL, json={"data": {"first": "https://w/1.jpg", "second": "https://w/2.jpg"}})
    with pytest.raises(WindsorError) as e:
        client.upload_images([a])
    assert "second" in str(e.value)
