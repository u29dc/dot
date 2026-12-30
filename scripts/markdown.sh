#!/usr/bin/env bash
set -euo pipefail

BUFFER_PATH="${1:-stdin.md}"
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
COMPACTOR="$SCRIPT_DIR/markdown.py"

export PATH="$HOME/.bun/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

# Editor input must never trigger an npm download or a project script.
if command -v bun >/dev/null 2>&1; then
    bun --no-env-file --config="$SCRIPT_DIR/../bunfig.toml" fmt --no-script --stdin-filepath="$BUFFER_PATH" | "$COMPACTOR"
else
    "$COMPACTOR"
fi
