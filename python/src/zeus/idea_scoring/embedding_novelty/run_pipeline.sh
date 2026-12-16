#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# run_pipeline.sh — unified entry point for the embedding_novelty pipeline.
#
# Runs the deterministic stages of the scorer in dependency order, with the
# venv python (both one level up). Works from any CWD.
#
#   ref        index the pre-made reference parquets
#              (SKIPPED when the index already exists; --force-ref rebuilds)
#   validate   verify the local embedder reproduces the reference space
#              (deterministic 20-row sample, mean cos >= 0.99; fast)
#   anchors    rebuild the frozen anchor state
#              (SKIPPED when present; --force-anchors rebuilds)
#   neighbors  per-idea neighbour retrieval (T01-T10 + T11-T17)
#   unscored   post-hoc v2.1 scoring of T11-T17 + all-17-idea ranking
#              (hard self-test against the canonical report, first)
#   abstracts  full arXiv abstracts of all neighbours (offline metadata
#              pull, both neighbour orderings)
#
# Deliberately NOT part of the pipeline: `score-ideas-novelty` /
# `score-novelty` — the live score_ideas.py runs the GATED-OFF v2.2 code,
# and pointing it at the test set would overwrite the canonical v2.1
# reports. The canonical v2.1 reports are on disk and are never re-scored;
# after every run this script verifies they were not modified (disable
# with --skip-canonical-check).
#
# Usage:
#   ./run_pipeline.sh                     # all stages, in order (~10 min;
#                                         # the heavy stages are skipped
#                                         # when their outputs exist)
#   ./run_pipeline.sh <stage> [...]       # a subset, still executed in
#                                         # canonical order
#                                         # (ref validate anchors
#                                         #  neighbors unscored abstracts)
#   ./run_pipeline.sh --force-ref         # rebuild the reference index
#   ./run_pipeline.sh --force-anchors     # rebuild the anchor state
#   ./run_pipeline.sh --skip-canonical-check
#   ./run_pipeline.sh probes              # v2.2 identification gate —
#                                         # opt-in only; it currently
#                                         # EXITS 1 by design (gate FAIL)
#
# Every stage is deterministic and double-run byte-identical; a full run
# on a machine with the gitignored data assets (18 year-parquets, model
# weights, venv — see README "Required inputs") reproduces the committed
# reports exactly.
# ---------------------------------------------------------------------------
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

PYTHON="$SCRIPT_DIR/../.venv/bin/python"
if [[ ! -x "$PYTHON" ]]; then
    echo "[pipeline] ERROR: venv python not found: $PYTHON" >&2
    exit 1
fi

FORCE_REF=0
FORCE_ANCHORS=0
CHECK_CANONICAL=1
SELECTED=()
for arg in "$@"; do
    case "$arg" in
        --force-ref)            FORCE_REF=1 ;;
        --force-anchors)        FORCE_ANCHORS=1 ;;
        --skip-canonical-check) CHECK_CANONICAL=0 ;;
        ref|validate|anchors|neighbors|unscored|abstracts|probes)
            SELECTED+=("$arg") ;;
        *)
            echo "[pipeline] unknown argument: $arg" >&2
            echo "usage: $0 [ref validate anchors neighbors unscored abstracts probes] [--force-ref] [--force-anchors] [--skip-canonical-check]" >&2
            exit 2 ;;
    esac
done
if [[ ${#SELECTED[@]} -eq 0 ]]; then
    SELECTED=(ref validate anchors neighbors unscored abstracts)
fi

# canonical order (dependencies); a subset keeps this order, deduped
ORDER=(ref validate anchors neighbors unscored abstracts probes)
declare -A SEL=()
for t in "${SELECTED[@]}"; do SEL["$t"]=1; done
RUN=()
for s in "${ORDER[@]}"; do
    if [[ -n "${SEL["$s"]:-}" ]]; then RUN+=("$s"); fi
done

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
    echo "[pipeline] abstracts: offline arXiv abstract pull (both neighbour orderings)"
    "$PYTHON" fetch_neighbor_abstracts.py
    "$PYTHON" fetch_neighbor_abstracts.py reports/idea_neighbors_by_novelty.csv
}

stage_probes() {
    echo "[pipeline] probes: v2.2 identification gate (currently FAILING — exits 1 by design)"
    "$PYTHON" eval_ident_probes.py
}

# canonical v2.1 reports — the pipeline must never modify these
CANONICAL_FILES=(reports/novelty_scores.csv reports/novelty_summary.md)
canon_snapshot() {
    git -C "$SCRIPT_DIR" status --porcelain -- "${CANONICAL_FILES[@]}" 2>/dev/null || true
}

echo "[pipeline] python: $PYTHON"
echo "[pipeline] stages: ${RUN[*]}"
BEFORE="$(canon_snapshot)"

for s in "${RUN[@]}"; do
    echo ""
    echo "[pipeline] === stage: $s ==="
    "stage_$s"
done

if [[ "$CHECK_CANONICAL" -eq 1 ]]; then
    AFTER="$(canon_snapshot)"
    if [[ "$BEFORE" != "$AFTER" ]]; then
        echo "[pipeline] ERROR: canonical v2.1 reports were modified by the pipeline:" >&2
        echo "$AFTER" >&2
        echo "[pipeline] (pre-existing local modifications are fine — they are compared, not forbidden)" >&2
        exit 1
    fi
    echo ""
    echo "[pipeline] canonical v2.1 reports (novelty_scores.csv, novelty_summary.md) verified untouched"
else
    echo ""
    echo "[pipeline] canonical-report check skipped (--skip-canonical-check)"
fi
echo "[pipeline] all stages complete"
