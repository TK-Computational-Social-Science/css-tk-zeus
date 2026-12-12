"""Zeus Protocol hackathon infrastructure.

- ``zeus.contracts``: the artifact each stage hands to the next (pydantic + exported JSON Schema)
- ``zeus.store.Run``: the run directory those artifacts live in
- ``zeus.llm.LLMClient``: logged, cached, budgeted model calls (any OpenAI-compatible API)
- ``zeus.validate``: ``zeus validate <run_dir>`` checks shapes and cross-stage rules
- ``zeus.stats``: t-tests, correlations, multiple-comparison correction
- ``zeus.pipeline``: a reference implementation of steps 1-6 that teams can replace stage by stage
"""

__version__ = "0.1.0"
