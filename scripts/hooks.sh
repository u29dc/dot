#!/bin/bash
set -euo pipefail

cd "$(dirname "$0")/.."
if [ "$(git rev-parse --show-toplevel)" != "$(pwd -P)" ] || [ ! -x .githooks/pre-commit ] || [ ! -x .githooks/commit-msg ]; then
    echo "Run this from a complete dot checkout." >&2
    exit 1
fi
current=$(git config --get core.hooksPath || true)
case "$current" in
    .githooks) exit 0 ;;
    .husky/_) ;;
    "")
        for hook in "$(git rev-parse --git-path hooks)"/*; do
            case "$hook" in *.sample) continue ;; esac
            if [ -f "$hook" ] && [ -x "$hook" ]; then
                echo "Existing Git hooks found. Review them before switching." >&2
                exit 1
            fi
        done
        ;;
    *)
        echo "Preserving custom core.hooksPath." >&2
        exit 1
        ;;
esac
git config --local core.hooksPath .githooks
test "$(git config --get core.hooksPath)" = .githooks
