"""The scripts that build a memory map (tools/map_build): what can be checked without a model or the network."""
import re
import runpy
import shutil
import subprocess
import sys

import pytest

from .conftest import ROOT

BUILD = ROOT / "tools" / "map_build"
SCRIPTS = ["lit_search.py", "map_evidence.py", "build_map.py", "check_map.py"]
SCOPES = sorted((BUILD / "scopes").glob("*.py"))


def test_every_scope_defines_what_the_scripts_read():
    used = set()
    for s in SCRIPTS:
        code = (BUILD / s).read_text(encoding="utf-8")
        compile(code, s, "exec")                                   # it is valid Python
        used |= set(re.findall(r"\bSC\.([A-Z_]+)", code))
    assert len(used) > 15 and len(SCOPES) == 3
    for f in SCOPES:
        scope = runpy.run_path(str(f))
        assert not used - set(scope), f"{f.name} lacks {sorted(used - set(scope))}"
        assert scope["NAME"] == f.stem and (ROOT / "memory_maps" / f.stem / "evidence.json").is_file()
        assert set(scope["CLAIM_TITLES"]) == set(scope["CLAIMS"]) and scope["SECTIONS"]
        re.compile(scope["CORE"])


@pytest.mark.parametrize("scope", SCOPES, ids=lambda f: f.stem)
def test_the_pages_of_a_map_are_what_the_build_writes_from_its_evidence(scope, tmp_path):
    """build_map.py uses no model: from the evidence.json of a map it must give that map's pages, byte for byte.
    (README.md is written by tools/map_readme.py afterwards, and brief.md comes from the search.)"""
    the_map = ROOT / "memory_maps" / scope.stem
    (tmp_path / "memory_map").mkdir()
    shutil.copy(BUILD / "build_map.py", tmp_path)
    shutil.copy(scope, tmp_path / "scope.py")
    shutil.copy(the_map / "evidence.json", tmp_path / "memory_map")
    out = subprocess.run([sys.executable, "build_map.py"], cwd=tmp_path, capture_output=True, text=True)
    assert out.returncode == 0 and "MAP_PAGES" in out.stdout, out.stderr[-500:]
    pages = ["contested.md", "gaps.md", "designs.md"] + sorted(f"sections/{p.name}" for p in (the_map / "sections").glob("*.md"))
    assert len(pages) >= 8
    for p in pages:
        assert (tmp_path / "memory_map" / p).read_bytes() == (the_map / p).read_bytes(), f"{scope.stem}/{p}"
    built = {f"sections/{p.name}" for p in (tmp_path / "memory_map" / "sections").glob("*.md")}
    assert built == {p for p in pages if p.startswith("sections/")}


HICCUP = '''
import concurrent.futures as cf, json, sys, time
import lit_search as LS


class NoWait:
    def wait(self):
        pass


LS.TH["text"] = NoWait()
back_at = time.time() + float(sys.argv[1])


def service(system, prompt, max_tokens):
    if time.time() < back_at:
        raise RuntimeError("HTTP 500: Connection error")
    return "[1]", "stop"


LS._scicloud = service
with cf.ThreadPoolExecutor(8) as ex:
    got = list(ex.map(lambda i: LS.ask("s", f"p{i}", "t")[0], range(8)))
print("RESULT", json.dumps({"answered": sum(1 for g in got if g), "stopped": LS._ABORT[0]}))
'''


@pytest.mark.parametrize("down_for, waits, answered, stopped", [
    (0.3, 6, 8, False),        # a hiccup: eight parallel calls fail in the same instant, the next try succeeds
    (3.0, 6, 8, False),        # an outage longer than one rest of the model: the calls wait and go on
    (1000, 1, 0, True),        # the service stays down: the run stops and says so
], ids=["hiccup", "outage", "down"])
def test_a_short_failure_of_the_text_model_does_not_end_a_run(down_for, waits, answered, stopped, tmp_path):
    """On 16 December 2026 eight parallel calls failed in one second; that counted as three failures in a row, the only
    model was put aside for ten minutes and the search stopped with 1,650 candidates unjudged."""
    import json
    import os
    shutil.copy(BUILD / "lit_search.py", tmp_path)
    shutil.copy(SCOPES[0], tmp_path / "scope.py")
    (tmp_path / "driver.py").write_text(HICCUP)
    env = dict(os.environ, HOME=str(tmp_path), MAP_ENGINES="glm", MAP_RETRY_PAUSE="0.2", MAP_GLM_FAIL_SPAN="0.5",
               MAP_GLM_REST="1", MAP_GLM_WAITS=str(waits), SCICLOUD_API_KEY="not-a-key")
    out = subprocess.run([sys.executable, "driver.py", str(down_for)], cwd=tmp_path, capture_output=True, text=True, env=env, timeout=120)
    line = [x for x in out.stdout.splitlines() if x.startswith("RESULT ")]
    assert out.returncode == 0 and line, out.stderr[-800:]
    assert json.loads(line[-1][7:]) == {"answered": answered, "stopped": stopped}, out.stdout[-1500:]
