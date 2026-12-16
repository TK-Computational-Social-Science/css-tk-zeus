#!/bin/bash
# Build one literature memory map: search -> evidence rows -> pages -> checks.
#
#   tools/map_build/build.sh tools/map_build/scopes/school_funding.py [WORK_DIR]
#
# WORK_DIR (default: map_builds/<name>, not in git) gets its own copy of the scripts, the scope as scope.py, and the
# caches of every step. A run that stops can be started again with the same command: finished work is read from the
# cache and not paid for twice. Keys are read from the environment or from .env at the top of the repository
# (see README.md here). MAP_DRY=1 only prepares the folder and runs nothing.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(cd "$HERE/../.." && pwd)"
SCOPE="${1:?give a scope file, e.g. tools/map_build/scopes/school_funding.py}"
[ -f "$SCOPE" ] || { echo "no such scope file: $SCOPE"; exit 2; }
NAME="$(python3 -c 'import runpy, sys; print(runpy.run_path(sys.argv[1])["NAME"])' "$SCOPE")" || exit 2
W="${2:-$ROOT/map_builds/$NAME}"
mkdir -p "$W" || exit 2
cp "$HERE"/lit_search.py "$HERE"/map_evidence.py "$HERE"/build_map.py "$HERE"/check_map.py "$W"/ && cp "$SCOPE" "$W/scope.py" || exit 2
echo "map $NAME: work folder $W"
[ "${MAP_DRY:-0}" = "1" ] && { echo "MAP_DRY=1: folder prepared, nothing run"; exit 0; }
if [ -f "$ROOT/.env" ]; then set -a; . "$ROOT/.env"; set +a; fi
cd "$W" || exit 2
echo "START $(date '+%F %T')" >> run.out
python3 lit_search.py > lit_search_run.out 2>&1; rc=$?; echo "LIT_EXIT $rc $(date +%T)" >> run.out
[ $rc -eq 0 ] || { echo "stopped in the search (exit $rc): see $W/lit_search_run.out. Finished work is cached: run again."; exit $rc; }
python3 map_evidence.py > map_evidence_run.out 2>&1; rc=$?; echo "EV_EXIT $rc $(date +%T)" >> run.out
[ $rc -eq 0 ] || { echo "stopped in the evidence step (exit $rc): see $W/map_evidence_run.out. Run again."; exit $rc; }
python3 build_map.py >> map_evidence_run.out 2>&1; rc=$?; echo "PAGES_EXIT $rc $(date +%T)" >> run.out
[ $rc -eq 0 ] || { echo "stopped while writing the pages (exit $rc): see $W/map_evidence_run.out"; exit $rc; }
python3 check_map.py 10 > check_last.out 2>&1; tail -1 check_last.out
echo "CHAIN_DONE $(date '+%F %T')" >> run.out
echo "The map is in $W/memory_map. Read $W/check_last.out (ten random rows are printed next to their abstracts), then:"
echo "  cp -r $W/memory_map $ROOT/memory_maps/$NAME && python tools/map_readme.py memory_maps/$NAME"
