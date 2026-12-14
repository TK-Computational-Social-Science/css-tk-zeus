"""Is everything ready for a real run? Run this first, from the folder that holds your .env.

    python examples/check_setup.py                       # the TK models (tk-*)
    python examples/check_setup.py tk-mistral gemini-flash bifrost:vllm/Qwen3.8-27B

1. .env and the keys (values are never printed)   2. the gateway answers
3. each model name is served right now           4. one tiny real call per model (a few tokens)
"""
import os
import sys
import tempfile
import time
from pathlib import Path

import zeus
from zeus.config import load_dotenv

HERE = Path(__file__).resolve().parent
names = sys.argv[1:] or ["tk-mistral", "tk-qwen", "tk-gemma", "tk-deepseek"]
models_file = "models.yaml" if Path("models.yaml").exists() else str(HERE.parent / "models.yaml")

print(f"1. settings  (.env: {'found' if Path('.env').exists() else 'NOT found in ' + os.getcwd()}; models: {models_file})")
load_dotenv()
for var in ["BIFROST_BASE_URL", "BIFROST_VIRTUAL_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY"]:
    print(f"   {var:<22} {'set' if os.environ.get(var) else '-'}")

print("2. gateway")
try:
    served = zeus.list_models("bifrost", models_file)
    print(f"   ok: Bifrost lists {len(served)} model(s)")
except Exception as e:  # noqa: BLE001
    print(f"   NO: {e}")
    print("   -> on the TK network or VPN? BIFROST_BASE_URL and BIFROST_VIRTUAL_KEY in .env?")

print("3. model names")
rows = zeus.check_models(names, models_file)

print("4. one real call per model")
run = zeus.start_run(HERE / "phoneless_schools" / "study.yaml", root=tempfile.mkdtemp(), run_id="check",
                     models=models_file, max_calls=len(names))
ok_all = True
for r in rows:
    if not r["ok"]:
        ok_all = False
        continue
    t = time.time()
    try:
        rec = zeus.chat(run, r["model"], [{"role": "user", "content": "Reply with only the number 2."}],
                        stage="check")
        out = str(rec["output"]).strip().replace("\n", " ")
        print(f"   ok  {r['model']:<28} {time.time() - t:5.1f} s  answer: {out[-40:]!r}")
    except Exception as e:  # noqa: BLE001
        ok_all = False
        print(f"   NO  {r['model']:<28} {e}")
print("\nREADY" if ok_all else "\nNOT READY: fix the lines marked NO (see the setup guide on the docs site)")
sys.exit(0 if ok_all else 1)
