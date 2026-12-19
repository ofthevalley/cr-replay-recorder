#!/usr/bin/env bash
# Start the replay server from any shell (Git Bash on Windows).
cd "$(dirname "$0")" || exit 1
PYTHONUTF8=1 "${PYTHON:-python}" -u replay_server.py "$@" > out_run.log 2>&1
