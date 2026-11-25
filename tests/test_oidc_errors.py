from __future__ import annotations

import json
from collections.abc import Mapping

import pytest
import requests

from feide_login_core.oidc import OIDCClient, OIDCError


class _FakeResponse:
    status_code: int
    _payload: object
    text: str

    def __init__(self, status_code: int, payload: object) -> None:
        self.status_code = status_code
        self._payload = payload
        self.text = str(payload)

    def json(self) -> object:
        return self._payload


def test_discover_configuration_non_200_raises_oidc_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_get(url: str, timeout: float) -> _FakeResponse:
        _ = url
        _ = timeout
        return _FakeResponse(500, {"error": "boom"})

    monkeypatch.setattr(requests, "get", fake_get)

    client = OIDCClient(
        issuer="https://issuer",
        client_id="cid",
        client_secret="csec",
        redirect_uri="http://localhost/callback",
    )

    with pytest.raises(OIDCError):
        _ = client.discover_configuration()


def test_userinfo_non_object_json_raises_value_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_get(
        url: str, headers: Mapping[str, str] | None = None, timeout: float | None = None
    ) -> _FakeResponse:
        _ = headers
        _ = timeout
        if url.endswith("/.well-known/openid-configuration"):
            return _FakeResponse(
                200,
                {
                    "authorization_endpoint": "https://issuer/auth",
                    "token_endpoint": "https://issuer/token",
                    "jwks_uri": "https://issuer/jwks",
                    "userinfo_endpoint": "https://issuer/userinfo",
                },
            )
        if url.endswith("/userinfo"):
            return _FakeResponse(200, ["not", "a", "dict"])
        if url.endswith("/jwks"):
            return _FakeResponse(200, {"keys": []})
        raise AssertionError(f"unexpected GET: {url}")

    monkeypatch.setattr(requests, "get", fake_get)

    client = OIDCClient(
        issuer="https://issuer",
        client_id="cid",
        client_secret="csec",
        redirect_uri="http://localhost/callback",
    )

    with pytest.raises(ValueError):
        _ = client.userinfo(access_token="opaque-token")


def _client_with_jwks_text(monkeypatch: pytest.MonkeyPatch, jwks_text: str) -> OIDCClient:
    def fake_get(url: str, timeout: float) -> _FakeResponse:
        _ = timeout
        if url.endswith("/.well-known/openid-configuration"):
            return _FakeResponse(
                200,
                {
                    "authorization_endpoint": "https://issuer/auth",
                    "token_endpoint": "https://issuer/token",
                    "jwks_uri": "https://issuer/jwks",
                    "userinfo_endpoint": "https://issuer/userinfo",
                },
            )
        if url.endswith("/jwks"):
            resp = _FakeResponse(200, None)
            resp.text = jwks_text
            return resp
        raise AssertionError(f"unexpected GET: {url}")

    monkeypatch.setattr(requests, "get", fake_get)
    return OIDCClient(
        issuer="https://issuer",
        client_id="cid",
        client_secret="csec",
        redirect_uri="http://localhost/callback",
    )


def test_fetch_jwks_returns_parsed_key_set(monkeypatch: pytest.MonkeyPatch) -> None:
    jwks_text = json.dumps({"keys": [{"kid": "k1", "kty": "oct", "k": "c2VjcmV0"}]})
    client = _client_with_jwks_text(monkeypatch, jwks_text)

    assert client.fetch_jwks()["k1"].key_id == "k1"


@pytest.mark.parametrize(
    "jwks_text",
    ["<html>not json</html>", '["not", "an", "object"]', '{"keys": []}', '{"no": "keys"}'],
)
def test_fetch_jwks_invalid_set_raises_oidc_error(
    monkeypatch: pytest.MonkeyPatch, jwks_text: str
) -> None:
    client = _client_with_jwks_text(monkeypatch, jwks_text)

    with pytest.raises(OIDCError):
        _ = client.fetch_jwks()
