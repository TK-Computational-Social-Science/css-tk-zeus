"""A login for the pages and the API (step 2.7) when no proxy in front of them has one, as in a Portainer
stack (deploy/portainer). HTTP basic auth against a PBKDF2 hash; the password itself is never stored.

    zeus-lab hash-password                  # asks twice, prints pbkdf2:<iterations>:<salt>:<hash>
    ZEUS_UI_USER=zeus ZEUS_UI_PASSWORD_HASH=pbkdf2:... zeus-lab serve

The hash has no $ signs, so it can go into a Compose or Portainer variable as it is. /api/health stays open
for health checks (it shows only the number of runs).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets

ITERATIONS = 600_000
OPEN_PATHS = {"/api/health"}


def hash_password(password: str, iterations: int = ITERATIONS, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), iterations)
    return f"pbkdf2:{iterations}:{salt}:{digest.hex()}"


def check_password(password: str, stored: str) -> bool:
    try:
        scheme, iterations, salt, _ = stored.split(":")
        if scheme != "pbkdf2":
            return False
        return hmac.compare_digest(hash_password(password, int(iterations), salt), stored)
    except ValueError:
        return False


def add_basic_auth(app, user: str | None = None, password_hash: str | None = None) -> bool:
    """Put a login in front of every path but OPEN_PATHS when a hash is given (or ZEUS_UI_PASSWORD_HASH is
    set). Returns whether it did."""
    from starlette.responses import Response

    user = user or os.environ.get("ZEUS_UI_USER") or "zeus"
    password_hash = password_hash or os.environ.get("ZEUS_UI_PASSWORD_HASH")
    if not password_hash:
        return False

    @app.middleware("http")
    async def basic_auth(request, call_next):
        if request.url.path in OPEN_PATHS:
            return await call_next(request)
        header = request.headers.get("authorization", "")
        if header.lower().startswith("basic "):
            try:
                name, _, password = base64.b64decode(header[6:]).decode("utf-8").partition(":")
            except (ValueError, UnicodeDecodeError):
                name, password = "", ""
            if hmac.compare_digest(name, user) and check_password(password, password_hash):
                return await call_next(request)
        return Response("login required", status_code=401, headers={"WWW-Authenticate": 'Basic realm="Zeus Lab"'})
    return True
