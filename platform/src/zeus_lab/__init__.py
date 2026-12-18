"""Zeus Lab: the platform around the Zeus pipeline (Phase 2 of docs/integration/08_ROADMAP.md).

The run folder stays the source of truth (decision A2). The platform indexes run folders into a trace
store (zeus_lab.schema) so that runs, stages, model calls and artifacts can be listed, followed and
compared. Prompts and answers stay in the run folder's files; the store keeps pointers to them.
"""
__version__ = "0.1.0"
