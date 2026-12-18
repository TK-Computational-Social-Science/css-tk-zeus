"""The login of the pages and the API (step 2.7), for deployments without a proxy that has one (the
Portainer stacks). One user and a PBKDF2 hash of the password; the password itself is never stored.

    zeus-lab hash-password                  # asks twice, prints pbkdf2:<iterations>:<salt>:<hash>
    ZEUS_UI_USER=zeus ZEUS_UI_PASSWORD_HASH=pbkdf2:... zeus-lab serve

A browser signs in on /login and gets a session cookie (HMAC-signed, HttpOnly, 12 hours; a new password ends
every session). Scripts send HTTP basic auth, as before. /api/health, /login and the static files stay open.
The hash has no $ signs, so it can go into a Compose or Portainer variable as it is.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import time
from pathlib import Path
from urllib.parse import parse_qs, quote

from starlette.requests import Request

ITERATIONS = 600_000
COOKIE = "zeus_session"
SESSION_S = 12 * 3600
OPEN_PATHS = {"/api/health", "/login", "/favicon.ico"}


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


def _signer(password_hash: str) -> bytes:
    """The cookie key: from the password hash and the deployment's secret key, so a new password (or a new
    secret key) signs everyone out."""
    return hashlib.sha256(("zeus-lab-session\n" + password_hash + "\n" +
                           os.environ.get("ZEUS_LAB_SECRET_KEY", "")).encode()).digest()


def make_session(user: str, password_hash: str, now: float | None = None) -> str:
    expires = int((time.time() if now is None else now) + SESSION_S)
    body = f"{user}:{expires}"
    sig = hmac.new(_signer(password_hash), body.encode(), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f"{body}:{sig}".encode()).decode()


def read_session(cookie: str | None, password_hash: str, now: float | None = None) -> str | None:
    """The signed-in user, or None."""
    if not cookie:
        return None
    try:
        user, expires, sig = base64.urlsafe_b64decode(cookie.encode()).decode().rsplit(":", 2)
    except (ValueError, UnicodeDecodeError):
        return None
    good = hmac.new(_signer(password_hash), f"{user}:{expires}".encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, good) or int(expires) < (time.time() if now is None else now):
        return None
    return user


def _safe_next(target: str | None) -> str:
    return target if target and target.startswith("/") and not target.startswith("//") else "/"


def add_login(app, user: str | None = None, password_hash: str | None = None) -> bool:
    """Put the login in front of every path but OPEN_PATHS and /static when a hash is given (or
    ZEUS_UI_PASSWORD_HASH is set). Returns whether it did."""
    from fastapi.templating import Jinja2Templates
    from starlette.responses import RedirectResponse, Response

    templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

    user = user or os.environ.get("ZEUS_UI_USER") or "zeus"
    password_hash = password_hash or os.environ.get("ZEUS_UI_PASSWORD_HASH")
    if not password_hash:
        return False

    def basic_ok(header: str) -> bool:
        if not header.lower().startswith("basic "):
            return False
        try:
            name, _, password = base64.b64decode(header[6:]).decode("utf-8").partition(":")
        except (ValueError, UnicodeDecodeError):
            return False
        return hmac.compare_digest(name, user) and check_password(password, password_hash)

    def login_page(request: Request, error: str | None = None, status: int = 200, next_url: str = "/"):
        return templates.TemplateResponse(request, "login.html", {"error": error, "next": next_url, "user": user},
                                          status_code=status)

    @app.get("/login", include_in_schema=False)
    def login_form(request: Request, next: str = "/"):          # noqa: A002 (the query parameter's name)
        return login_page(request, next_url=_safe_next(next))

    @app.post("/login", include_in_schema=False)
    async def login_submit(request: Request):
        form = {k: v[0] for k, v in parse_qs((await request.body()).decode("utf-8")).items()}
        target = _safe_next(form.get("next"))
        if hmac.compare_digest(form.get("username", ""), user) and check_password(form.get("password", ""), password_hash):
            resp = RedirectResponse(target, status_code=303)
            resp.set_cookie(COOKIE, make_session(user, password_hash), max_age=SESSION_S, httponly=True,
                            samesite="lax", secure=request.url.scheme == "https")
            return resp
        return login_page(request, "Wrong user name or password.", 401, target)

    @app.post("/logout", include_in_schema=False)
    def logout():
        resp = RedirectResponse("/login", status_code=303)
        resp.delete_cookie(COOKIE)
        return resp

    @app.middleware("http")
    async def require_login(request, call_next):
        path = request.url.path
        if path in OPEN_PATHS or path.startswith("/static/"):
            return await call_next(request)
        signed_in = read_session(request.cookies.get(COOKIE), password_hash)
        if signed_in or basic_ok(request.headers.get("authorization", "")):
            request.state.user = signed_in or user
            return await call_next(request)
        if path.startswith("/api/") or request.method != "GET":
            return Response("login required", status_code=401,
                            headers={"WWW-Authenticate": 'Basic realm="Zeus Lab"'})
        target = path + (f"?{request.url.query}" if request.url.query else "")
        return RedirectResponse(f"/login?next={quote(target)}", status_code=303)
    return True


add_basic_auth = add_login          # the name of the first version
