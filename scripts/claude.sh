#!/usr/bin/env bash
# Merge agents/claude.json into the machine-local Claude settings file.
set -euo pipefail

DOTFILES_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/lib/progress.sh
source "$DOTFILES_DIR/scripts/lib/progress.sh"
# shellcheck source=scripts/lib/env.sh
source "$DOTFILES_DIR/scripts/lib/env.sh"
# shellcheck source=scripts/lib/links.sh
source "$DOTFILES_DIR/scripts/lib/links.sh"
# shellcheck source=scripts/lib/agents.sh
source "$DOTFILES_DIR/scripts/lib/agents.sh"

agent_config_main sync_claude_settings "" "$@"
