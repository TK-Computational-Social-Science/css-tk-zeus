"""Fetch Levente's R literature workflow at the commit Zeus pins (step 1.8 of docs/integration/08_ROADMAP.md).

The workflow (`levente/lit-review-v2`) is a separate R project with its own history; it is not merged
into this branch (decision D5, docs/integration/07_GOVERNANCE.md, section 3.1). Zeus pins one commit of
it in tools/literature_workflow.json and this script puts that commit's files into
modules/literature_workflow/, byte for byte: every file is checked against its SHA-256, and a file that
does not match is not written. The source is this repository's git objects (after
`git fetch origin levente/lit-review-v2`), else GitHub, else --base-url.

    python tools/fetch_literature_workflow.py            # the code, inputs, docs and tests (about 380 KB)
    python tools/fetch_literature_workflow.py code       # one or more groups: code, inputs, docs, tests
    python tools/fetch_literature_workflow.py --check    # what is missing or different

The literature backends r and r-mock of zeus-run use this folder when ZEUS_LITERATURE_WORKFLOW is not
set. To move the pin to a newer commit: python tools/pin_literature_workflow.py <commit>.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_idea_scoring_data import ROOT, main  # noqa: E402

MANIFEST = ROOT / "tools" / "literature_workflow.json"

if __name__ == "__main__":
    sys.exit(main(manifest=MANIFEST, description=__doc__))
