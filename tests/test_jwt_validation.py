from __future__ import annotations

import base64

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from feide_login_core.jwt_validation import IDTokenValidationError, validate_id_token

_PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_JWK: dict[str, object] = {
    **jwt.algorithms.RSAAlgorithm.to_jwk(_PRIVATE_KEY.public_key(), as_dict=True),
    "kid": "test-kid",
}
_CLAIMS = {"sub": "user-123", "iss": "https://issuer.example", "aud": "client-1", "nonce": "n1"}


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _validate(token: str, jwks: dict[str, object], *, expected_nonce: str = "n1") -> str:
    return validate_id_token(
        id_token=token,
        jwks=jwt.PyJWKSet.from_dict(jwks),
        issuer="https://issuer.example",
        audience="client-1",
        expected_nonce=expected_nonce,
    ).sub


def test_validate_id_token_with_rsa_jwk() -> None:
    token = jwt.encode(_CLAIMS, _PRIVATE_KEY, algorithm="RS256", headers={"kid": "test-kid"})

    assert _validate(token, {"keys": [_JWK]}) == "user-123"


def test_validate_id_token_nonce_mismatch_fails() -> None:
    token = jwt.encode(_CLAIMS, _PRIVATE_KEY, algorithm="RS256", headers={"kid": "test-kid"})

    with pytest.raises(IDTokenValidationError):
        _ = _validate(token, {"keys": [_JWK]}, expected_nonce="wrong")


def test_validate_id_token_rejects_hs256() -> None:
    secret = b"a-symmetric-secret-that-is-at-least-32-bytes"
    jwk = {"kty": "oct", "kid": "test-kid", "k": _b64url(secret)}
    token = jwt.encode(_CLAIMS, secret, algorithm="HS256", headers={"kid": "test-kid"})

    with pytest.raises(IDTokenValidationError):
        _ = _validate(token, {"keys": [jwk]})
