"""Tickets: what lets the site's pages call the studio's Gemini service on Cloud Run (paperwing/service.py).

The site's API (Vercel) hands a signed-in editor a ticket for one film: a JWT that the storage service account signs
with its own Google-held key (IAM Credentials signBlob, as the media links are signed; no secret is stored anywhere).
The service checks it against that account's public keys (Google publishes them) and that it names the service, has
not expired and says which film it is for. So the service needs no shared secret, the browser calls it directly (its
CORS preflight carries no credentials, which Cloud Run's own IAM check would refuse), and only a visitor with the studio
password can get one: the view password cannot spend.

Standard library plus `requests` (the site's function has only that): RS256 is checked here with Python's own big
integers (PKCS #1 v1.5, SHA-256).
"""
from __future__ import annotations

import base64
import hashlib
import json
import secrets
import threading
import time

AUDIENCE = "paperwing-api"
LIFETIME = 20 * 60  # a ticket works for 20 minutes; the pages ask for a new one before it runs out
MAX_LIFETIME = 3600
SKEW = 120  # seconds of clock difference allowed between the site and the service
JWK_URL = "https://www.googleapis.com/service_accounts/v1/jwk/{}"
# DER prefix of a SHA-256 DigestInfo (RFC 8017, 9.2 note 1)
SHA256_INFO = bytes.fromhex("3031300d060960864801650304020105000420")


class TicketError(Exception):
    pass


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def unb64url(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def issue(signer, service_account: str, area: str, film: str, now: float | None = None,
          lifetime: int = LIFETIME, role: str = "edit") -> tuple[str, int]:
    """A ticket for one film -> (token, expiry in epoch seconds). signer(bytes) -> RSA-SHA256 signature (gcs
    Credentials.sign: the storage service account's own key)."""
    t = int(now if now is not None else time.time())
    claims = {"iss": service_account, "aud": AUDIENCE, "iat": t, "exp": t + lifetime, "role": role, "area": area,
              "film": film, "jti": secrets.token_hex(8)}
    head = b64url(json.dumps({"alg": "RS256", "typ": "JWT"}, separators=(",", ":")).encode())
    body = b64url(json.dumps(claims, separators=(",", ":")).encode())
    signing_input = f"{head}.{body}".encode("ascii")
    return f"{head}.{body}.{b64url(signer(signing_input))}", claims["exp"]


def rsa_verify(n: int, e: int, message: bytes, signature: bytes) -> bool:
    """RSASSA-PKCS1-v1_5 with SHA-256."""
    k = (n.bit_length() + 7) // 8
    if len(signature) != k:
        return False
    s = int.from_bytes(signature, "big")
    if s >= n:
        return False
    em = pow(s, e, n).to_bytes(k, "big")
    t = SHA256_INFO + hashlib.sha256(message).digest()
    if k < len(t) + 11:
        return False
    expected = b"\x00\x01" + b"\xff" * (k - len(t) - 3) + b"\x00" + t
    return secrets.compare_digest(em, expected)


def jwk_numbers(jwk: dict) -> tuple[int, int]:
    return int.from_bytes(unb64url(jwk["n"]), "big"), int.from_bytes(unb64url(jwk["e"]), "big")


class PublicKeys:
    """The service account's published keys (Google rotates them), fetched when a ticket's signature matches none of
    the ones held, at most once a minute."""

    def __init__(self, service_account: str, fetch=None, min_refresh: float = 60):
        self.service_account = service_account
        self.min_refresh = min_refresh
        self._fetch = fetch or self._get
        self._keys: list[tuple[int, int]] = []
        self._at = 0.0
        self._lock = threading.Lock()

    def _get(self) -> list[dict]:
        import requests
        r = requests.get(JWK_URL.format(self.service_account), timeout=10)
        r.raise_for_status()
        return r.json().get("keys") or []

    def keys(self, refresh: bool = False) -> list[tuple[int, int]]:
        with self._lock:
            if self._keys and not (refresh and time.time() - self._at >= self.min_refresh):
                return self._keys
            got = [jwk_numbers(k) for k in self._fetch() if k.get("kty") == "RSA" and k.get("n") and k.get("e")]
            self._keys, self._at = got, time.time()
            return got


def verify(token: str, keys: PublicKeys, service_account: str, now: float | None = None) -> dict:
    """The ticket's claims, or TicketError saying why it is not accepted."""
    try:
        head_b64, body_b64, sig_b64 = token.split(".")
        head = json.loads(unb64url(head_b64))
        claims = json.loads(unb64url(body_b64))
        sig = unb64url(sig_b64)
    except (ValueError, TypeError):
        raise TicketError("not a ticket")
    if head.get("alg") != "RS256" or not isinstance(claims, dict):
        raise TicketError("not a ticket")
    message = f"{head_b64}.{body_b64}".encode("ascii")
    ok = any(rsa_verify(n, e, message, sig) for n, e in keys.keys())
    if not ok:  # perhaps a key Google added since the keys were fetched
        ok = any(rsa_verify(n, e, message, sig) for n, e in keys.keys(refresh=True))
    if not ok:
        raise TicketError("the ticket's signature does not match the studio's keys")
    t = time.time() if now is None else now
    if claims.get("iss") != service_account or claims.get("aud") != AUDIENCE:
        raise TicketError("the ticket is not for this service")
    exp, iat = claims.get("exp"), claims.get("iat")
    if not isinstance(exp, int) or not isinstance(iat, int) or exp - iat > MAX_LIFETIME:
        raise TicketError("the ticket has no valid lifetime")
    if t > exp + SKEW:
        raise TicketError("the ticket has expired: reload the page")
    if iat > t + SKEW:
        raise TicketError("the ticket is not valid yet")
    if claims.get("role") != "edit" or not claims.get("area") or not claims.get("film"):
        raise TicketError("the ticket does not let its holder make anything")
    return claims


__all__ = ["AUDIENCE", "LIFETIME", "PublicKeys", "TicketError", "issue", "rsa_verify", "verify"]
