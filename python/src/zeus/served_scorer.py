"""Our own served scorers (not chat models), called and logged the way every Zeus call is.

A scorer is a trained classifier behind a small service (tools/scorer_service.py) that speaks
the OpenAI chat format: the text to score is the user message, and the content of the answer is

    {"p": [0.73, 0.24, 0.03], "classes": ["bad", "ok", "great"], "scorer": "idea grader v1"}

So a scorer has a name in models.yaml like any model (provider "scorer", its URL in
ZEUS_SCORER_URL), its calls are logged in calls.jsonl, and a text that was scored once is not sent
again. The model name "mock" gives made-up probabilities offline, for trying things out.
zeus/idea_grader.py and zeus/citation_predictor.py use this module; no step of the pipeline does.
"""
from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path

from .config import load_dotenv, load_models


def mock_scores(text: str, classes: list[str]) -> dict:
    """Made-up probabilities that depend only on the text (offline runs and tests)."""
    h = hashlib.sha256(text.encode("utf-8")).digest()
    w = [1 + h[i % len(h)] for i in range(len(classes))]
    return {"p": [round(x / sum(w), 4) for x in w], "classes": list(classes), "scorer": "mock"}


def parse_scores(content) -> dict:
    """The scores in a service answer. Raises ValueError when it is not what a scorer returns."""
    try:
        d = json.loads(content) if isinstance(content, str) else content
    except ValueError:
        raise ValueError("the answer is not JSON") from None
    p = d.get("p") if isinstance(d, dict) else None
    if not isinstance(p, list) or len(p) < 2 or not all(isinstance(x, (int, float)) and x >= 0 for x in p):
        raise ValueError("no probabilities in the answer")
    if abs(sum(p) - 1) > 0.02:
        raise ValueError(f"the probabilities sum to {sum(p):.3f}, not 1")
    classes = d.get("classes") or [str(i) for i in range(len(p))]
    if len(classes) != len(p):
        raise ValueError("classes and probabilities differ in number")
    return {"p": [float(x) for x in p], "classes": [str(c) for c in classes], "scorer": str(d.get("scorer") or "")}


def score_texts(model: str, texts: list[str], stage: str, mock_classes: list[str], out_dir=None, models=None,
                env_file=".env", run=None) -> list[dict]:
    """One result per text: {"p", "classes", "scorer", "error", "call_id"}. A failed call has p None
    and the error; it is never guessed. With `run` (a Zeus run) the calls are logged in that run's
    calls.jsonl, like every other call of the run, and count towards its limit of calls."""
    if model == "mock":
        return [{**mock_scores(t, mock_classes), "error": None, "call_id": None} for t in texts]
    from .llm import AllCallsFailed, chat_many, resolve_model
    from .run import Run
    if run is None:
        load_dotenv(env_file)
    cfg = run.models if run is not None else models if isinstance(models, dict) else load_models(models)
    resolve_model(cfg, model)                    # an unknown name is the caller's mistake: raise

    def failed(error: str, call_id=None) -> dict:
        return {"p": None, "classes": None, "scorer": None, "error": error, "call_id": call_id}

    with tempfile.TemporaryDirectory(prefix="zeus_scorer_") as tmp:
        if run is None:
            d = Path(out_dir) if out_dir else Path(tmp)
            d.mkdir(parents=True, exist_ok=True)
        log = run if run is not None else Run(d, {"study_id": stage}, cfg, workers=4)
        try:
            recs = chat_many(log, [dict(model=model, messages=[{"role": "user", "content": t}], stage=stage)
                                   for t in texts], raise_if_all_failed=False)
        except (AllCallsFailed, ConnectionError) as e:
            return [failed(str(e)) for _ in texts]
    out = []
    for r in recs:
        if r["status"] != "ok":
            out.append(failed(str(r.get("error") or "the call failed"), r.get("call_id")))
            continue
        try:
            out.append({**parse_scores(r["output"]), "error": None, "call_id": r.get("call_id")})
        except ValueError as e:
            out.append(failed(str(e), r.get("call_id")))
    return out
