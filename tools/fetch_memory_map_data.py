"""Fetch Gena's memory map, which git does not keep.

The `Gena_memory_maps` branch keeps its maps in git: about 21 MB of evidence, tables, an embedding
index, wiki pages and dreams. Here only the code is in git (step 1.6 of docs/integration/08_ROADMAP.md),
with a 34-row excerpt as the test fixture (examples/literature_review/map_excerpt/). This script puts
the map back in memory_maps/polarization_affect/, byte for byte: every file is checked against its
SHA-256 in tools/memory_map_data.json, and a file that does not match is not written. Until the
evidence store exists, the source is the branch's commit: this repository's git objects (after
`git fetch origin Gena_memory_maps`), else GitHub, else --base-url.

    python tools/fetch_memory_map_data.py              # everything (about 21 MB)
    python tools/fetch_memory_map_data.py evidence     # one or more groups
    python tools/fetch_memory_map_data.py --check      # what is missing or different

Groups: evidence (evidence.json and added.jsonl, what zeus.memory_map reads; 1.2 MB), tables (MAP.md,
findings, treatments, conclusions, ...), index (the embeddings of zeus.map_search, 4.7 MB), wiki,
notes (reviews), dreams (six dreams of 16-18 December), around (nine neighbouring topics), ideas-example
(examples/ideas_from_memory_map/). The tests that read the repository's map skip without evidence.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_idea_scoring_data import ROOT, main  # noqa: E402

MANIFEST = ROOT / "tools" / "memory_map_data.json"

if __name__ == "__main__":
    sys.exit(main(manifest=MANIFEST, description=__doc__))
