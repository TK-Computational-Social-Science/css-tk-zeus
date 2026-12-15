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
