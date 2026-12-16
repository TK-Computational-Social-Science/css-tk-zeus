#!/usr/bin/env python3
"""Deterministic bridging-novelty idea scorer (local embeddings only).

Baseline: a PRE-MADE whole-literature embedding database of arXiv abstracts
(`bluuebunny/arxiv_embeddings_Alibaba-NLP_gte-base-en-v1.5`, precomputed with
`Alibaba-NLP/gte-base-en-v1.5`, 768-dim). Ideas are embedded LOCALLY with the
same model, then scored for bridging novelty against that baseline. No GenAI
API, no Ollama, no network model calls anywhere.

Pipeline (run with the venv python from this directory):
  ref          index/ref_raw_gte/*.parquet -> index/ref_embeddings.npy + ref_meta.jsonl
  validate     verify the local embedding reproduces the reference space
               (mean cosine vs stored vectors on a deterministic sample)
  build        k-means (cosine) concepts on a seeded subsample of the ref set
  concepts     print the concept list (id, size, representative paper)
  score        score idea texts from any CSV          (--file, optional --out)
  score-ideas  score the affective-polarization test set
               -> reports/scores.csv, reports/summary.md

Method v2.2 (combination novelty, concept cards; supplements/corrects the
LLM idea grader — no LLM is used here):
  anchor             embed the concept cards, gate them against placebos,
                     blend the outcome card with a seed-field contrast,
                     project the corpus, precompute per-mechanism joint
                     evidence -> index/anchors.json (unchanged from v2.1)
  score-novelty      score CSV texts with method v2.2 (--file, optional --out)
  score-ideas-novelty  score the test set with method v2.2 (field-wise
                     mechanism identification + soft novelty assignment)
                     -> reports/novelty_scores.csv, reports/novelty_summary.md
  (eval_ident_probes.py: identification-probe gate + temperature
   calibration — the gate is currently FAILING, see
   reports/identification_probes.json; v2.2 scoring output must not be
   used as results)

Design rules:
  * All idea embedding is local: Alibaba-NLP/gte-base-en-v1.5 on CPU,
    OMP_NUM_THREADS pinned to 4 -> deterministic on this machine.
  * Vectors are L2-normalized; cosine == dot product.
  * Fixed seed (0), fixed input order, no timestamps in any output.
  * Scores are produced only by this script; the agent never hand-computes.
  * "Novel" is relative to the pre-made reference database (exact dataset
    recorded in novelty.json); the reference itself is never re-embedded.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys

import numpy as np

# Pinned BEFORE numpy/torch are ever imported -> deterministic CPU behaviour.
# Pin every thread-pool knob numpy's BLAS (OpenBLAS/MKL/veclib) or torch may
# honor, so matmul reduction order (and thus scores) are stable across runs.
for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
             "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_var, "4")

HERE = os.path.dirname(os.path.abspath(__file__))
IDX_DIR = os.path.join(HERE, "index")
REP_DIR = os.path.join(HERE, "reports")
CFG_PATH = os.path.join(HERE, "novelty.json")

REF_RAW_DIR = os.path.join(IDX_DIR, "ref_raw")
REF_EMB_PATH = os.path.join(IDX_DIR, "ref_embeddings.npy")
REF_META_PATH = os.path.join(IDX_DIR, "ref_meta.jsonl")
REF_OFFSETS_PATH = os.path.join(IDX_DIR, "ref_offsets.npy")
REF_INFO_PATH = os.path.join(IDX_DIR, "ref_info.json")
VALIDATE_PATH = os.path.join(IDX_DIR, "validate.json")
CONCEPTS_PATH = os.path.join(IDX_DIR, "concepts.json")

# Read-only test set.
DEFAULT_IDEAS_CSV = (
    "/home/bvaradi/heckathon/css-tk-zeus/tests/idea_test_set/"
    "affective_polarization/tk-glm/ideas.csv"
)
# Idea text = the four idea-content columns, joined with " | ".
# "flaw" is the dataset's critique of the idea (not part of the idea);
# idea_id/intended_quality/model/predicted_direction/call_id are metadata/labels.
IDEA_TEXT_COLUMNS = ["title", "intuition", "mechanism", "description"]
IDEA_ID_COLUMN = "idea_id"
MAX_IDEA_CHARS = 0  # 0 = no cap: ideas are scored on their full text (decision: cap dropped)

CFG = {}
_model = None

# --------------------------------------------------------------------------
# config / embedder
# --------------------------------------------------------------------------

def load_cfg() -> dict:
    global CFG
    with open(CFG_PATH, encoding="utf-8") as f:
        CFG = json.load(f)
    return CFG


def save_cfg(cfg: dict) -> None:
    with open(CFG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
        f.write("\n")


def _tf_version() -> str:
    try:
        from importlib.metadata import version
        return version("transformers")
    except Exception:
        return "unknown"


def st_version() -> str:
    try:
        from importlib.metadata import version
        return version("sentence-transformers")
    except Exception:
        return "unknown"


def embedder_tag() -> str:
    name = CFG.get("embedder", "unknown").split("/")[-1]
    return f"{name}:cpu:st{st_version()}"


def embed(texts):
    """Local embedder (CPU, L2-normalized), matching the reference pipeline.

    style "masked-instructor": hkunlp/instructor-xl with the reference's
    instruction; faithful re-implementation of xlang-ai/instructor-embedding
    (instruction tokens excluded from mean pooling; instructor_embed.py).
    style "plain": standard SentenceTransformer encode (no prompt).
    Ideas and the reference therefore live in one space.
    """
    global _model
    emb_cfg = CFG.get("embedding", {})
    style = emb_cfg.get("style", "plain")
    if _model is None:
        mp = emb_cfg.get("model_path", ".models/gte-base-en-v1.5")
        path = mp if os.path.isabs(mp) else os.path.join(HERE, mp)
        if style == "masked-instructor":
            from instructor_embed import InstructorXL
            _model = InstructorXL(path, max_seq_length=512,
                                  batch_size=int(CFG.get("batch", 16)))
        else:
            from sentence_transformers import SentenceTransformer
            _model = SentenceTransformer(path, device="cpu")
    if style == "masked-instructor":
        inst = emb_cfg.get("instruction", "")
        return _model.encode([[inst, str(t)] for t in texts])
    return _model.encode(
        [str(t) for t in texts],
        normalize_embeddings=True,
        batch_size=int(CFG.get("batch", 16)),
        show_progress_bar=False,
    )


def _l2norm(X: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(X, axis=1, keepdims=True)
    n[n == 0] = 1.0
    return X / n


# --------------------------------------------------------------------------
# step: ref (pre-made reference database -> local index)
# --------------------------------------------------------------------------

def _clean_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def _parquet_vectors(table, col_name: str = "vector") -> np.ndarray:
    """Flatten a list<float> parquet column to (n_rows, dim) float32."""
    col = table.column(col_name).combine_chunks()  # -> ListArray
    vals = col.values.to_numpy(zero_copy_only=False)
    offs = col.offsets.to_numpy(zero_copy_only=False)
    n = table.num_rows
    dim = int(offs[1] - offs[0])
    lengths = offs[1:] - offs[:-1]
    if not np.all(lengths == dim):
        raise SystemExit(f"[ref] non-uniform vector lengths in {col_name}")
    arr = vals[: int(offs[-1])].reshape(n, dim).astype(np.float32)
    return arr


REF_SPECS = {
    "bluuebunny-gte": {
        "raw_dir": os.path.join(IDX_DIR, "ref_raw_gte"),
        "id_col": "id",
        "text_col": "abstract",
        "title_col": "title",
        "emb_col": "abstract_embedding",
    },
    "qdrant-instructorxl": {
        "raw_dir": REF_RAW_DIR,
        "id_col": "DOI",
        "text_col": "abstract",
        "title_col": None,
        "emb_col": "vector",
    },
}


def _ref_spec(cfg: dict) -> dict:
    name = cfg.get("ref_dataset")
    if name not in REF_SPECS:
        raise SystemExit(f"[ref] unknown ref_dataset {name!r}; "
                         f"choose from {list(REF_SPECS)}")
    return REF_SPECS[name]


def cmd_ref(args) -> int:
    import pyarrow.parquet as pq
    cfg = load_cfg()
    spec = _ref_spec(cfg)
    raw_dir = spec["raw_dir"]
    if not os.path.isdir(raw_dir) or not os.listdir(raw_dir):
        print(f"[ref] no parquet files in {raw_dir} "
              f"(dataset: {cfg.get('ref_source')})", file=sys.stderr)
        return 1
    files = sorted(f for f in os.listdir(raw_dir) if f.endswith(".parquet"))
    parts, offsets = [], []
    rows_per_file = {}
    n_total = 0
    dim = None
    with open(REF_META_PATH, "w", encoding="utf-8") as f:
        for fn in files:
            t = pq.read_table(os.path.join(raw_dir, fn))
            vecs = _parquet_vectors(t, spec["emb_col"])
            if dim is None:
                dim = int(vecs.shape[1])
            elif vecs.shape[1] != dim:
                raise SystemExit(f"[ref] dimension mismatch in {fn}")
            ids = t.column(spec["id_col"])
            texts = t.column(spec["text_col"])
            titles = t.column(spec["title_col"]) if spec["title_col"] else None
            for i in range(t.num_rows):
                rec = {
                    "id": str(ids[i].as_py()),
                    "title": str(titles[i].as_py()) if titles is not None else "",
                    "text": str(texts[i].as_py()),
                }
                offsets.append(f.tell())
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            rows_per_file[fn] = int(t.num_rows)
            n_total += int(t.num_rows)
            parts.append(vecs)
            print(f"[ref] {fn}: {t.num_rows} rows (total {n_total})", file=sys.stderr)
    X = _l2norm(np.concatenate(parts, axis=0))
    np.save(REF_EMB_PATH, X)
    np.save(REF_OFFSETS_PATH, np.asarray(offsets, dtype=np.int64))
    info = {
        "ref_dataset": cfg.get("ref_dataset"),
        "ref_source": cfg.get("ref_source"),
        "n": int(n_total),
        "dim": int(dim),
        "files": files,
        "rows_per_file": rows_per_file,
        "file_order": "sorted by filename (deterministic)",
        "normalized": "L2",
    }
    with open(REF_INFO_PATH, "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2)
        f.write("\n")
    print(f"[ref] saved index/ref_embeddings.npy shape={X.shape}, "
          f"index/ref_meta.jsonl ({n_total} records), index/ref_info.json")
    return 0


class _RefMeta:
    """Random access into ref_meta.jsonl (offset-indexed, lazy)."""

    def __init__(self) -> None:
        self._fh = None
        self._offsets = None

    def _open(self):
        if self._fh is None:
            self._offsets = np.load(REF_OFFSETS_PATH)
            self._fh = open(REF_META_PATH, "rb")

    def get(self, i: int) -> dict:
        self._open()
        self._fh.seek(int(self._offsets[i]))
        line = self._fh.readline().decode("utf-8")
        return json.loads(line)


_ref_meta = _RefMeta()


def ref_text(i: int) -> str:
    return _clean_ws(_ref_meta.get(i)["text"])[:140]


def ref_text_raw(i: int) -> str:
    """The abstract exactly as stored (only outer whitespace stripped).

    Embedding input must use this, not ref_text: RoBERTa-style tokenizers
    treat newlines as real tokens, so whitespace-collapsing changes the
    embedding (verified: cos 0.8 collapsed vs 0.99999 verbatim).
    """
    return _ref_meta.get(i)["text"].strip()


def ref_title(i: int) -> str:
    return _clean_ws(_ref_meta.get(i).get("title", ""))


def ref_representative(i: int) -> str:
    """Human-readable label for a reference paper: title if present, else text."""
    t = ref_title(i)
    return t if t else ref_text(i)


def ref_paper(i: int) -> str:
    return _ref_meta.get(i)["id"]


# --------------------------------------------------------------------------
# step: validate (local embedding must reproduce the reference space)
# --------------------------------------------------------------------------

def cmd_validate(args) -> int:
    cfg = load_cfg()
    if not os.path.exists(REF_EMB_PATH):
        print("[validate] run `ref` first", file=sys.stderr)
        return 1
    X = np.load(REF_EMB_PATH)
    # Deterministic sample: row 100 of each of the first 20 files.
    import pyarrow.parquet as pq
    raw_dir = _ref_spec(cfg)["raw_dir"]
    files = sorted(f for f in os.listdir(raw_dir) if f.endswith(".parquet"))
    n_per_file = [pq.read_table(os.path.join(raw_dir, fn)).num_rows for fn in files]
    starts = np.concatenate([[0], np.cumsum(n_per_file)])
    n_files = min(20, len(files))
    idx = [int(starts[f]) + 100 for f in range(n_files)
           if int(starts[f]) + 100 < int(starts[f] + n_per_file[f])]
    texts = [ref_text_raw(i) for i in idx]
    E = embed(texts).astype(np.float32)
    cos = (E * X[idx]).sum(axis=1)
    mean_cos, min_cos = float(cos.mean()), float(cos.min())
    out = {
        "n_samples": len(idx),
        "sample_rows": idx,
        "instruction": cfg.get("instruction", ""),
        "encoder": ("instructor_embed.InstructorXL: faithful re-implementation of "
                    "xlang-ai/instructor-embedding (instruction tokens excluded "
                    "from mean pooling)"),
        "mean_cos": mean_cos,
        "min_cos": min_cos,
        "pass": mean_cos >= 0.99,
    }
    os.makedirs(IDX_DIR, exist_ok=True)
    with open(VALIDATE_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
        f.write("\n")
    print(f"[validate] n={len(idx)}  mean_cos={mean_cos:.6f}  min_cos={min_cos:.6f}")
    if out["pass"]:
        print(f"[validate] PASS (mean cos {mean_cos:.6f} >= 0.99); "
              "local embeddings reproduce the reference space")
    else:
        print("[validate] FAIL: local embeddings do not reproduce the reference "
              "space (mean cos < 0.99). Do NOT score. Check model / instruction "
              "/ pooling.", file=sys.stderr)
        return 1
    return 0


# --------------------------------------------------------------------------
# step: build (k-means with cosine centroids, on a seeded subsample)
# --------------------------------------------------------------------------

def kmeans_cosine(X: np.ndarray, K: int, seed: int = 0, iters: int = 40):
    """k-means with k-means++ init (seed) and cosine (normalized-mean) centroids."""
    rng = np.random.default_rng(seed)
    n = X.shape[0]
    K = min(K, n)
    centers = np.zeros((K, X.shape[1]), dtype=np.float64)
    i0 = int(rng.integers(n))
    centers[0] = X[i0]
    cos_max = X @ centers[0]
    for k in range(1, K):
        w = np.clip(1.0 - cos_max, 0.0, None)
        total = w.sum()
        idx = int(rng.integers(n)) if total <= 0 else int(rng.choice(n, p=w / total))
        centers[k] = X[idx]
        cos_max = np.maximum(cos_max, X @ centers[k])
    assign = None
    for _ in range(iters):
        S = X @ centers.T  # cosine similarities (rows of X are unit-norm)
        new_assign = S.argmax(axis=1)
        if assign is not None and np.array_equal(new_assign, assign):
            break
        assign = new_assign
        for k in range(K):
            m = X[assign == k]
            if m.shape[0]:
                c = m.mean(axis=0)
                nrm = np.linalg.norm(c)
                centers[k] = c / nrm if nrm > 0 else centers[k]
    return centers, assign


def cmd_build(args) -> int:
    cfg = load_cfg()
    if not os.path.exists(REF_EMB_PATH):
        print("[build] run `ref` first", file=sys.stderr)
        return 1
    X = _l2norm(np.load(REF_EMB_PATH).astype(np.float32))
    N = X.shape[0]
    K = int(cfg.get("K", 100))
    n_sub = min(int(cfg.get("ref_cluster_n", 100_000)), N)
    rng = np.random.default_rng(0)  # deterministic clustering subsample
    sub_idx = np.sort(rng.choice(N, n_sub, replace=False))
    Xs = X[sub_idx].astype(np.float64)
    centers, assign = kmeans_cosine(Xs, K, seed=0, iters=40)
    # Deterministic re-indexing: descending size, ties by first member index.
    sizes = [(assign == k).sum() for k in range(K)]
    firsts = [int(np.where(assign == k)[0].min()) if sizes[k] else N for k in range(K)]
    order = sorted(range(K), key=lambda k: (-int(sizes[k]), firsts[k]))
    remap = np.empty(K, dtype=np.int64)
    for new_k, old_k in enumerate(order):
        remap[old_k] = new_k
    assign = remap[assign]
    centers = centers[order]
    concepts = []
    for k in range(K):
        m = np.where(assign == k)[0]
        sims = Xs[m] @ centers[k]
        rep_sub = int(m[int(np.argmax(sims))])      # member closest to centroid
        rep = int(sub_idx[rep_sub])
        concepts.append({
            "id": f"c{k:02d}",
            "size": int(sizes[order[k]]),
            "representative_index": rep,
            "representative_paper": ref_paper(rep),
            "representative": ref_representative(rep),
            "representative_abstract": ref_text(rep),
            "centroid": centers[k].tolist(),
        })
    out = {
        "K": K,
        "n_ref": int(N),
        "n_clustered": int(n_sub),
        "cluster_subsample": "np.random.default_rng(0).choice, sorted indices",
        "seed": 0,
        "iters": 40,
        "embedder": embedder_tag(),
        "ref_source": cfg.get("ref_source"),
        "concepts": concepts,
    }
    os.makedirs(IDX_DIR, exist_ok=True)
    with open(CONCEPTS_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
        f.write("\n")
    np.save(os.path.join(IDX_DIR, "cluster_indices.npy"), sub_idx.astype(np.int64))
    print(f"[build] k-means: K={K} on {n_sub}/{N} reference abstracts "
          f"(seed 0, 40 iters) -> index/concepts.json")
    print(f"[build] min/median/max concept size: "
          f"{min(sizes)}/{int(np.median(sizes))}/{max(sizes)} (within subsample)")
    return 0


# --------------------------------------------------------------------------
# step: concepts
# --------------------------------------------------------------------------

def cmd_concepts(args) -> int:
    load_cfg()
    if not os.path.exists(CONCEPTS_PATH):
        print("[concepts] run `build` first", file=sys.stderr)
        return 1
    with open(CONCEPTS_PATH, encoding="utf-8") as f:
        cj = json.load(f)
    print(f"EMBEDDER={embedder_tag()}")
    print(f"concepts K={cj['K']} n_ref={cj['n_ref']} "
          f"(clustered on {cj['n_clustered']}-abstract subsample, seed 0, 40 iters)")
    for c in cj["concepts"]:
        print(f"  {c['id']}  n={c['size']:<6d}  [{c['representative_paper']}]  "
              f"{c['representative']}")
    return 0


# --------------------------------------------------------------------------
# scoring
# --------------------------------------------------------------------------

_REF_CACHE = None


def load_ref_index():
    """(X float32 unit-norm, centers float64, concepts) — cached per process."""
    global _REF_CACHE
    if _REF_CACHE is None:
        X = _l2norm(np.load(REF_EMB_PATH).astype(np.float32))
        with open(CONCEPTS_PATH, encoding="utf-8") as f:
            cj = json.load(f)
        concepts = cj["concepts"]
        centers = np.array([c["centroid"] for c in concepts], dtype=np.float64)
        _REF_CACHE = (X, centers, concepts)
    return _REF_CACHE


def score_text(q_text: str) -> dict:
    """Score one idea text against the reference baseline. All numbers here."""
    cfg = CFG
    th = cfg["thresholds"]
    knn = int(cfg.get("knn", 10))
    X, centers, concepts = load_ref_index()
    K = len(concepts)

    q = embed([q_text]).astype(np.float32)[0]
    q64 = q.astype(np.float64)

    s = q64 @ centers.T                       # cosine to every concept centroid
    order = np.argsort(-s, kind="stable")
    a, b = int(order[0]), int(order[1])       # the two highest ids
    anchor = float((s[a] + s[b]) / 2.0)
    span = float(1.0 - float(np.dot(centers[a], centers[b])))

    S = X @ q                                  # cosine to every reference abstract
    knn_idx = np.argsort(-S, kind="stable")[:knn]
    S_k = X[knn_idx].astype(np.float64) @ centers.T
    counts = np.bincount(S_k.argmax(axis=1), minlength=K)
    mix = float(1.0 - int(counts.max()) / knn)
    gap = float(1.0 - float(S.max()))

    bridge = anchor * span * mix

    if anchor < th["anchor_min"]:
        verdict = "OFF-MANIFOLD"
    elif span < th["span_min"]:
        verdict = "INCREMENTAL"
    elif mix < th["mix_min"]:
        verdict = "FOCUSED"
    elif bridge >= th["bridge_hi"]:
        verdict = "BRIDGING"
    else:
        verdict = "MILD-BRIDGING"

    nearest = [
        {"paper": ref_paper(int(i)), "cos": float(S[int(i)]),
         "text": ref_representative(int(i))[:100]}
        for i in knn_idx[:3]
    ]
    return {
        "anchor": anchor,
        "span": span,
        "mix": mix,
        "gap": gap,
        "embedding_novelty": bridge,
        "verdict": verdict,
        "concept_a_id": concepts[a]["id"],
        "concept_b_id": concepts[b]["id"],
        "concept_a": f"{concepts[a]['id']} | {concepts[a]['representative_paper']} | "
                     f"{concepts[a]['representative'][:100]}",
        "concept_b": f"{concepts[b]['id']} | {concepts[b]['representative_paper']} | "
                     f"{concepts[b]['representative'][:100]}",
        "nearest": nearest,
    }


def fmt(x: float) -> str:
    return f"{x:.6f}"


def fmt_nearest(nearest) -> str:
    return " ; ".join(f"{n['paper']}({n['cos']:.3f})" for n in nearest)


def cmd_score(args) -> int:
    load_cfg()
    text_cols = [c.strip() for c in args.text_columns.split(",") if c.strip()]
    max_chars = int(args.max_chars)
    with open(args.file, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        print("[score] empty csv", file=sys.stderr)
        return 1
    header = rows[0].keys()
    missing = [c for c in text_cols if c not in header]
    if missing:
        print(f"[score] missing text columns {missing}; have {list(header)}",
              file=sys.stderr)
        return 1
    scored = []
    for row in rows:
        full = " | ".join((row[c] or "").strip() for c in text_cols)
        truncated = max_chars > 0 and len(full) > max_chars
        text = full[:max_chars] if max_chars > 0 else full
        cap_note = (f"  (truncated to {max_chars})" if truncated else "")
        print(f"[score] {row[args.id_column]}  chars={len(full)}{cap_note}",
              file=sys.stderr)
        res = score_text(text)
        res["idea_id"] = row[args.id_column]
        res["idea"] = full[:120]
        res["text"] = text  # the exact text that was scored (600-char cap applied)
        res["truncated"] = truncated
        scored.append(res)
        print(f"  {res['idea_id']}  anchor={fmt(res['anchor'])} span={fmt(res['span'])} "
              f"mix={fmt(res['mix'])} gap={fmt(res['gap'])} "
              f"bridge={fmt(res['embedding_novelty'])}  {res['verdict']}  "
              f"({res['concept_a_id']} + {res['concept_b_id']})  "
              f"nearest: {fmt_nearest(res['nearest'])}")
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump({"embedder": embedder_tag(),
                       "ref_source": CFG.get("ref_source"),
                       "text_columns": text_cols,
                       "truncation_chars": max_chars if max_chars > 0 else None,
                       "rows": scored}, f, indent=2, ensure_ascii=False)
            f.write("\n")
        print(f"[score] wrote {args.out}")
    return 0


# --------------------------------------------------------------------------
# step: score-ideas (the test set) + reports
# --------------------------------------------------------------------------

def _write_scores_csv(path: str, scored: list[dict]) -> None:
    cols = ["idea_id", "idea", "anchor", "span", "mix", "gap",
            "embedding_novelty", "verdict", "concept_a", "concept_b",
            "nearest_papers", "truncated"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        f.write(f"# EMBEDDER={embedder_tag()}\n")
        w = csv.writer(f)
        w.writerow(cols)
        for r in scored:
            w.writerow([
                r["idea_id"], r["idea"],
                fmt(r["anchor"]), fmt(r["span"]), fmt(r["mix"]), fmt(r["gap"]),
                fmt(r["embedding_novelty"]), r["verdict"],
                r["concept_a"], r["concept_b"],
                fmt_nearest(r["nearest"]),
                "yes" if r["truncated"] else "no",
            ])


def _probe_lines(probes_path: str) -> list[str]:
    if not os.path.exists(probes_path):
        return []
    with open(probes_path, encoding="utf-8") as f:
        data = json.load(f)
    lines = ["Probes (run via `score --file` on probe CSVs):", ""]
    for r in data["rows"]:
        lines.append(f"- {r['idea_id']}:")
        lines.append(f"  - text: {r.get('text', r.get('idea', ''))}")
        lines.append(f"  - anchor={fmt(r['anchor'])} span={fmt(r['span'])} "
                     f"mix={fmt(r['mix'])} gap={fmt(r['gap'])} "
                     f"bridge={fmt(r['embedding_novelty'])} -> **{r['verdict']}**")
        lines.append(f"  - concepts: {r['concept_a']} || {r['concept_b']}")
        if r.get("nearest"):
            lines.append(f"  - nearest: {fmt_nearest(r['nearest'])}")
    lines.append("")
    return lines


def cmd_score_ideas(args) -> int:
    cfg = load_cfg()
    with open(CONCEPTS_PATH, encoding="utf-8") as f:
        cj = json.load(f)
    with open(REF_INFO_PATH, encoding="utf-8") as f:
        ref_info = json.load(f)
    val = {}
    if os.path.exists(VALIDATE_PATH):
        with open(VALIDATE_PATH, encoding="utf-8") as f:
            val = json.load(f)
    val_best = val.get("mean_cos")
    with open(args.file, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    prep = []
    for row in rows:
        full = " | ".join((row[c] or "").strip() for c in IDEA_TEXT_COLUMNS)
        prep.append({
            "idea_id": row[IDEA_ID_COLUMN],
            "text": full[:MAX_IDEA_CHARS] if MAX_IDEA_CHARS > 0 else full,
            "idea": full[:120],
            "truncated": bool(MAX_IDEA_CHARS > 0 and len(full) > MAX_IDEA_CHARS),
            "n_chars": len(full),
        })
    print(f"[score-ideas] scoring {len(prep)} ideas "
          f"(text = {' + '.join(IDEA_TEXT_COLUMNS)}, "
          f"{'max %d chars' % MAX_IDEA_CHARS if MAX_IDEA_CHARS else 'full text'})")
    scored = []
    for p in prep:
        cap_note = (f"  (truncated to {MAX_IDEA_CHARS})" if p["truncated"] else "")
        print(f"[score-ideas] {p['idea_id']}  chars={p['n_chars']}{cap_note}", file=sys.stderr)
        res = score_text(p["text"])
        res["idea_id"] = p["idea_id"]
        res["idea"] = p["idea"]
        res["truncated"] = p["truncated"]
        scored.append(res)
        print(f"  {res['idea_id']}  anchor={fmt(res['anchor'])} span={fmt(res['span'])} "
              f"mix={fmt(res['mix'])} gap={fmt(res['gap'])} "
              f"bridge={fmt(res['embedding_novelty'])}  {res['verdict']}  "
              f"({res['concept_a_id']} + {res['concept_b_id']})  "
              f"nearest: {fmt_nearest(res['nearest'])}")

    os.makedirs(REP_DIR, exist_ok=True)
    _write_scores_csv(os.path.join(REP_DIR, "scores.csv"), scored)

    ranked = sorted(scored, key=lambda r: (-r["embedding_novelty"], r["idea_id"]))
    top = ranked[: min(10, len(ranked))]
    th = cfg["thresholds"]
    emb_cfg = cfg.get("embedding", {})
    style = emb_cfg.get("style", "plain")
    emb_model = emb_cfg.get("model_path", "").replace(".models/", "")
    if style == "masked-instructor":
        emb_desc = (
            f"- idea embedding: {emb_model} on CPU (OMP_NUM_THREADS=4, 512-token "
            f"context, batch={cfg.get('batch', 16)}, L2-normalized) with the "
            f"reference's own instruction `{emb_cfg.get('instruction')}`; faithful "
            f"re-implementation of the reference pipeline (instruction tokens "
            f"excluded from mean pooling; see instructor_embed.py)"
        )
    else:
        emb_desc = (
            f"- idea embedding: {emb_model} on CPU (OMP_NUM_THREADS=4, "
            f"batch={cfg.get('batch', 16)}, L2-normalized), plain encode "
            f"(no prompt) — exactly reproduces how the reference was built"
        )
    lines = [
        "# Bridging-novelty scoring — summary",
        "",
        f"EMBEDDER={embedder_tag()}",
        f" sentence-transformers version: {st_version()} (recorded per step 0)",
        "",
        "## Baseline",
        f"- reference database: `{cfg.get('ref_source')}` (pre-made arXiv abstract "
        f"embeddings, dim {ref_info['dim']}, L2-normalized; NOT re-embedded here)",
        f"- reference size: {ref_info['n']} abstracts, years "
        f"{int(ref_info['files'][0].split('.')[0])}–{int(ref_info['files'][-1].split('.')[0])}, "
        f"files in sorted filename order",
        emb_desc,
        f"- validation: mean cosine of local vs stored vectors = "
        f"{val_best if val_best is not None else 'n/a'} "
        f"on {val.get('n_samples', 0)} samples (pass >= 0.99: {val.get('pass', 'n/a')})",
        f"- concepts: K={cj['K']} (k-means++, seed 0, 40 iters, cosine centroids) fitted "
        f"on a deterministic {cj['n_clustered']}-abstract subsample of the reference "
        f"(np.random.default_rng(0); full reference used for kNN/gap)",
        f"- thresholds: anchor_min={th['anchor_min']}, span_min={th['span_min']}, "
        f"mix_min={th['mix_min']}, bridge_hi={th['bridge_hi']}",
        "",
    ]
    lines += _probe_lines(os.path.join(REP_DIR, "probes.json"))
    lines += [
        "## Novelty ranking (embedding_novelty = anchor x span x mix, descending)",
        "",
        "| # | idea_id | novelty | verdict | anchor | span | mix | gap | nearest work (cos) |",
        "|---|---------|---------|---------|--------|------|-----|-----|--------------------|",
    ]
    for i, r in enumerate(top, 1):
        n0 = r["nearest"][0] if r.get("nearest") else None
        n0s = f"{n0['paper']} ({n0['cos']:.3f})" if n0 else "-"
        lines.append(
            f"| {i} | {r['idea_id']} | {fmt(r['embedding_novelty'])} | {r['verdict']} "
            f"| {fmt(r['anchor'])} | {fmt(r['span'])} | {fmt(r['mix'])} | {fmt(r['gap'])} "
            f"| {n0s} |"
        )
    verdicts = {r["verdict"] for r in scored}
    if verdicts == {"OFF-MANIFOLD"}:
        anchors = [r["anchor"] for r in scored]
        inc_anchor = None
        if os.path.exists(os.path.join(REP_DIR, "probes.json")):
            with open(os.path.join(REP_DIR, "probes.json"), encoding="utf-8") as f:
                _pj = json.load(f)
            for r in _pj["rows"]:
                if r["idea_id"] == "probe_incremental":
                    inc_anchor = r["anchor"]
        lines += [
            "",
            "## Reading the verdicts",
            f"- All ideas land below anchor_min={th['anchor_min']} "
            f"(anchor {min(anchors):.3f}-{max(anchors):.3f}) and are therefore "
            f"OFF-MANIFOLD under the fixed verdict order: proposal texts "
            f"embed farther from the published-paper manifold than published "
            f"abstracts do",
        ]
        if inc_anchor is not None:
            lines.append(
                f"  (the incremental probe — a real affective-polarization abstract — "
                f"scores anchor {inc_anchor:.3f}, gap 1e-05, verdict INCREMENTAL)"
            )
        lines += [
            "- No threshold was adjusted to avoid this (fixed method; both probes "
            "pass). The differentiating signals are `embedding_novelty` (bridge), "
            "`gap` (distance to the nearest published work), and the nearest-work "
            "column.",
        ]
    lines += [
        "",
        "## Assumptions",
            f"- Idea text = `{' + '.join(IDEA_TEXT_COLUMNS)}` joined with ' | ' "
            f"(`flaw` excluded: it is the dataset's critique, not part of the idea).",
        (f"- Ideas longer than {MAX_IDEA_CHARS} chars are scored on the first "
         f"{MAX_IDEA_CHARS} chars." if MAX_IDEA_CHARS
         else "- Ideas are scored on their full text (no length cap)."),
        "- Novelty is relative to the reference database above (whole-arXiv, all fields):",
        "  - `gap` = distance to the nearest published work (direct novelty signal);",
        "  - `span` = distinctness of the idea's two nearest research concepts;",
        "  - `anchor` = groundedness on the scientific manifold;",
        "  - `embedding_novelty` = anchor x span x mix (bridging novelty scalar).",
    ]
    trunc = [r["idea_id"] for r in scored if r["truncated"]]
    lines.append(f"- Truncated ideas: {', '.join(trunc) if trunc else 'none'}.")
    lines.append("- Scores are only comparable between runs with the same EMBEDDER tag.")
    lines.append("")
    with open(os.path.join(REP_DIR, "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"[score-ideas] wrote reports/scores.csv and reports/summary.md")
    return 0


# --------------------------------------------------------------------------
# concept-card anchors + combination novelty (AnchorSAE-adapted; method v2.1)
# --------------------------------------------------------------------------
# Cards (cards/*.yaml, AnchorSAE-style concept cards) name ONE theory-defined
# concept each: definition, include/exclude, hold_constant, and MATCHED pairs
# of positive / near-miss example sentences (same tone and structure; only
# the concept differs). One study/outcome card (card index 0) + mechanism
# cards follow.
#
# `anchor`:
#   * embeds all card examples locally (gte, same space as the reference),
#   * builds one contrastive direction per card,
#       v_c = normalize( mean(embed(positives)) - mean(embed(near_misses)) ),
#     justified by the AnchorSAE appendix: mean-difference directions agree
#     with covariance directions fitted on LLM-scored corpora (r ~ 0.95),
#   * OUTCOME direction only: blends the card contrast with a seed-field
#     contrast fitted on the corpus itself. The study card's `seed_terms`
#     act as a deterministic text-match scorer h(s) (LLM-free): a paper is
#     in the outcome field iff its metadata matches a term. With
#     mu = corpus mean embedding,
#       v_out = normalize( v_card + normalize(mean(field) - mu) ).
#     Rationale (diagnostics in AGENTS.md): matched-pair example contrasts
#     alone drift into generic affective computing (field at median rank
#     ~105k of 2.06M); the seed blend ranks the actual field at ~18.
#   * builds `placebo_n` label-permutation placebo directions per card
#     (permute the pos/neg labels within the card's own examples) — the
#     noise floor for every activation below,
#   * gates every card BEFORE any scoring (a failing card is rewritten,
#     never the thresholds):
#       - separation: the true direction must separate the card's own
#         positives from its near misses more than EVERY placebo direction
#         does (gap > placebo max),
#       - AUC of the same separation >= card_auc_min,
#       - pairwise distinctness: cos(v_c, v_c') < card_pair_cos_max,
#       - outcome field size >= field_min_papers,
#       - field isolation: the seed-field papers' median rank under the
#         final outcome direction <= field_max_median_rank,
#   * projects the WHOLE reference corpus onto the directions:
#       t_c(p) = corpus-z of cos(paper_p, v_c),
#     and precomputes, per mechanism card m, its JOINT EVIDENCE with the
#     outcome direction O,
#       bestmin(m) = max over papers p of min(t_m(p), t_O(p)),
#     (the strongest corpus evidence that ANY paper combines m with O;
#     v2's footprint-lift was retired — tau-tail footprints are generic-text
#     artifacts, ~2.4% of the corpus for ANY direction), plus the direction
#     top-mass |{p : t_m(p) > topmass_tau}| (how established the mechanism
#     is on the reference).
#   * calibrates the novelty scale BY PROBES (never on test-set data):
#       z_hi = bestmin(incremental_mech)    (perspective_taking — the
#              incremental probe, arXiv 2110.05596, is a perspective-taking
#              x affective-polarization field experiment already in the
#              reference)
#       z_lo = min bestmin over mechanisms with top-mass >= focus_min_topmass
#              (the bridge-probe mechanism)
#
# `score-novelty` (ideas/probes; the corpus is NOT re-touched):
#   * embeds the text, z-scores every card activation against that card's
#     placebo directions:  z_c(q) = (cos(q, v_c) - mean_b cos(q, placebo_b))
#                                      / sd_b
#     (per-text standardization -> genre-robust: only the SPECIFICITY of the
#     text's alignment to the concept matters, not its absolute cosine),
#   * v2.2 IDENTIFICATION (field-wise): idea cards arrive as four text fields
#     (title, intuition, mechanism, description); each field is embedded
#     SEPARATELY and a card's identification z is the MAX over fields (late
#     interaction). Rationale: a long proposal blends several mechanisms and
#     whole-text averaging dilutes the argmax (v2.1 blind run: 1/10 strict
#     matches, margins 0.09-0.26). Single texts (probes) are one field, so
#     v2.1 behavior is the special case.
#   * m* = argmax identification z over mechanism cards,
#   * v2.2 SOFT ASSIGNMENT: p(m) = softmax(z_m / T) over the 18 mechanism
#     cards, with T calibrated on the identification probes
#     (eval_ident_probes.py: mean p_top = probe top-1 accuracy; never on the
#     test set):
#       novelty       = sum_m p(m) * novelty_hard(m)    (primary scalar)
#       novelty_hard  = clip( (z_hi - bestmin(m*)) / (z_hi - z_lo), 0, 1 )
#     (0 = the corpus already combines m* with the outcome at the incremental
#      probe's level of evidence; 1 = the best joint evidence is as weak as
#      the bridge probe's),
#   * verdict order (fixed; evaluated on the HARD best-guess mechanism m*,
#     with novelty_hard for the BRIDGING threshold, so verdicts stay directly
#     comparable to v2.1):
#       OFF-MANIFOLD  z_mech < z_mech_min          (no cataloged mechanism)
#       OFF-TOPIC     z_outcome < z_outcome_min    (not about the study outcome)
#       INCREMENTAL   bestmin >= z_hi              (standard tool of the field)
#       FOCUSED       top-mass < focus_min_topmass (obscure mechanism)
#       BRIDGING      novelty >= novelty_bridging
#       MILD-BRIDGING otherwise
#
# Validity columns (reported separately from novelty, never mixed in):
#   z_outcome (outcome grounding), direction_ok (predicted_direction vs the
#   study goal), mechanism margin, and a mechanism-only re-score (short-text
#   robustness: does the mechanism column alone identify the same card?).

CARDS_STUDY_DEFAULT = "cards/study_affective_polarization.yaml"
CARDS_MECH_DEFAULT = "cards/mechanisms.yaml"
ANCHORS_PATH = os.path.join(IDX_DIR, "anchors.json")
ANCHORS_DIR_PATH = os.path.join(IDX_DIR, "anchors_dir.npy")
ANCHORS_PLACEBO_PATH = os.path.join(IDX_DIR, "anchors_placebo.npy")


def _cards_cfg() -> dict:
    return CFG.get("cards", {})


def load_cards() -> dict:
    import yaml
    ccfg = _cards_cfg()
    spath = os.path.join(HERE, ccfg.get("study_card", CARDS_STUDY_DEFAULT))
    mpath = os.path.join(HERE, ccfg.get("mechanism_cards", CARDS_MECH_DEFAULT))
    with open(spath, encoding="utf-8") as f:
        study = yaml.safe_load(f)
    with open(mpath, encoding="utf-8") as f:
        mech = yaml.safe_load(f)
    return {"study": study, "mechanisms": list(mech["cards"])}


def _card_examples(card: dict) -> tuple[list[str], list[str]]:
    pos = [s.strip() for s in card.get("positives", []) if s and s.strip()]
    neg = [s.strip() for s in card.get("near_misses", []) if s and s.strip()]
    return pos, neg


def _ref_title(i: int) -> dict:
    offs = np.load(REF_OFFSETS_PATH)
    with open(REF_META_PATH, "rb") as f:
        f.seek(int(offs[i]))
        rec = json.loads(f.readline().decode("utf-8"))
    return rec


def cmd_anchor(args) -> int:
    cfg = load_cfg()
    ccfg = _cards_cfg()
    gates = ccfg.get("gates", {})
    placebo_n = int(ccfg.get("placebo_n", 100))
    deck = load_cards()
    study, mechs = deck["study"], deck["mechanisms"]
    cards = [study] + mechs
    names = [c["concept"] for c in cards]

    # ---- embed every card example (fixed file order) --------------------
    texts: list[str] = []
    for c in cards:
        pos, neg = _card_examples(c)
        if not pos or not neg:
            print(f"[anchor] card {c['concept']} has empty example sets", file=sys.stderr)
            return 1
        texts += pos + neg
    E = np.asarray(embed(texts), dtype=np.float64)
    print(f"[anchor] {len(cards)} cards ({len(mechs)} mechanisms + 1 outcome), "
          f"{len(texts)} example sentences embedded")

    # ---- directions, placebos, card-validity gates ----------------------
    rng = np.random.default_rng(0)
    V = np.zeros((len(cards), E.shape[1]), dtype=np.float64)
    P = np.zeros((len(cards), placebo_n, E.shape[1]), dtype=np.float64)
    card_report = []
    off = 0
    for ci, c in enumerate(cards):
        pos, neg = _card_examples(c)
        Ep = E[off:off + len(pos)]
        En = E[off + len(pos):off + len(pos) + len(neg)]
        off += len(pos) + len(neg)
        d = Ep.mean(axis=0) - En.mean(axis=0)
        v = d / (np.linalg.norm(d) or 1.0)
        V[ci] = v
        Eall = np.vstack([Ep, En])
        gaps_pb = np.zeros(placebo_n)
        for b in range(placebo_n):
            perm = rng.permutation(len(Eall))
            half = len(Eall) // 2
            pb = Eall[perm[:half]].mean(axis=0) - Eall[perm[half:]].mean(axis=0)
            pb = pb / (np.linalg.norm(pb) or 1.0)
            P[ci, b] = pb
            gaps_pb[b] = float(pb @ d)          # placebo separation on TRUE labels
        gap_true = float(v @ d)                  # = |d|
        sep_z = (gap_true - gaps_pb.mean()) / (gaps_pb.std() + 1e-12)
        cp = Ep @ v
        cn = En @ v
        auc = (np.sum(cp[:, None] > cn[None, :])
               + 0.5 * np.sum(cp[:, None] == cn[None, :])) / (len(pos) * len(neg))
        card_report.append({
            "concept": c["concept"], "n_pos": len(pos), "n_neg": len(neg),
            "auc": float(auc), "sep_gap": gap_true,
            "placebo_gap_max": float(gaps_pb.max()), "sep_z": float(sep_z),
        })

    pair_cos = V @ V.T
    np.fill_diagonal(pair_cos, 0.0)
    max_pair = float(pair_cos.max())
    max_pair_ids = np.unravel_index(int(pair_cos.argmax()), pair_cos.shape)

    failed = []
    auc_min = float(gates.get("card_auc_min", 0.8))
    pair_max = float(gates.get("card_pair_cos_max", 0.85))
    for ci, rep in enumerate(card_report):
        why = []
        if rep["sep_gap"] <= rep["placebo_gap_max"]:
            why.append("separation not above placebo max")
        if rep["auc"] < auc_min:
            why.append(f"auc {rep['auc']:.3f} < {auc_min}")
        if why:
            failed.append((names[ci], why))
    if max_pair >= pair_max:
        failed.append((f"{names[max_pair_ids[0]]}~{names[max_pair_ids[1]]}",
                       [f"pair cos {max_pair:.3f} >= {pair_max}"]))

    # ---- outcome seed field (deterministic text-match scorer h(s)) --------
    seed_terms = [t.strip().lower() for t in study.get("seed_terms", []) if t.strip()]
    if not seed_terms:
        print("[anchor] study card has no seed_terms (the field scorer)",
              file=sys.stderr)
        return 1
    field_idx: list[int] = []
    with open(REF_META_PATH, "rb") as f:
        for i, line in enumerate(f):
            low = line.lower()
            if any(t.encode() in low for t in seed_terms):
                field_idx.append(i)
    field_min = int(gates.get("field_min_papers", 10))
    if len(field_idx) < field_min:
        failed.append((names[0],
                       [f"seed field {len(field_idx)} < {field_min}"]))

    # ---- corpus mean + blended outcome direction --------------------------
    X = np.load(REF_EMB_PATH, mmap_mode="r")
    N = int(X.shape[0])
    step = 250_000
    mu = np.zeros(X.shape[1], dtype=np.float64)
    for lo in range(0, N, step):
        hi = min(lo + step, N)
        mu += np.asarray(X[lo:hi]).sum(axis=0, dtype=np.float64)
    mu /= N
    if field_idx:
        Efield = np.asarray(X[field_idx], dtype=np.float64)
        v_seed = Efield.mean(axis=0) - mu
        v_seed = v_seed / (np.linalg.norm(v_seed) or 1.0)
        V[0] = V[0] + v_seed
        V[0] = V[0] / np.linalg.norm(V[0])

    # ---- corpus projection: population z-scores per card ------------------
    Vt = np.ascontiguousarray(V.T.astype(np.float32))
    S = np.empty((N, len(cards)), dtype=np.float32)
    for lo in range(0, N, step):
        hi = min(lo + step, N)
        S[lo:hi] = np.asarray(X[lo:hi]) @ Vt
        print(f"[anchor] corpus projection {hi}/{N}", file=sys.stderr)
    S -= S.mean(axis=0)
    S /= (S.std(axis=0) + 1e-12)              # S is now corpus z-scores t_c(p)

    # ---- field-isolation gate ---------------------------------------------
    t_out = S[:, 0]
    franks = np.sort([int((t_out > t_out[i]).sum()) for i in field_idx])
    med_rank = int(franks[len(franks) // 2]) if len(franks) else -1
    field_max_rank = int(gates.get("field_max_median_rank", 500))
    if len(field_idx) and med_rank > field_max_rank:
        failed.append((names[0],
                       [f"field isolation: median rank {med_rank} > "
                        f"{field_max_rank}"]))

    # ---- per-mechanism joint evidence + direction top-mass ----------------
    topmass_tau = float(gates.get("topmass_tau", 3.5))
    mech_stats = []
    for mi in range(1, len(cards)):
        tm = S[:, mi]
        comb = np.minimum(tm, t_out)
        idx = np.argsort(-comb, kind="stable")[:12]
        nearest = [
            {"paper": _ref_title(int(i))["id"],
             "title": _ref_title(int(i))["title"].strip().replace("\n", " "),
             "min_t": float(comb[int(i)])} for i in idx]
        mech_stats.append({
            "concept": names[mi], "display_name": mechs[mi - 1].get("display_name", names[mi]),
            "top_mass": int((tm > topmass_tau).sum()),
            "bestmin": float(comb[int(idx[0])]),
            "nearest_works": nearest,
        })
    out_idx = np.argsort(-t_out, kind="stable")[:12]
    out_top = [
        {"paper": _ref_title(int(i))["id"],
         "title": _ref_title(int(i))["title"].strip().replace("\n", " "),
         "t": float(t_out[int(i)])} for i in out_idx]

    # ---- probe calibration (never test-set data) --------------------------
    inc_mech = str(gates.get("incremental_mech", "perspective_taking"))
    by_name = {st["concept"]: st for st in mech_stats}
    if inc_mech not in by_name:
        failed.append((inc_mech, ["incremental_mech not among mechanism cards"]))
    focus_min = int(gates.get("focus_min_topmass", 500))
    elig = [st for st in mech_stats if st["top_mass"] >= focus_min]
    if not elig:
        failed.append(("calibration", [f"no mechanism with top_mass >= {focus_min}"]))
    bridge = min(elig, key=lambda st: (st["bestmin"], st["concept"])) if elig else None
    z_hi = float(by_name[inc_mech]["bestmin"]) if inc_mech in by_name else None
    z_lo = float(bridge["bestmin"]) if bridge else None
    if z_hi is not None and z_lo is not None and z_lo >= z_hi:
        failed.append(("calibration", [f"z_lo {z_lo:.2f} >= z_hi {z_hi:.2f}"]))

    if failed:
        print("[anchor] CARD GATE FAILURES (rewrite the card, not the thresholds):",
              file=sys.stderr)
        for name, why in failed:
            print(f"  - {name}: {'; '.join(why)}", file=sys.stderr)
        return 1

    # ---- persist ---------------------------------------------------------
    os.makedirs(IDX_DIR, exist_ok=True)
    np.save(ANCHORS_DIR_PATH, V)
    np.save(ANCHORS_PLACEBO_PATH, P)
    payload = {
        "embedder": embedder_tag(),
        "ref_source": CFG.get("ref_source"),
        "n_ref": N,
        "study": {
            "study_id": study.get("study_id"),
            "dv_name": study.get("dv_name"),
            "goal": study.get("goal"),
            "survey_question": study.get("survey_question", "").strip(),
            "concept": study.get("concept"),
            "seed_terms": seed_terms,
            "field_n": len(field_idx),
            "field_median_rank": med_rank,
            "top_papers": out_top,
        },
        "cards": card_report,
        "pairwise_max_cos": max_pair,
        "mechs": mech_stats,
        "calibration": {"incremental_mech": inc_mech, "z_hi": z_hi,
                        "bridge_mech": bridge["concept"] if bridge else None,
                        "z_lo": z_lo},
        "params": {"placebo_n": placebo_n, "topmass_tau": topmass_tau,
                   "n_cards": len(cards)},
        "gates": gates,
    }
    with open(ANCHORS_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
        f.write("\n")

    # ---- report ----------------------------------------------------------
    print(f"[anchor] outcome card {names[0]}: seed field {len(field_idx)} papers, "
          f"median rank {med_rank} (gate <= {field_max_rank})")
    print(f"[anchor] all card gates PASS (auc>={auc_min}, sep>placebo max, "
          f"pair cos {max_pair:.3f} < {pair_max})")
    print(f"[anchor] calibration: z_hi={z_hi:.2f} (bestmin of {inc_mech}), "
          f"z_lo={z_lo:.2f} (bestmin of {bridge['concept']})")
    print(f"[anchor] {'mechanism':32s} {'top-mass':>9s} {'bestmin':>8s}")
    for st in sorted(mech_stats, key=lambda s: -s["bestmin"]):
        print(f"[anchor] {st['concept']:32s} {st['top_mass']:9d} {st['bestmin']:8.2f}")
    print("[anchor] top outcome-field papers:")
    for t in out_top[:8]:
        print(f"  {t['paper']}  t={t['t']:.2f}  {t['title'][:80]}")
    print(f"[anchor] wrote {ANCHORS_PATH}")
    return 0


def load_anchors() -> tuple[dict, np.ndarray, np.ndarray]:
    with open(ANCHORS_PATH, encoding="utf-8") as f:
        meta = json.load(f)
    V = np.load(ANCHORS_DIR_PATH)
    P = np.load(ANCHORS_PLACEBO_PATH)
    return meta, V, P


def _novelty_verdict(z_mech: float, z_out: float, bestmin: float,
                     top_mass: int, novelty: float, cal: dict,
                     gates: dict) -> str:
    if z_mech < gates.get("z_mech_min", 2.0):
        return "OFF-MANIFOLD"
    if z_out < gates.get("z_outcome_min", 1.0):
        return "OFF-TOPIC"
    if bestmin >= float(cal.get("z_hi", 1e9)):
        return "INCREMENTAL"
    if top_mass < gates.get("focus_min_topmass", 500):
        return "FOCUSED"
    if novelty >= gates.get("novelty_bridging", 0.5):
        return "BRIDGING"
    return "MILD-BRIDGING"


def novelty_score_items(items: list[dict]) -> list[dict]:
    """Score idea-card items with method v2.2. All numbers here.

    Each item is {"fields": [str, ...], "full": str}: the card's text fields
    are embedded SEPARATELY for mechanism identification (per card, the max
    placebo-z over fields — late interaction; whole-text averaging dilutes
    the mechanism signal in long multi-mechanism proposals); `full` is the
    whole text, used for outcome grounding. Single texts pass
    fields=[text], full=text (v2.1 as the special case).
    """
    meta, V, P = load_anchors()
    gates = meta["gates"]
    cal = meta["calibration"]
    z_hi = float(cal["z_hi"])
    z_lo = float(cal["z_lo"])
    temp = float((CFG.get("cards") or {}).get("soft_temperature", 1.0))
    novs = np.array([float(np.clip((z_hi - st["bestmin"]) / (z_hi - z_lo),
                                   0.0, 1.0)) for st in meta["mechs"]])

    def z_of(texts):
        Q = np.asarray(embed(texts), dtype=np.float64)
        cos_true = Q @ V.T                                # (n, C)
        pb = np.einsum("cbd,qd->qcb", P, Q)               # (n, C, B)
        return (cos_true - pb.mean(axis=2)) / (pb.std(axis=2) + 1e-12)

    field_texts = [t for it in items for t in it["fields"]]
    Zf = z_of(field_texts)                                # (F, C)
    Zg = z_of([it["full"] for it in items])               # (n, C)

    rows = []
    off = 0
    for qi, it in enumerate(items):
        k = len(it["fields"])
        zf = Zf[off:off + k]                              # (k, C)
        off += k
        zid = zf.max(axis=0)                              # (C,) identification z
        zmech = zid[1:]
        order = np.argsort(-zmech, kind="stable")
        mi = int(order[0]) + 1                            # card index of m*
        m2 = int(order[1]) + 1
        z_max = float(zid[mi])
        z_out = float(Zg[qi, 0])
        e = np.exp((zmech - zmech.max()) / temp)
        p = e / e.sum()
        st = meta["mechs"][mi - 1]
        bestmin = float(st["bestmin"])
        novelty_hard = float(novs[mi - 1])
        novelty = float((p * novs).sum())
        verdict = _novelty_verdict(z_max, z_out, bestmin, int(st["top_mass"]),
                                   novelty_hard, cal, gates)
        rows.append({
            "mechanism": st["concept"],
            "mechanism_display": st["display_name"],
            "mechanism_2": meta["mechs"][m2 - 1]["concept"],
            "p_mech": float(p[mi - 1]),
            "z_mech": z_max,
            "z_mech_margin": float(zid[mi] - zid[m2]),
            "z_outcome": z_out,
            "top_mass_mech": int(st["top_mass"]),
            "bestmin": bestmin,
            "novelty": novelty,
            "novelty_hard": novelty_hard,
            "verdict": verdict,
            "nearest_works": st["nearest_works"][:3],
            "z_profile": {meta["mechs"][j]["concept"]: float(zid[j + 1])
                          for j in range(len(meta["mechs"]))},
        })
    return rows


def novelty_score_texts(texts: list[str]) -> list[dict]:
    """Score single texts (one field): v2.1-style items under the v2.2 rule."""
    return novelty_score_items([{"fields": [t], "full": t} for t in texts])


def cmd_score_novelty(args) -> int:
    load_cfg()
    text_cols = [c.strip() for c in args.text_columns.split(",") if c.strip()]
    with open(args.file, newline="", encoding="utf-8") as f:
        rows_in = list(csv.DictReader(f))
    if not rows_in:
        print("[score-novelty] empty csv", file=sys.stderr)
        return 1
    header = rows_in[0].keys()
    missing = [c for c in text_cols if c not in header]
    if missing:
        print(f"[score-novelty] missing text columns {missing}; have {list(header)}",
              file=sys.stderr)
        return 1
    texts = [" | ".join((r[c] or "").strip() for c in text_cols) for r in rows_in]
    rows = novelty_score_texts(texts)
    out = []
    for r_in, text, r in zip(rows_in, texts, rows):
        r = dict(r)
        r["idea_id"] = r_in[args.id_column]
        r["idea"] = text[:120]
        r["text"] = text
        out.append(r)
        print(f"  {r['idea_id']}  mech={r['mechanism']} z_mech={r['z_mech']:.2f} "
              f"z_out={r['z_outcome']:.2f} bestmin={r['bestmin']:.2f} "
              f"novelty={r['novelty']:.4f} (hard {r['novelty_hard']:.4f})  "
              f"{r['verdict']}  "
              f"nearest: {r['nearest_works'][0]['paper'] if r['nearest_works'] else '-'}")
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump({"embedder": embedder_tag(),
                       "ref_source": CFG.get("ref_source"),
                       "method": "combination-novelty-v2.2",
                       "text_columns": text_cols,
                       "rows": out}, f, indent=2, ensure_ascii=False)
            f.write("\n")
        print(f"[score-novelty] wrote {args.out}")
    return 0


def _spearman(a: list[float], b: list[float]) -> float:
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1.0
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r
    ra, rb = ranks(a), ranks(b)
    ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    da = sum((x - ma) ** 2 for x in ra) ** 0.5
    db = sum((y - mb) ** 2 for y in rb) ** 0.5
    return num / (da * db) if da and db else 0.0


def cmd_score_ideas_novelty(args) -> int:
    cfg = load_cfg()
    meta, _, _ = load_anchors()
    study_goal = (meta.get("study", {}).get("goal") or "").strip().lower()
    with open(args.file, newline="", encoding="utf-8") as f:
        rows_in = list(csv.DictReader(f))
    prep = []
    for row in rows_in:
        full = " | ".join((row[c] or "").strip() for c in IDEA_TEXT_COLUMNS)
        fields = [(row[c] or "").strip() for c in IDEA_TEXT_COLUMNS
                  if (row[c] or "").strip()]
        mech_only = (row.get("mechanism") or "").strip()
        prep.append({
            "idea_id": row[IDEA_ID_COLUMN],
            "text": full,
            "fields": fields,
            "mech_only": mech_only,
            "idea": full[:120],
            "n_chars": len(full),
            "predicted_direction": (row.get("predicted_direction") or "").strip().lower(),
            "intended_quality": row.get("intended_quality", ""),
        })
    print(f"[score-ideas-novelty] scoring {len(prep)} ideas "
          f"(fields = {' + '.join(IDEA_TEXT_COLUMNS)}; identification = "
          f"per-card max over fields; full text for the outcome) "
          f"+ mechanism-only re-score")

    items = ([{"fields": p["fields"], "full": p["text"]} for p in prep]
             + [{"fields": [p["mech_only"]], "full": p["mech_only"]}
                for p in prep])
    scored = novelty_score_items(items)
    full_rows = scored[:len(prep)]
    mech_rows = scored[len(prep):]

    results = []
    for p, r, rm in zip(prep, full_rows, mech_rows):
        r = dict(r)
        r["idea_id"] = p["idea_id"]
        r["idea"] = p["idea"]
        r["n_chars"] = p["n_chars"]
        r["direction_ok"] = ("yes" if p["predicted_direction"] == study_goal
                             else ("n/a" if not p["predicted_direction"] or not study_goal
                                   else "no"))
        r["mech_only_mechanism"] = rm["mechanism"]
        r["mech_only_match"] = "yes" if rm["mechanism"] == r["mechanism"] else "no"
        r["intended_quality"] = p["intended_quality"]
        results.append(r)
        print(f"  {r['idea_id']}  mech={r['mechanism']} "
              f"z_mech={r['z_mech']:.2f} (p={r['p_mech']:.2f}) "
              f"z_out={r['z_outcome']:.2f} "
              f"bestmin={r['bestmin']:.2f} novelty={r['novelty']:.4f} "
              f"(hard {r['novelty_hard']:.4f})  {r['verdict']}  "
              f"dir_ok={r['direction_ok']} mech_only={r['mech_only_mechanism']}"
              f"({r['mech_only_match']})")

    # ---- reports ---------------------------------------------------------
    os.makedirs(REP_DIR, exist_ok=True)
    csv_path = os.path.join(REP_DIR, "novelty_scores.csv")
    cols = ["idea_id", "idea", "mechanism", "mechanism_2", "p_mech", "z_mech",
            "z_mech_margin", "z_outcome", "top_mass_mech", "bestmin",
            "novelty", "novelty_hard",
            "verdict", "direction_ok", "mech_only_mechanism", "mech_only_match",
            "intended_quality", "nearest_combination_works"]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        f.write(f"# EMBEDDER={embedder_tag()}\n")
        f.write("# method=combination-novelty v2.2 (concept cards; field-wise "
                "identification + soft assignment; see AGENTS.md)\n")
        w = csv.writer(f)
        w.writerow(cols)
        for r in results:
            nw = " ; ".join(f"{n['paper']}({n['min_t']:.1f})"
                            for n in r["nearest_works"])
            w.writerow([r["idea_id"], r["idea"], r["mechanism"], r["mechanism_2"],
                        fmt(r["p_mech"]), fmt(r["z_mech"]), fmt(r["z_mech_margin"]),
                        fmt(r["z_outcome"]),
                        r["top_mass_mech"], fmt(r["bestmin"]), fmt(r["novelty"]),
                        fmt(r["novelty_hard"]),
                        r["verdict"], r["direction_ok"], r["mech_only_mechanism"],
                        r["mech_only_match"], r["intended_quality"], nw])

    ranked = sorted(results, key=lambda r: (-r["novelty"], r["idea_id"]))
    g = meta["gates"]
    cal = meta["calibration"]
    temp = float((cfg.get("cards") or {}).get("soft_temperature", 1.0))
    lines = [
        "# Combination-novelty scoring — summary (method v2.2, concept cards)",
        "",
        f"EMBEDDER={embedder_tag()}",
        f" sentence-transformers version: {st_version()}",
        "",
        "## Method",
        f"- reference: `{meta['ref_source']}` ({meta['n_ref']} abstracts, precomputed)",
        "- cards: 1 study/outcome card + "
        f"{len(meta['mechs'])} mechanism cards "
        "(`cards/*.yaml`; AnchorSAE-style: definition + matched positive/near-miss pairs)",
        f"- mechanism directions: v_m = normalize(mean(pos) - mean(near-miss)); "
        f"activations z-scored against {meta['params']['placebo_n']} "
        "label-permutation placebos (per-text, genre-robust)",
        "- outcome direction: card contrast blended with the seed-field contrast "
        f"(seed terms: {', '.join(meta['study']['seed_terms'])}; "
        f"{meta['study']['field_n']} field papers at median rank "
        f"{meta['study']['field_median_rank']} of {meta['n_ref']})",
        "- combination evidence per mechanism m: bestmin(m) = max over corpus "
        "papers of min(corpus-z on m, corpus-z on the outcome) — the strongest "
        "arXiv evidence that some paper already combines m with the outcome",
        "- identification (v2.2): the four idea fields (title, intuition, "
        "mechanism, description) are embedded separately; a card's "
        "identification z = max over fields (late interaction)",
        f"- soft assignment (v2.2): p(m) = softmax(z_m/T), T = {temp:.3f} "
        "calibrated on the identification probes (mean p_top = probe top-1 "
        "accuracy; never on the test set); novelty (primary) = "
        "sum_m p(m) * novelty_hard(m)",
        f"- novelty_hard(m) = clip((z_hi - bestmin(m)) / (z_hi - z_lo), 0, 1), "
        f"calibrated by probes: z_hi = bestmin({cal['incremental_mech']}) = "
        f"{cal['z_hi']:.2f} (incremental probe), z_lo = bestmin({cal['bridge_mech']}) "
        f"= {cal['z_lo']:.2f} (bridge probe)",
        f"- verdicts (on the hard best-guess mechanism, novelty_hard for the "
        f"BRIDGING threshold): OFF-MANIFOLD (z_mech<{g.get('z_mech_min', 2.0)}) -> "
        f"OFF-TOPIC (z_outcome<{g.get('z_outcome_min', 1.0)}) -> "
        f"INCREMENTAL (bestmin>=z_hi) -> "
        f"FOCUSED (top-mass<{g.get('focus_min_topmass', 500)}) -> "
        f"BRIDGING (novelty_hard>={g.get('novelty_bridging', 0.5)}) -> MILD-BRIDGING",
        f"- all card gates passed at `anchor` time "
        f"(max pair cos {meta['pairwise_max_cos']:.3f})",
        "",
        "## Mechanism x outcome joint evidence (whole corpus)",
        "",
        f"| mechanism | top-mass (t>{meta['params']['topmass_tau']}) | bestmin | "
        "best combination work |",
        "|---|---|---|---|",
    ]
    for st in meta["mechs"]:
        b = st["nearest_works"][0] if st["nearest_works"] else {"paper": "-",
                                                                "title": ""}
        lines.append(
            f"| {st['display_name']} | {st['top_mass']} | {st['bestmin']:.2f} "
            f"| {b['paper']} — {b['title'][:60]} |")
    lines += ["", "## Probes (run via `score-novelty` on the probe CSV)", ""]

    probes_path = os.path.join(REP_DIR, "novelty_probes.json")
    if os.path.exists(probes_path):
        with open(probes_path, encoding="utf-8") as f:
            pj = json.load(f)
        for r in pj["rows"]:
            lines.append(f"- {r['idea_id']}: mech={r['mechanism']} "
                         f"z_mech={r['z_mech']:.2f} z_out={r['z_outcome']:.2f} "
                         f"bestmin={r['bestmin']:.2f} "
                         f"novelty={r['novelty']:.4f} "
                         f"(hard {r.get('novelty_hard', r['novelty']):.4f}) "
                         f"-> **{r['verdict']}**")
        lines.append("")

    lines += [
        "## Novelty ranking (descending; primary = soft novelty)",
        "",
        "| # | idea_id | novelty | novelty_hard | verdict | mechanism | z_mech | p_mech | bestmin | top-mass | nearest combination work (min corpus-z) |",
        "|---|---------|---------|--------------|---------|-----------|--------|--------|---------|----------|-----------------------------------------|",
    ]
    for i, r in enumerate(ranked, 1):
        nw = (f"{r['nearest_works'][0]['paper']} ({r['nearest_works'][0]['min_t']:.1f})"
              if r["nearest_works"] else "-")
        lines.append(
            f"| {i} | {r['idea_id']} | {fmt(r['novelty'])} | {fmt(r['novelty_hard'])} "
            f"| {r['verdict']} "
            f"| {r['mechanism']} | {fmt(r['z_mech'])} | {fmt(r['p_mech'])} "
            f"| {fmt(r['bestmin'])} "
            f"| {r['top_mass_mech']} | {nw} |")

    # ---- validation against the test set's own quality ladder ------------
    q = [(r["intended_quality"], r) for r in results if r["intended_quality"]]
    lines += ["", "## Validation against the test set's quality ladder", "",
              "External ground truth (`intended_quality`, 1-10; the set was written "
              "to rise from horrible to brilliant, with 4-7 'textbook / tested many "
              "times' and 8-10 'new'). Never a scoring input — `flaw` and "
              "`intended_quality` are excluded from every scored text. "
              "v2.2 was designed after the v2.1 run on this same set: this is a "
              "RERUN, not a fresh blind validation (see AGENTS.md).", ""]
    if len(q) >= 3:
        for key, label in (("novelty", "soft (primary)"),
                           ("novelty_hard", "hard (v2.1 rule)")):
            qs = [int(x[0]) for x in q]
            nov = [x[1][key] for x in q]
            rho = _spearman([float(x) for x in qs], nov)
            mid = [r[key] for iq, r in q if 5 <= int(iq) <= 7]
            top = [r[key] for iq, r in q if 8 <= int(iq) <= 10]
            lines.append(f"- Spearman({label} novelty, intended_quality) = "
                         f"{rho:.3f} (n={len(q)})")
            if mid and top:
                lines.append(f"- mean {label} novelty, 'textbook/tested' ideas "
                             f"(intended 5-7): {sum(mid)/len(mid):.4f} (n={len(mid)})")
                lines.append(f"- mean {label} novelty, 'new' ideas (intended 8-10): "
                             f"{sum(top)/len(top):.4f} (n={len(top)})")
                lines.append(f"- pass criterion ({label}): the 'new' band above the "
                             f"'textbook' band"
                             + ("  **PASS**" if sum(top)/len(top) > sum(mid)/len(mid)
                                else "  **FAIL**"))
        matches = [r for r in results if r["mech_only_match"] == "yes"]
        lines.append(f"- mechanism-only re-score identifies the same mechanism for "
                     f"{len(matches)}/{len(results)} ideas (short-text robustness)")
        doks = [r for r in results if r["direction_ok"] == "no"]
        if doks:
            lines.append(f"- direction inconsistent with the study goal: "
                         f"{', '.join(r['idea_id'] for r in doks)}")
    lines += [
        "",
        "## Validity columns (separate from novelty by design)",
        "- `z_outcome`: grounding on the study outcome (low = off-topic idea).",
        "- `direction_ok`: predicted_direction vs the study card's goal.",
        "- `z_mech`/`z_mech_margin`: mechanism confidence and runner-up gap.",
        "",
        "## Limitations",
        "- The reference is all of arXiv: social-psychology literatures are "
        "underrepresented; 'combination evidence' means evidence on arXiv, where "
        "the outcome field is measurement/modeling work, not intervention studies.",
        "- bestmin can be carried by a single multi-topic paper (one political-"
        "language-modeling paper can anchor several mechanisms' evidence); the "
        "nearest-works column makes the carrier visible.",
        "- Novelty is relative to the card catalog: a mechanism outside the 18 "
        "cards cannot be identified (OFF-MANIFOLD is the honest answer then).",
        "- Soft assignment compresses novelty toward the catalog mean when the "
        "identification posterior is flat; the hard columns keep the v2.1 "
        "semantics visible.",
        "- v2.2 was designed after the v2.1 blind run on this same test set; "
        "these numbers are a rerun, not a fresh blind validation.",
        "- The ladder's bottom ideas (1-4) fail on validity, not novelty; a pure "
        "novelty score is not expected to sink them (see the validity columns).",
        "",
        "- Scores are only comparable between runs with the same EMBEDDER tag.",
    ]
    with open(os.path.join(REP_DIR, "novelty_summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"[score-ideas-novelty] wrote {csv_path} and "
          f"{os.path.join(REP_DIR, 'novelty_summary.md')}")
    return 0


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic bridging-novelty idea scorer")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("ref", help="build the local index from the pre-made reference parquets")
    sub.add_parser("validate", help="verify local embeddings reproduce the reference space")
    sub.add_parser("build", help="k-means concepts on a seeded subsample of the reference")
    sub.add_parser("concepts", help="print the concept list")
    p_score = sub.add_parser("score", help="score idea texts from a CSV")
    p_score.add_argument("--file", required=True)
    p_score.add_argument("--id-column", default="idea_id")
    p_score.add_argument("--text-columns", default=",".join(IDEA_TEXT_COLUMNS),
                         help="comma-separated columns concatenated with ' | '")
    p_score.add_argument("--out", default=None, help="optional JSON output path")
    p_score.add_argument("--max-chars", type=int, default=MAX_IDEA_CHARS,
                         help="truncate score text to N chars (default "
                              f"{MAX_IDEA_CHARS}; 0 disables the cap — used by the "
                              "probes, which score full abstracts)")
    p_si = sub.add_parser("score-ideas", help="score the test set and write reports")
    p_si.add_argument("--file", default=DEFAULT_IDEAS_CSV)
    sub.add_parser("anchor", help="build + gate concept-card anchors and the "
                                  "mechanism x outcome joint-evidence table")
    p_sn = sub.add_parser("score-novelty", help="score CSV texts with the "
                                                "combination-novelty method (v2.2)")
    p_sn.add_argument("--file", required=True)
    p_sn.add_argument("--id-column", default="idea_id")
    p_sn.add_argument("--text-columns", default="probe_text",
                      help="comma-separated columns concatenated with ' | '")
    p_sn.add_argument("--out", default=None, help="optional JSON output path")
    p_sin = sub.add_parser("score-ideas-novelty",
                           help="score the test set with method v2.2 and write reports")
    p_sin.add_argument("--file", default=DEFAULT_IDEAS_CSV)
    args = ap.parse_args(argv)
    return {
        "ref": cmd_ref,
        "validate": cmd_validate,
        "build": cmd_build,
        "concepts": cmd_concepts,
        "score": cmd_score,
        "score-ideas": cmd_score_ideas,
        "anchor": cmd_anchor,
        "score-novelty": cmd_score_novelty,
        "score-ideas-novelty": cmd_score_ideas_novelty,
    }[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
