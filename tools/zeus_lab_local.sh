#!/usr/bin/env bash
# Zeus Lab on your own computer: the pages, a worker and the model gateway, all on 127.0.0.1, with
# everything (database, runs, keys, logs) in ~/zeus-lab-local, never in the repository.
#
#   tools/zeus_lab_local.sh setup      # once: a venv in ~/zeus-lab-local/venv, the secret files, gateway.yaml
#   tools/zeus_lab_local.sh start      # pages http://127.0.0.1:8100, gateway http://127.0.0.1:8200, worker
#   tools/zeus_lab_local.sh restart    # after you change secrets/gateway.env (your provider keys)
#   tools/zeus_lab_local.sh stop | status
#
# Provider keys go into ~/zeus-lab-local/secrets/gateway.env (only the gateway reads it); keys of your own
# endpoints can also be added on the Models page, where they are stored encrypted.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HOME_DIR="${ZEUS_LAB_LOCAL:-$HOME/zeus-lab-local}"
VENV="$HOME_DIR/venv"
SECRETS="$HOME_DIR/secrets"
export ZEUS_LAB_DB="sqlite:///$HOME_DIR/zeus_lab.db"
export ZEUS_LAB_RUN_ROOTS="$HOME_DIR/runs"

load() { set -a; for f in "$SECRETS/lab.env" "$SECRETS/worker.env"; do [ -f "$f" ] && . "$f"; done; set +a; }
pid_of() { cat "$HOME_DIR/$1.pid" 2>/dev/null || true; }
alive() { local p; p="$(pid_of "$1")"; [ -n "$p" ] && kill -0 "$p" 2>/dev/null; }

start_one() {   # name, command...
  local name="$1"; shift
  if alive "$name"; then echo "$name already running (pid $(pid_of "$name"))"; return; fi
  nohup "$@" > "$HOME_DIR/$name.log" 2>&1 < /dev/null &
  echo $! > "$HOME_DIR/$name.pid"
  echo "$name started (pid $(pid_of "$name"), log $HOME_DIR/$name.log)"
}

stop_one() {
  if alive "$1"; then kill "$(pid_of "$1")" && echo "$1 stopped"; fi
  rm -f "$HOME_DIR/$1.pid"
}

case "${1:-}" in
  setup)
    mkdir -p "$HOME_DIR/runs" "$SECRETS" && chmod 700 "$SECRETS"
    [ -x "$VENV/bin/python" ] || python3 -m venv "$VENV"
    "$VENV/bin/pip" install -q -e "$REPO/python" -e "$REPO/platform"
    if [ ! -f "$SECRETS/gateway.env" ]; then
      printf '%s=\n' BIFROST_BASE_URL BIFROST_VIRTUAL_KEY GENAI4SCI_BASE_URL GENAI4SCI_API_KEY OPENAI_API_KEY \
        ANTHROPIC_API_KEY GEMINI_API_KEY ZEUS_SCORER_URL ZEUS_SCORER_KEY > "$SECRETS/gateway.env"
    fi
    [ -f "$SECRETS/worker.env" ] || echo "ZEUS_GATEWAY_TOKEN=zl-$("$VENV/bin/python" -c 'import secrets; print(secrets.token_urlsafe(32))')" > "$SECRETS/worker.env"
    [ -f "$SECRETS/lab.env" ] || echo "ZEUS_LAB_SECRET_KEY=$("$VENV/bin/zeus-lab" secret-key)" > "$SECRETS/lab.env"
    chmod 600 "$SECRETS"/*
    cat > "$HOME_DIR/gateway.yaml" <<YAML
models_file: $REPO/models.yaml
secrets_file: secrets/gateway.env
bodies_dir: llm
default_concurrency: 4
sandbox_share: 0.5
timeout: 600
YAML
    load
    "$VENV/bin/zeus-lab" init
    "$VENV/bin/zeus-lab" token ensure worker --kind service --from-env ZEUS_GATEWAY_TOKEN
    echo "ready. Put your keys into $SECRETS/gateway.env, then: $0 start"
    ;;
  start)
    [ -x "$VENV/bin/zeus-lab" ] || { echo "run: $0 setup" >&2; exit 1; }
    load
    cd "$HOME_DIR"
    start_one gateway "$VENV/bin/zeus-lab" gateway --config "$HOME_DIR/gateway.yaml" --host 127.0.0.1 --port 8200
    start_one serve "$VENV/bin/zeus-lab" serve --host 127.0.0.1 --port 8100
    export PATH="$VENV/bin:$PATH" ZEUS_GATEWAY_URL=http://127.0.0.1:8200     # the worker's runs: via the gateway
    start_one worker "$VENV/bin/zeus-lab" worker --runs "$HOME_DIR/runs" --queues pipeline,background
    echo "pages: http://127.0.0.1:8100"
    ;;
  stop)
    for n in worker serve gateway; do stop_one "$n"; done
    ;;
  restart)
    "$0" stop; sleep 1; "$0" start
    ;;
  status)
    for n in serve worker gateway; do
      if alive "$n"; then echo "$n: running (pid $(pid_of "$n"))"; else echo "$n: stopped"; fi
    done
    ;;
  *)
    echo "usage: $0 setup|start|stop|restart|status" >&2; exit 2
    ;;
esac
