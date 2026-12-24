"""Ara programlar."""
import pytest
import requests
import responses

from instapaylas.addons.providers import PROVIDERS, get_provider
from instapaylas.windsor import WindsorClient, WindsorError

URL = "https://onboard.windsor.ai/api/common/ds-accounts"
ROWS = [
    {"datasource": "instagram", "account_name": "seckinbutika", "account_id": "instagram__178"},
    {"datasource": "instagram", "account_name": "diger", "account_id": 99},
    {"datasource": "facebook", "account_name": "x", "account_id": "5"},
]


def test_registry():
    p = get_provider("windsor")
    assert PROVIDERS["windsor"] is p and p.name == "Windsor.ai"
    assert p.key_help and p.key_url.startswith("https://") and p.signup_url.startswith("https://")
    with pytest.raises(KeyError):
        get_provider("yok")


def test_client_is_existing_windsor_client():
    c = get_provider("windsor").client("K", "7")
    assert isinstance(c, WindsorClient) and (c.api_key, c.account_id) == ("K", "7")


@responses.activate
@pytest.mark.parametrize("body", [ROWS, {"data": ROWS}])
def test_list_accounts(body):
    responses.get(URL, json=body)
    got = get_provider("windsor").list_accounts("K")
    assert [(a.id, a.name) for a in got] == [("178", "seckinbutika"), ("99", "diger")]
    assert responses.calls[0].request.params == {"datasource": "instagram", "api_key": "K"}


@responses.activate
def test_empty():
    responses.get(URL, json=[])
    assert get_provider("windsor").list_accounts("K") == []


@responses.activate
@pytest.mark.parametrize("kw", [
    dict(status=401, json={"error": "bad GIZLI"}),
    dict(status=500, body="GIZLI"),
    dict(body=requests.ConnectionError("url?api_key=GIZLI")),
    dict(body="<html>GIZLI"),
    dict(json={"tuhaf": 1}),
    dict(json=[1, 2]),
])
def test_errors_hide_key(kw):
    responses.get(URL, **kw)
    with pytest.raises(WindsorError) as e:
        get_provider("windsor").list_accounts("GIZLI")
    assert "GIZLI" not in str(e.value)
    assert e.value.__cause__ is None and (e.value.__context__ is None or e.value.__suppress_context__)
