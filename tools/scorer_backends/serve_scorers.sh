#!/bin/bash
# Start the scorer service on Monster in tmux.   serve_scorers.sh SESSION PORT HOST CARDS BACKEND [BACKEND...]
#   CARDS: the cards to make visible (e.g. "1" or "1,0"); each backend takes IDEA_DEVICE / PAPER_DEVICE (default 0).
# The key is read from ~/.config/zeus_scorer/key (made on first use, never printed).
set -u
S=$1; PORT=$2; HOST=$3; CARDS=$4; shift 4
cd ~/mid_ideas/serve || exit 1
mkdir -p ~/.config/zeus_scorer && chmod 700 ~/.config/zeus_scorer
[ -s ~/.config/zeus_scorer/key ] || (umask 077; python3 -c "import secrets; print(secrets.token_urlsafe(32))" > ~/.config/zeus_scorer/key)
if ss -ltn 2>/dev/null | grep -q ":$PORT "; then echo "NOT STARTED: port $PORT is taken"; exit 3; fi
if tmux has-session -t "$S" 2>/dev/null; then echo "NOT STARTED: tmux session $S exists"; exit 4; fi
B=""; for b in "$@"; do B="$B --backend $b"; done
tmux new-session -d -s "$S" "cd ~/mid_ideas/serve && env HF_HOME=$HOME/frank/hf PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_VISIBLE_DEVICES=$CARDS IDEA_DEVICE=${IDEA_DEVICE:-0} PAPER_DEVICE=${PAPER_DEVICE:-0} ZEUS_SCORER_KEY=\$(cat ~/.config/zeus_scorer/key) ~/frank/venv/bin/python scorer_service.py $B --host $HOST --port $PORT --quiet > $S.log 2>&1"
for i in $(seq 1 72); do
  grep -q SCORER_SERVICE_READY $S.log 2>/dev/null && break
  tmux has-session -t "$S" 2>/dev/null || { echo "the service stopped while loading:"; tail -15 $S.log; exit 5; }
  sleep 5
done
grep -E "^loaded|SCORER_SERVICE_READY" $S.log | cut -c1-200
nvidia-smi --query-gpu=index,memory.used,memory.total --format=csv,noheader
