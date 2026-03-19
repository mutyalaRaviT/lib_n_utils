#!/usr/bin/env bash
# run_lang_server.sh — Start the LineageQ multi-kernel REPL server
# Supports: Haskell, Python, Elixir, Clojure, ClojureScript

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# GHCup env needed for IHaskell kernel
source ~/.ghcup/env 2>/dev/null || true

# zeromq paths for IElixir kernel
export C_INCLUDE_PATH="/opt/homebrew/opt/zeromq/include${C_INCLUDE_PATH:+:$C_INCLUDE_PATH}"
export LIBRARY_PATH="/opt/homebrew/opt/zeromq/lib${LIBRARY_PATH:+:$LIBRARY_PATH}"

# Ensure IHaskell is on PATH
export PATH="$HOME/.cabal/bin:$PATH"

NOTEBOOKS_DIR="$SCRIPT_DIR/notebooks"
SESSIONS_DIR="$SCRIPT_DIR/sessions"
mkdir -p "$NOTEBOOKS_DIR" "$SESSIONS_DIR"

# Start Jupyter notebook server if not already running on :8888
if ! jupyter notebook list 2>/dev/null | grep -q "localhost:8888"; then
  echo "[*] Starting Jupyter at :8888 (notebook-dir: $NOTEBOOKS_DIR)"
  jupyter notebook --notebook-dir="$NOTEBOOKS_DIR" --no-browser --port=8888 &
  sleep 2
fi

echo "[*] Starting lang_server from $SCRIPT_DIR"
python3 "$SCRIPT_DIR/api_server.py" "$@"
