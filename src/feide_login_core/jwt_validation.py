"""JWT validation for Feide ID tokens.

Feide ID tokens are JWTs. Access tokens from the initial login flow are opaque
and must not be decoded as JWTs.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import cast

import jwt

from feide_login_core.json_utils import require_json_object

# Feide signs tokens with RS256. Never take the algorithm from the (unverified)
# token header: that allows algorithm confusion attacks, such as an HS256 token
# signed with the public key as the HMAC secret.
ALLOWED_ALGORITHMS = ["RS256"]


class IDTokenValidationError(RuntimeError):
    pass


class AccessTokenValidationError(RuntimeError):
    pass


@dataclass(frozen=True)
class IDTokenClaims:
    raw: Mapping[str, object]

    @property
    def sub(self) -> str:
        return str(self.raw.get("sub", ""))

    @property
    def nonce(self) -> str | None:
        val = self.raw.get("nonce")
        return str(val) if val is not None else None


def _select_jwk(jwks: jwt.PyJWKSet, kid: str) -> jwt.PyJWK:
    """Find the signing key for `kid` in the provider's JWK Set.

    The returned PyJWK is bound to one algorithm, so jwt.decode() rejects tokens
    whose header claims a different one.
    """
    try:
        return jwks[kid]
    except KeyError as exc:
        raise IDTokenValidationError(f"No usable JWK for kid={kid}") from exc


def validate_id_token(
    *,
    id_token: str,
    jwks: jwt.PyJWKSet,
    issuer: str,
    audience: str,
    expected_nonce: str,
) -> IDTokenClaims:
    """Validate and decode an ID token.

    - verifies signature (JWKS)
    - checks issuer, audience
    - checks expiry
    - checks nonce
    """
    try:
        header = jwt.get_unverified_header(id_token)
    except Exception as exc:
        raise IDTokenValidationError("Invalid JWT header") from exc

    header_obj = require_json_object(cast(object, header), error="JWT header is not a JSON object")
    kid_val = header_obj.get("kid")
    if not isinstance(kid_val, str) or not kid_val:
        raise IDTokenValidationError("ID token missing 'kid' header")

    jwk = _select_jwk(jwks, kid_val)

    try:
        claims = jwt.decode(
            id_token,
            jwk,
            algorithms=ALLOWED_ALGORITHMS,
            issuer=issuer,
            audience=audience,
        )
    except Exception as exc:
        raise IDTokenValidationError("ID token validation failed") from exc

    claims = require_json_object(
        cast(object, claims), error="ID token claims are not a JSON object"
    )
    nonce = claims.get("nonce")
    if nonce != expected_nonce:
        raise IDTokenValidationError("Nonce mismatch")

    return IDTokenClaims(raw=claims)


def validate_access_token(
    *,
    token: str,
    jwks: jwt.PyJWKSet,
    issuer: str,
    audience: str,
) -> Mapping[str, object]:
    """Validate and decode a JWT access token."""
    try:
        header = jwt.get_unverified_header(token)
    except Exception as exc:
        raise AccessTokenValidationError("Invalid JWT header") from exc

    header_obj = require_json_object(cast(object, header), error="JWT header is not a JSON object")
    kid_val = header_obj.get("kid")
    if not isinstance(kid_val, str) or not kid_val:
        raise AccessTokenValidationError("Access token missing 'kid' header")

    jwk = _select_jwk(jwks, kid_val)

    try:
        claims = jwt.decode(
            token,
            jwk,
            algorithms=ALLOWED_ALGORITHMS,
            issuer=issuer,
            audience=audience,
        )
    except Exception as exc:
        raise AccessTokenValidationError("Access token validation failed") from exc

    return require_json_object(
        cast(object, claims), error="Access token claims are not a JSON object"
    )
