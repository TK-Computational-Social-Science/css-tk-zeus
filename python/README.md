# zeus (Python)

Python package of the Zeus Protocol. See the README in the repository root:
https://github.com/TK-Computational-Social-Science/css-tk-zeus

## Unified pipeline

From the repository root, install the package in the local environment used by the launcher.

```bash
uv venv --python 3.11 python/.venv
uv pip install --python python/.venv/bin/python -e './python[dev]'
mkdir -p python/.venv/r-library
export R_LIBS_USER="$PWD/python/.venv/r-library"
Rscript -e 'install.packages(c("httr","jsonlite","dplyr","purrr","tibble","tidyr","curl","pdftools","xml2"), lib=Sys.getenv("R_LIBS_USER"), repos="https://cloud.r-project.org")'
```

The mock profile uses fixture literature and the R treatment stage. It completes one feedback round and produces selected-idea TeX drafts. The R subprocess in the treatment stage uses the `r/` source in the checkout.

```bash
python/.venv/bin/zeus-run examples/zeus_mock.yaml
python/.venv/bin/python contracts/check_contract.py \
  contracts/examples/unified_pipeline.contract.yaml runs/unified-upstream-mock
python/.venv/bin/python tools/render_zeus_run.py runs/unified-upstream-mock
python tools/sync_prompts.py --check
python/.venv/bin/python -m pytest python/tests -q
```

Use a new run ID for a different configuration. To exercise R literature offline, set `literature_backend` to `r-mock` or `r-v2-mock` in a fresh mock profile. Both use fixture responses.

Live runs default to provided literature. The concept checkpoint copies the existing Markdown to `literature_review_dependent_variable.md` in the run folder. Use `literature_source` or place `literature_review.md` next to the study YAML to supply a review. For affective polarization, Zeus falls back to the bundled corrected review. For other studies, supply a review or explicitly choose a search backend.

`./tools/run_zeus_live --through setup` resolves the study and model roles with zero model calls. `--through concept` also copies and publishes the provided literature. Later model stages use the configured credentials. Use the root `.env` for `BIFROST_BASE_URL` and `BIFROST_VIRTUAL_KEY` with the TK roles.

For live searches, select `r` or `r-v2` and provide `SEMANTIC_SCHOLAR_API_KEY`, `ZEUS_LITERATURE_BASE_URL`, `ZEUS_LITERATURE_API_KEY`, and `ZEUS_LITERATURE_MODEL`. Use a model endpoint that accepts structured JSON. The opt-in v2 backend uses the fast tier and can use `OPENALEX_API_KEY` for supplementary searches. Set `max_calls`, `max_search_requests`, and `max_code` in the profile. The manifest records incomplete and budget-stopped stages.

`prescreen_model` defaults to the first reviewer. Profiles may omit `min_valid_reviews` or set it to `1`. The upstream rule uses a strict majority of valid keep votes and zero valid ethics failures. See the [handoff](../contracts/PIPELINE_HANDOFF.md) for stage ownership and artifact details.
