"""gena, 18 December 2026: GLM for everything upper-level, Gemma for reading. The tag of a call decides which model answers it."""
import json
import os
import subprocess
import sys

from .conftest import ROOT
from .test_map_wiki import folder  # noqa: F401

DRIVER = '''
import json
import lit_search as LS
seen = []
def fake(system, prompt, max_tokens, model=None):
    seen.append([model or LS.TEXT_MODEL, max_tokens]); return '{"ok": 1}', "stop"
LS._scicloud = fake
for tag in ("wiki_read", "dream_ideas", "dream_ideas1", "explain_code", "explain_discussion", "revcats_causes", "wiki_sum_look", "wiki_sum"):
    LS.ask("s", "p " + tag, tag, max_tokens=10000)
again = LS.ask("s", "p dream_ideas", "dream_ideas", max_tokens=10000)
print("RESULT", json.dumps({"seen": seen, "again": again[1], "calls": len(seen)}))
'''


def test_upper_level_calls_go_to_glm_and_reading_to_gemma(folder):  # noqa: F811
    (folder / "driver.py").write_text(DRIVER)
    env = dict(os.environ, HOME=str(folder), MAP_ENGINES="glm", MAP_TEXT_MODEL="vllm/nvidia/Gemma-4-26B-A4B-NVFP4", MAP_UPPER_MODEL="scicloud/glm-5.3",
               MAP_GLM_PER_MIN="6000", MAP_UPPER_PER_MIN="6000", SCICLOUD_API_KEY="not-a-key", PYTHONPATH=str(ROOT / "python" / "src"))
    out = subprocess.run([sys.executable, "driver.py"], cwd=folder, capture_output=True, text=True, env=env, timeout=120)
    got = json.loads([x for x in out.stdout.splitlines() if x.startswith("RESULT ")][-1][7:])
    G, R = ["scicloud/glm-5.3", 30000], ["vllm/nvidia/Gemma-4-26B-A4B-NVFP4", 10000]       # GLM thinks: three times the room
    assert got["seen"] == [R, G, G, R, G, G, R, G]
    assert got["again"] == "scicloud/glm-5.3" and got["calls"] == 8                         # a second ask is answered from the cache, by the model that wrote it
