#!/usr/bin/env bash
# Backups without sudo, from your own crontab (crontab -e). Two modes:
#
#   deploy/backup.sh db     on Orc: pg_dump of the trace store from the database container, kept KEEP_DAYS days
#   deploy/backup.sh runs   on Faramir: copies the run folders (the source of truth, A2) to BACKUP_TARGET
#
# Example crontab lines (see INSTALL_HU.md, step 9):
#   15 2 * * *  $HOME/zeus/src/deploy/backup.sh db   >> $HOME/zeus-db/backups/backup.log 2>&1
#   45 2 * * *  $HOME/zeus/src/deploy/backup.sh runs >> $HOME/zeus/backups.log 2>&1
#
# Settings come from the environment or from ~/zeus/secrets/backup.env (no passwords in there: pg_dump runs
# inside the container as the database user, rsync uses an SSH key).
set -euo pipefail

[ -f "$HOME/zeus/secrets/backup.env" ] && . "$HOME/zeus/secrets/backup.env"
KEEP_DAYS="${KEEP_DAYS:-14}"
stamp="$(date +%Y%m%d-%H%M)"

case "${1:-}" in
  db)
    container="${ZEUS_DB_CONTAINER:-zeus-db}"
    dir="${DB_BACKUP_DIR:-$HOME/zeus-db/backups}"
    mkdir -p "$dir"
    out="$dir/zeus_lab-$stamp.dump"
    docker exec "$container" pg_dump -U zeus -d zeus_lab -Fc > "$out.part"
    mv "$out.part" "$out"
    find "$dir" -name 'zeus_lab-*.dump' -mtime +"$KEEP_DAYS" -delete
    echo "$(date -Is) db backup $out ($(du -h "$out" | cut -f1))"
    ;;
  runs)
    src="${ZEUS_HOME:-$HOME/zeus}/runs/"
    target="${BACKUP_TARGET:?set BACKUP_TARGET, e.g. balint@orc:zeus-db/runs/ (needs an SSH key, INSTALL_HU.md step 9)}"
    # no --delete: a run removed on Faramir stays in the backup
    rsync -a --partial "$src" "$target"
    echo "$(date -Is) runs copied to $target"
    ;;
  *)
    echo "usage: $0 db|runs" >&2
    exit 2
    ;;
esac
