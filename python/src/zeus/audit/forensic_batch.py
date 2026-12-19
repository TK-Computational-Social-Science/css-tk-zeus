"""Batch runner for the Forensic Metascience AI Toolkit: one process, many tool calls.

Runs WHERE THE TOOLKIT IS INSTALLED (its own venv or the zeus-forensic container), so it imports nothing
from Zeus. Zeus (zeus.audit.forensic) starts it once per audit instead of `metascience tool run` once per
check, which costs several seconds of imports per call.

stdin:  one JSON object per line, {"id": ..., "tool": "grim_check", "args": {...}}
stdout: first {"meta": {"toolkit_version": ..., "tools": n}}, then one line per call:
        {"id": ..., "tool": ..., "started": ISO, "ended": ISO, "result": {...}}

Every call goes through `ToolSpec.call`, the same gates the toolkit's own MCP server and
`metascience tool run` apply (a missing printed precision is refused, not guessed). A call that raises
returns {"error": ..., "severity": "indeterminate"}, as the toolkit's CLI does. Library progress output
goes to stderr so stdout stays JSON lines.

The toolkit is PolyForm Noncommercial with additional terms (no commercial use, at most 500 papers
without written permission, credit in public outputs): see docs/audit/FORENSIC.md.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import json
import sys


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds")


def _emit(record: dict) -> None:
    sys.__stdout__.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
    sys.__stdout__.flush()


def main() -> int:
    try:
        with contextlib.redirect_stdout(sys.stderr):
            from forensic_metascience_ai_toolkit import registry
            try:
                from forensic_metascience_ai_toolkit.version import __version__ as version
            except ImportError:
                version = "unknown"
    except Exception as exc:  # noqa: BLE001 -- reported to Zeus as one line, not a traceback
        _emit({"meta": {"error": f"toolkit not importable: {type(exc).__name__}: {exc}"}})
        return 3
    _emit({"meta": {"toolkit_version": version, "tools": len(registry.BY_NAME)}})
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        started = _now()
        try:
            job = json.loads(line)
            name, args = job["tool"], job.get("args") or {}
        except (ValueError, KeyError, TypeError) as exc:
            _emit({"id": None, "started": started, "ended": _now(),
                   "result": {"error": f"bad request line: {exc}", "severity": "indeterminate"}})
            continue
        spec = registry.BY_NAME.get(name)
        if spec is None:
            result = {"error": f"unknown tool: {name}", "severity": "indeterminate"}
        else:
            unknown = sorted(set(args) - {p.name for p in spec.params})
            if unknown:
                # As the toolkit's CLI: a misspelled argument is refused, never dropped.
                result = {"error": f"{name} has no parameter(s) {unknown}", "severity": "indeterminate"}
            else:
                with contextlib.redirect_stdout(sys.stderr):
                    try:
                        result = spec.call(args)
                    except Exception as exc:  # noqa: BLE001
                        result = {"error": f"{type(exc).__name__}: {exc}", "severity": "indeterminate"}
        _emit({"id": job.get("id"), "tool": name, "started": started, "ended": _now(), "result": result})
    return 0


if __name__ == "__main__":
    sys.exit(main())
