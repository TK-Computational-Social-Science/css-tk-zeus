#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# run_pipeline.sh — unified entry point for the embedding_novelty pipeline.
#
# Parameters come from run_config.yaml (override the file with
# --config <path>); command-line arguments take precedence over the file.
#
# Stages (canonical order; the heavy ones are skipped when their outputs
# already exist):
#   ref        index the pre-made reference parquets        (--force-ref)
#   validate   verify the local embedder reproduces the reference space
#   anchors    rebuild the frozen anchor state              (--force-anchors)
#   neighbors  per-idea neighbour retrieval (T01-T10 + T11-T17)
#   unscored   post-hoc v2.1 scoring of T11-T17 + all-idea ranking
#   abstracts  full arXiv abstracts of the neighbours (offline; inputs =
#              the config's abstracts_inputs list)
#   probes     v2.2 identification gate — OPT-IN (add to `stages:` or pass
#              as an argument); currently EXITS 1 by design (gate FAIL)
#
# Deliberately NOT part of the pipeline: `score-ideas-novelty` /
# `score-novelty` — the live score_ideas.py runs the GATED-OFF v2.2 code,
# and pointing it at the test set would overwrite the canonical v2.1
# reports. The canonical v2.1 reports are on disk and are never re-scored;
# after every run this script verifies they were not modified (disable
# with --skip-canonical-check or `check_canonical: false`).
#
# The config covers EXECUTION parameters only. Method parameters are
# frozen in novelty.json + cards/*.yaml (see AGENTS.md, Rules) and are
# deliberately not configurable here.
#
# Usage:
#   ./run_pipeline.sh                     # stages from the config (all)
#   ./run_pipeline.sh <stage> [...]       # override the config's stages
#   ./run_pipeline.sh --config other.yaml # a different run config
#   ./run_pipeline.sh --force-ref --force-anchors --skip-canonical-check
#
# Every stage is deterministic and double-run byte-identical; a full run
# on a machine with the gitignored data assets (18 year-parquets, model
# weights, venv — see README "Required inputs") reproduces the committed
# reports exactly.
# ---------------------------------------------------------------------------
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

usage() {
    cat >&2 <<'USAGE'
usage: ./run_pipeline.sh [--config run_config.yaml] [stage ...]
                         [--force-ref] [--force-anchors] [--skip-canonical-check]
stages (canonical order): ref validate anchors neighbors unscored abstracts
                          (+ opt-in: probes — the v2.2 gate, currently exits 1)
Parameters come from run_config.yaml; CLI arguments override the file.
USAGE
}

# ---- CLI arguments (parsed first; they override the config) --------------
CONFIG="$SCRIPT_DIR/run_config.yaml"
CLI_STAGES=()
CLI_FORCE_REF=0
CLI_FORCE_ANCHORS=0
CLI_SKIP_CANONICAL=0
while [[ $# -gt 0 ]]; do
    case "$1" in
        --config)
            [[ $# -ge 2 ]] || { usage; exit 2; }
            CONFIG="$2"; shift 2 ;;
        --force-ref)            CLI_FORCE_REF=1; shift ;;
        --force-anchors)        CLI_FORCE_ANCHORS=1; shift ;;
        --skip-canonical-check) CLI_SKIP_CANONICAL=1; shift ;;
        -h|--help)              usage; exit 0 ;;
        ref|validate|anchors|neighbors|unscored|abstracts|probes)
                                CLI_STAGES+=("$1"); shift ;;
        *)
            echo "[pipeline] unknown argument: $1" >&2
            usage; exit 2 ;;
    esac
done

# ---- run config (YAML) -----------------------------------------------------
if [[ ! -f "$CONFIG" ]]; then
    echo "[pipeline] ERROR: run config not found: $CONFIG" >&2
    exit 1
fi

# Bootstrap: the config's `python:` key names the stage interpreter
# (relative to this folder); the sibling venv is the fallback. The full
# YAML parse below then runs with that interpreter (PyYAML is in the venv).
DEFAULT_PYTHON="$SCRIPT_DIR/../.venv/bin/python"
_cfg_py="$(sed -n 's/^[[:space:]]*python:[[:space:]]*//p' "$CONFIG" \
           | head -1 | sed 's/[[:space:]]*#.*$//; s/[[:space:]]*$//')"
if [[ -z "$_cfg_py" ]]; then
    _cfg_py="$DEFAULT_PYTHON"
fi
case "$_cfg_py" in
    /*) PYTHON="$_cfg_py" ;;
    *)  PYTHON="$SCRIPT_DIR/$_cfg_py" ;;
esac
if [[ ! -x "$PYTHON" ]]; then
    echo "[pipeline] ERROR: venv python not found: $PYTHON" \
         "(run config \`python:\`)" >&2
    exit 1
fi

read_config() {
    "$PYTHON" - "$CONFIG" <<'PYEOF'
import sys
import yaml

ALLOWED = ("ref", "validate", "anchors", "neighbors", "unscored",
           "abstracts", "probes")
DEFAULT_STAGES = ["ref", "validate", "anchors", "neighbors",
                  "unscored", "abstracts"]
DEFAULT_CANONICAL = ["reports/novelty_scores.csv",
                     "reports/novelty_summary.md"]
DEFAULT_ABSTRACTS = ["reports/idea_neighbors_all.csv",
                     "reports/idea_neighbors_by_novelty.csv"]

cfg = yaml.safe_load(open(sys.argv[1], encoding="utf-8")) or {}
if not isinstance(cfg, dict):
    sys.exit("run config: top level must be a mapping")

stages = cfg.get("stages", "all")
if isinstance(stages, str):
    stages = DEFAULT_STAGES if stages == "all" else stages.split()
stages = [str(s) for s in stages]
if not stages:
    sys.exit("run config: `stages:` is empty — nothing to run")
unknown = [s for s in stages if s not in ALLOWED]
if unknown:
    sys.exit(f"run config: unknown stages {unknown}; allowed: {list(ALLOWED)}")

check = bool(cfg.get("check_canonical", True))
canon = [str(f) for f in (cfg.get("canonical_files") or DEFAULT_CANONICAL)]
if check and not canon:
    sys.exit("run config: check_canonical is true but canonical_files is empty")

inputs = [str(f) for f in (cfg.get("abstracts_inputs") or DEFAULT_ABSTRACTS)]

def emit(key, value):
    print(f"{key}\t{value}")

emit("STAGES", " ".join(stages))
emit("FORCE_REF", "1" if cfg.get("force_ref", False) else "0")
emit("FORCE_ANCHORS", "1" if cfg.get("force_anchors", False) else "0")
emit("CHECK_CANONICAL", "1" if check else "0")
emit("CANONICAL_FILES", " ".join(canon))
emit("ABSTRACTS_INPUTS", " ".join(inputs))
PYEOF
}

CFG_OUT="$(read_config)" \
    || { echo "[pipeline] ERROR: could not read $CONFIG" >&2; exit 1; }
CFG_STAGES=""
CFG_FORCE_REF=0
CFG_FORCE_ANCHORS=0
CFG_CHECK_CANONICAL=1
CFG_CANONICAL_FILES=""
CFG_ABSTRACTS_INPUTS=""
while IFS=$'\t' read -r k v; do
    case "$k" in
        STAGES)           CFG_STAGES="$v" ;;
        FORCE_REF)        CFG_FORCE_REF="$v" ;;
        FORCE_ANCHORS)    CFG_FORCE_ANCHORS="$v" ;;
        CHECK_CANONICAL)  CFG_CHECK_CANONICAL="$v" ;;
        CANONICAL_FILES)  CFG_CANONICAL_FILES="$v" ;;
        ABSTRACTS_INPUTS) CFG_ABSTRACTS_INPUTS="$v" ;;
    esac
done <<< "$CFG_OUT"

# ---- CLI overrides the config ----------------------------------------------
if [[ "$CLI_FORCE_REF" -eq 1 ]];     then CFG_FORCE_REF=1; fi
if [[ "$CLI_FORCE_ANCHORS" -eq 1 ]]; then CFG_FORCE_ANCHORS=1; fi
if [[ "$CLI_SKIP_CANONICAL" -eq 1 ]]; then CFG_CHECK_CANONICAL=0; fi
if [[ ${#CLI_STAGES[@]} -gt 0 ]]; then CFG_STAGES="${CLI_STAGES[*]}"; fi

FORCE_REF="$CFG_FORCE_REF"
FORCE_ANCHORS="$CFG_FORCE_ANCHORS"
CHECK_CANONICAL="$CFG_CHECK_CANONICAL"
ABSTRACTS_INPUTS=($CFG_ABSTRACTS_INPUTS)

# canonical order (dependencies); the selection keeps this order, deduped
ORDER=(ref validate anchors neighbors unscored abstracts probes)
declare -A SEL=()
for t in $CFG_STAGES; do
    SEL["$t"]=1
done
RUN=()
for s in "${ORDER[@]}"; do
    if [[ -n "${SEL["$s"]:-}" ]]; then RUN+=("$s"); fi
done
if [[ ${#RUN[@]} -eq 0 ]]; then
    echo "[pipeline] ERROR: no stages to run" >&2
    exit 2
fi

stage_ref() {
    if [[ "$FORCE_REF" -eq 0 && -f index/ref_embeddings.npy \
          && -f index/ref_meta.jsonl && -f index/ref_info.json ]]; then
        echo "[pipeline] ref: index present — skipping (use --force-ref to rebuild)"
        return 0
    fi
    echo "[pipeline] ref: building index from index/ref_raw_gte/*.parquet (heavy)"
    "$PYTHON" score_ideas.py ref
}

stage_validate() {
    echo "[pipeline] validate: local embedder vs reference space (fast)"
    "$PYTHON" score_ideas.py validate
}

stage_anchors() {
    if [[ "$FORCE_ANCHORS" -eq 0 && -f index/anchors.json \
          && -f index/anchors_dir.npy && -f index/anchors_placebo.npy ]]; then
        echo "[pipeline] anchors: frozen anchor state present — skipping (use --force-anchors to rebuild)"
        return 0
    fi
    echo "[pipeline] anchors: rebuilding anchor state (heavy)"
    "$PYTHON" score_ideas.py anchor
}

stage_neighbors() {
    echo "[pipeline] neighbors: per-idea retrieval (T01-T10 + T11-T17)"
    "$PYTHON" neighbors.py all
}

stage_unscored() {
    echo "[pipeline] unscored: post-hoc v2.1 scoring of T11-T17 + all-idea ranking"
    "$PYTHON" score_unscored.py
}

stage_abstracts() {
    echo "[pipeline] abstracts: offline arXiv abstract pull"
    local in
    for in in "${ABSTRACTS_INPUTS[@]}"; do
        "$PYTHON" fetch_neighbor_abstracts.py "$in"
    done
}

stage_probes() {
    echo "[pipeline] probes: v2.2 identification gate (currently FAILING — exits 1 by design)"
    "$PYTHON" eval_ident_probes.py
}

# canonical reports — the pipeline must never modify these (config-driven)
canon_snapshot() {
    git -C "$SCRIPT_DIR" status --porcelain -- "${CANONICAL_FILES[@]}" 2>/dev/null || true
}

echo "[pipeline] config: $CONFIG"
echo "[pipeline] python: $PYTHON"
echo "[pipeline] stages: ${RUN[*]}"
if [[ "$CHECK_CANONICAL" -eq 1 ]]; then
    CANONICAL_FILES=($CFG_CANONICAL_FILES)
    BEFORE="$(canon_snapshot)"
fi

for s in "${RUN[@]}"; do
    echo ""
    echo "[pipeline] === stage: $s ==="
    "stage_$s"
done

if [[ "$CHECK_CANONICAL" -eq 1 ]]; then
    AFTER="$(canon_snapshot)"
    if [[ "$BEFORE" != "$AFTER" ]]; then
        echo "[pipeline] ERROR: canonical reports were modified by the pipeline:" >&2
        echo "$AFTER" >&2
        echo "[pipeline] (pre-existing local modifications are fine — they are compared, not forbidden)" >&2
        exit 1
    fi
    echo ""
    echo "[pipeline] canonical reports verified untouched: ${CANONICAL_FILES[*]}"
else
    echo ""
    echo "[pipeline] canonical-report check skipped"
fi
echo "[pipeline] all stages complete"
