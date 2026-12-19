"""CORE client (https://core.ac.uk): open-access full texts by DOI. Port of R/core.R.

The key is read from .core_key in the work folder, else CORE_API_KEY. Without a key CORE is skipped.
"""
from __future__ import annotations

import datetime as dt
import time

import requests

from . import s2, util
from .util import message

BASE = "https://api.core.ac.uk/v3"


def api_key() -> str:
    return util.key(".core_key", "CORE_API_KEY", s2.FOLDER)


def available() -> bool:
    return bool(api_key())


def search(q: str, limit: int = 40, tries: int = 5) -> list:
    k = api_key()
    for i in range(1, tries + 1):
        util.rate_gate("core")
        try:
            r = requests.get(BASE + "/search/works/", params=dict(q=q, limit=limit),
                             headers={"Authorization": f"Bearer {k}"}, timeout=120)
        except requests.RequestException:
            time.sleep(5)
            continue
        if r.status_code == 200:
            return r.json().get("results") or []
        if r.status_code in (429, 500, 502, 503, 504):
            wait = 5 * 2 ** (i - 1)
            until = r.headers.get("x-ratelimit-retry-after")
            if until:
                try:
                    wait = (dt.datetime.strptime(until[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc)
                            - dt.datetime.now(dt.timezone.utc)).total_seconds() + 1
                except ValueError:
                    pass
            time.sleep(min(max(wait, 2), 60))
            continue
        raise RuntimeError(f"CORE HTTP {r.status_code}: {r.text[:200].replace(k, '[key]')}")
    raise RuntimeError("CORE: gave up after repeated rate limiting")


def fulltexts(dois, min_chars: int = 5000) -> dict:
    """DOI -> text (10 DOIs per request), the longest copy; texts under min_chars are dropped."""
    if not available():
        return {}
    dois = [d for d in dict.fromkeys(str(d).lower() for d in dois if not util.na(d)) if '"' not in d]
    out = {}
    for k in range(0, len(dois), 10):
        chunk = dois[k:k + 10]
        try:
            res = search(" OR ".join(f'doi:"{d}"' for d in chunk), limit=40)
        except Exception as e:              # noqa: BLE001
            message("  CORE request failed: ", e)
            res = []
        for x in res:
            d = (x.get("doi") or "").lower()
            t = x.get("fullText") or ""
            if d in chunk and len(t) >= min_chars and len(t) > len(out.get(d, "")):
                out[d] = t
    return out
