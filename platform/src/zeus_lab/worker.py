"""The worker: takes jobs from its queues and runs each as a subprocess (step 2.4; 04, section 3.7).

    zeus-lab worker --runs /srv/zeus/runs --queues pipeline,background

Per job: its own folder (<runs>/.jobs/<job id>/: config.yaml, log.txt), a subprocess in its own session
with optional memory and CPU limits, a lease renewed every few seconds, cancel by stopping the process
group, and an import of the run folder into the trace store while it runs and when it ends, so the run
page follows the run. A pipeline job runs `zeus-run` with a fixed run_id, so a retried job resumes where
the last attempt stopped (Zeus reuses every finished call and file).

Release environments (a virtualenv and R library per pinned release) come with the deployment (step 2.7);
until then the worker runs the code it is installed with, and the job records `zeus-run`'s path.
"""
from __future__ import annotations

import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import yaml
from sqlalchemy import update
from sqlalchemy.engine import Engine

from . import importer, jobs
from . import schema as s

# Settings of zeus-run that are paths, relative to the config file (zeus.unified.PATHS).
PATH_SETTINGS = ("models", "prompts_dir", "env_file", "root", "novelty_index", "novelty_model",
                 "literature_source", "population", "literature_memory_map")
REPO = Path(__file__).resolve().parents[3]
DEFAULT_BASE = REPO / "examples"


def pipeline_config(spec: dict, runs_root: Path, job_id: str) -> dict:
    """The zeus-run settings of a pipeline job: relative paths made absolute against the job's base folder,
    the run written under the worker's runs folder, a run_id fixed per job unless the config names one."""
    config = dict(spec.get("config") or {})
    base = Path(spec.get("base_dir") or DEFAULT_BASE)
    for key in PATH_SETTINGS:
        value = config.get(key)
        if isinstance(value, str) and value and not Path(value).is_absolute():
            config[key] = str((base / value).resolve())
    study = config.get("study")              # a topic name stays; a study file is a path like the others
    if isinstance(study, str) and study.lower().endswith((".yaml", ".yml")) and not Path(study).is_absolute():
        config["study"] = str((base / study).resolve())
    config["root"] = str(runs_root)
    config.setdefault("run_id", f"lab-{job_id}")
    return config


def _limits(memory_mb: int | None, cpu_seconds: int | None):
    if not (memory_mb or cpu_seconds) or os.name != "posix":
        return None

    def apply():
        import resource
        if memory_mb:
            resource.setrlimit(resource.RLIMIT_AS, (memory_mb * 1024 * 1024,) * 2)
        if cpu_seconds:
            resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
    return apply


def _tail(path: Path, lines: int = 20) -> str:
    try:
        return "\n".join(path.read_text(encoding="utf-8", errors="replace").splitlines()[-lines:])
    except OSError:
        return ""


def _stop(proc: subprocess.Popen, grace: float = 10.0) -> None:
    """SIGTERM to the job's process group, SIGKILL after the grace period."""
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError, AttributeError):
        proc.terminate()
    try:
        proc.wait(timeout=grace)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError, AttributeError):
            proc.kill()
        proc.wait()


class Worker:
    def __init__(self, engine: Engine, runs_root, *, queues=jobs.QUEUES, name: str | None = None,
                 lease_seconds: int = 60, heartbeat: float = 5.0, import_every: float = 30.0,
                 memory_mb: int | None = None, cpu_seconds: int | None = None, zeus_run: str | None = None):
        self.engine = engine
        self.runs_root = Path(runs_root).resolve()
        self.queues = tuple(queues)
        self.name = name or f"{socket.gethostname()}:{os.getpid()}"
        self.lease_seconds = lease_seconds
        self.heartbeat = heartbeat
        self.import_every = import_every
        self.memory_mb = memory_mb
        self.cpu_seconds = cpu_seconds
        self.zeus_run = zeus_run or shutil.which("zeus-run") or "zeus-run"

    # ------------------------------------------------------------------------------------------ one job
    def _add_page_models(self, config: dict, folder: Path) -> None:
        """Endpoints and models of the Models page: the job gets a models.yaml with them added (no keys;
        its calls reach those endpoints through the gateway, ZEUS_GATEWAY_URL)."""
        from zeus.config import load_models

        from .endpoints import list_endpoints_raw, list_models, registry
        if not (list_endpoints_raw(self.engine) or list_models(self.engine)):
            return
        providers, models, _ = registry(self.engine, load_models(config.get("models")))
        path = folder / "models.yaml"
        path.write_text(yaml.safe_dump({"providers": providers, "models": models}, sort_keys=False), encoding="utf-8")
        config["models"] = str(path)

    def prepare(self, job: dict) -> tuple[list[str], Path, Path | None, dict]:
        """argv, working folder, run folder (pipeline jobs) and extra environment of a job."""
        spec = job["spec_json"]
        folder = self.runs_root / ".jobs" / job["id"]
        folder.mkdir(parents=True, exist_ok=True)
        env = {"ZEUS_LAB_JOB": job["id"]}
        if spec["kind"] == "pipeline":
            config = pipeline_config(spec, self.runs_root, job["id"])
            self._add_page_models(config, folder)
            (folder / "config.yaml").write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
            argv = [self.zeus_run, str(folder / "config.yaml")]
            if spec.get("through"):
                argv += ["--through", spec["through"]]
            env["ZEUS_RUN_ID"] = config["run_id"]
            return argv, folder, self.runs_root / config["run_id"], env
        if spec["kind"] == "module":
            from .modules import module_config
            config, source = module_config(self.engine, spec, self.runs_root, job["id"])
            self._add_page_models(config, folder)
            (folder / "config.yaml").write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
            argv = [self.zeus_run, str(folder / "config.yaml"), "--fork-from", str(source),
                    "--through", spec["stage"]]
            env["ZEUS_RUN_ID"] = config["run_id"]
            return argv, folder, self.runs_root / config["run_id"], env
        argv = [str(a) for a in spec["argv"]]
        cwd = Path(spec.get("cwd") or folder)
        run_folder = Path(spec["run_folder"]) if spec.get("run_folder") else None
        return argv, cwd, run_folder, env

    def _import(self, job: dict, run_folder: Path | None, running: bool) -> str | None:
        if run_folder is None or not run_folder.is_dir():
            return None
        try:
            summary = importer.import_run(self.engine, run_folder, contracts=not running)
        except Exception as exc:  # noqa: BLE001  a half-written folder must not stop the job
            print(f"[worker] import of {run_folder} failed: {exc}", file=sys.stderr)
            return None
        with self.engine.begin() as conn:
            values = dict(source="platform", created_by=job.get("created_by"))
            if running:
                values["status"] = "running"
            conn.execute(update(s.run).where(s.run.c.id == summary["key"]).values(**values))
        return summary["key"]

    def execute(self, job: dict) -> dict:
        try:
            argv, cwd, run_folder, extra_env = self.prepare(job)
        except Exception as exc:  # noqa: BLE001  a bad spec fails the job, not the worker
            jobs.finish(self.engine, job["id"], self.name, "failed", error=f"could not prepare: {exc}")
            return jobs.get(self.engine, job["id"])
        log_path = self.runs_root / ".jobs" / job["id"] / "log.txt"
        jobs.update_fields(self.engine, job["id"], log_path=str(log_path),
                           run_folder=str(run_folder) if run_folder else None)
        env = {**os.environ, **extra_env}
        with log_path.open("a", encoding="utf-8") as log:
            log.write(f"[worker {self.name}] attempt {job['attempts']}: {' '.join(argv)}\n")
            log.flush()
            proc = subprocess.Popen(argv, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT,
                                    stdin=subprocess.DEVNULL, start_new_session=True,
                                    preexec_fn=_limits(self.memory_mb, self.cpu_seconds))
            cancelled = lost = False
            last_import = time.monotonic()
            while True:
                try:
                    code = proc.wait(timeout=self.heartbeat)
                    break
                except subprocess.TimeoutExpired:
                    pass
                if not jobs.renew(self.engine, job["id"], self.name, self.lease_seconds):
                    lost = True
                elif (jobs.get(self.engine, job["id"]) or {}).get("cancel_requested"):
                    cancelled = True
                if cancelled or lost:
                    log.write(f"[worker {self.name}] {'cancel requested' if cancelled else 'lease lost'}: stopping\n")
                    log.flush()
                    _stop(proc)
                    code = proc.returncode
                    break
                if time.monotonic() - last_import >= self.import_every:
                    key = self._import(job, run_folder, running=True)
                    if key:
                        jobs.update_fields(self.engine, job["id"], run_key=key)
                    last_import = time.monotonic()
        key = self._import(job, run_folder, running=False)
        if lost:
            return jobs.get(self.engine, job["id"])           # the job is someone else's now
        if cancelled:
            status, error = "cancelled", "cancelled by request"
        elif code == 0:
            status, error = "done", None
        else:
            status, error = "failed", _tail(log_path) or f"exit code {code}"
        jobs.finish(self.engine, job["id"], self.name, status, exit_code=code, error=error, run_key=key)
        return jobs.get(self.engine, job["id"])

    # ------------------------------------------------------------------------------------------ the loop
    def run_once(self) -> dict | None:
        job = jobs.claim(self.engine, self.name, self.queues, self.lease_seconds)
        return self.execute(job) if job else None

    def run_forever(self, poll: float = 2.0) -> None:
        print(f"[worker {self.name}] queues {', '.join(self.queues)}; runs in {self.runs_root}", flush=True)
        while True:
            done = self.run_once()
            if done:
                print(f"[worker] job {done['id']}: {done['status']}", flush=True)
            else:
                time.sleep(poll)
