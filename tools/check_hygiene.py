"""Checks every tracked file for things that must not be in this public repository (used by CI).

    python tools/check_hygiene.py      # exit 1 and a list of problems, or "hygiene ok"

- no file over 1 MB, and no data files (.npy, .npz, .parquet, .pdf, .pkl, .pickle), outside a
  folder named fixtures/: data belongs in the data store, not in git
- no IPv4 address (only 127.0.0.1, 0.0.0.0 and the documentation ranges 192.0.2.x, 198.51.100.x,
  203.0.113.x): machines are named, not addressed; addresses go into .env and the private docs
- no key values: "sk-..." keys anywhere, an "api_key" with a value in YAML or JSON (a reference such as
  $NAME or env:NAME is fine), a filled-in *KEY / *TOKEN / *SECRET / *PASSWORD variable in a .env file
  (.env.example included)

A four-part version number (major.minor.patch.build) looks like an address too. An exception needs a
line in ALLOW below, with the reason.
"""
import re
import subprocess
import sys
from pathlib import Path

MAX_BYTES = 1_000_000
DATA_SUFFIXES = {".npy", ".npz", ".parquet", ".pdf", ".pkl", ".pickle"}
ALLOW: dict[str, str] = {}          # path -> reason

IPV4 = re.compile(r"(?<![\w.])(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})(?![\w.])")
OK_ADDRESSES = {"127.0.0.1", "0.0.0.0"}
DOC_RANGES = ("192.0.2.", "198.51.100.", "203.0.113.")
SK_KEY = re.compile(r"\bsk-[A-Za-z0-9_-]{20,}")
API_KEY_VALUE = re.compile(r"""(?i)["']?\bapi[_-]?key["']?\s*[:=]\s*["']?([^\s"',#}]+)""")
ENV_SECRET = re.compile(r"(?i)^\s*(?:export\s+)?\w*(?:KEY|TOKEN|SECRET|PASSWORD)\w*\s*=\s*['\"]?([^\s'\"#]+)")


def in_fixtures(path: str) -> bool:
    return "fixtures" in Path(path).parts


def problems_in(path: str) -> list[str]:
    p = Path(path)
    if path in ALLOW or not p.is_file():
        return []
    out = []
    if not in_fixtures(path):
        if p.stat().st_size > MAX_BYTES:
            out.append(f"{path}: {p.stat().st_size:,} bytes (over 1 MB; data belongs in the data store)")
        if p.suffix.lower() in DATA_SUFFIXES:
            out.append(f"{path}: data file type {p.suffix} (belongs in the data store)")
    raw = p.read_bytes()
    if b"\0" in raw[:8192]:
        return out                                   # binary: only size and type are checked
    text = raw.decode("utf-8", errors="replace")
    is_yaml_json = p.suffix.lower() in {".yaml", ".yml", ".json"}
    is_env = p.name.startswith(".env")
    for n, line in enumerate(text.splitlines(), 1):
        for m in IPV4.finditer(line):
            addr = m.group(0)
            if all(int(g) <= 255 for g in m.groups()) and addr not in OK_ADDRESSES \
                    and not addr.startswith(DOC_RANGES):
                out.append(f"{path}:{n}: IPv4 address (name the machine; the address goes into .env)")
        if SK_KEY.search(line):
            out.append(f"{path}:{n}: looks like an API key (sk-...)")
        if is_yaml_json:
            m = API_KEY_VALUE.search(line)
            if m and not m.group(1).startswith(("$", "${", "null", "~", "env:")):
                out.append(f"{path}:{n}: api_key with a value (read keys from the environment)")
        if is_env and ENV_SECRET.search(line):
            out.append(f"{path}:{n}: a key, token or password with a value in a .env file")
    return out


def main() -> int:
    files = subprocess.run(["git", "ls-files", "-z"], capture_output=True, check=True).stdout
    problems = [pr for f in files.decode("utf-8").split("\0") if f for pr in problems_in(f)]
    if problems:
        print("hygiene problems:\n  " + "\n  ".join(problems))
        return 1
    print("hygiene ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
