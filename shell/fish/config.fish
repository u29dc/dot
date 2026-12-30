# Fish entrypoint. Keep this compact and source shared functions from
# ~/.config/fish/functions.fish.

# Dotfiles checkout and machine-local setup facts. Resolve the checkout from
# this symlinked config so the repository can live anywhere.
if not set -q DOTFILES_DIR
    set -l dot_fish_config (path resolve (status filename))
    set -gx DOTFILES_DIR (path dirname (path dirname (path dirname "$dot_fish_config")))
end
set -q DOT_ENV_FILE; or set -gx DOT_ENV_FILE "$DOTFILES_DIR/setup.env"
set -q DOT_FISH_ENV_FILE; or set -gx DOT_FISH_ENV_FILE "$HOME/.config/dot/env.fish"

if test -f "$DOT_FISH_ENV_FILE"
    source "$DOT_FISH_ENV_FILE"
end

set -q TOOLS_HOME; or set -gx TOOLS_HOME "$HOME/.tools"
set -q CARGO_HOME; or set -gx CARGO_HOME "$HOME/.cargo"

set -q CHO_HOME; or set -gx CHO_HOME "$TOOLS_HOME/cho"
set -q FIN_HOME; or set -gx FIN_HOME "$TOOLS_HOME/fin"
set -q TAO_HOME; or set -gx TAO_HOME "$TOOLS_HOME/tao"

set -q CHO; or set -gx CHO "$CHO_HOME/cho"
set -q FIN; or set -gx FIN "$FIN_HOME/fin"
set -q TAO; or set -gx TAO "$TAO_HOME/tao"

set -q HOMEBREW_NO_ENV_HINTS; or set -gx HOMEBREW_NO_ENV_HINTS 1
set -q BAT_PAGER; or set -gx BAT_PAGER ""
set -q EZA_DEFAULT_IGNORE; or set -gx EZA_DEFAULT_IGNORE "node_modules|.cache|cache|dist|build|.next|.nuxt|.turbo|coverage|.pytest_cache|__pycache__|.venv|venv|.env"

# Runtime PATH. One ordered call preserves Zsh parity while --path avoids
# mutating Fish universal variables. App bundle binaries go last, as in Zsh.
set -gx PATH (path filter -d -- (string match '/*' -- $PATH))
fish_add_path --path --move \
    "$HOME/.bun/bin" \
    "$HOME/bin" \
    /opt/homebrew/bin \
    /opt/homebrew/sbin \
    "$HOME/.local/bin" \
    "$CARGO_HOME/bin"

fish_add_path --path --append "$HOME/.codex/packages/standalone/bin"

if status is-interactive
    if test -f "$HOME/.config/fish/functions.fish"
        source "$HOME/.config/fish/functions.fish"
    else if test -f "$DOTFILES_DIR/shell/fish/functions.fish"
        source "$DOTFILES_DIR/shell/fish/functions.fish"
    end

    set -g fish_greeting
    functions -q starship_theme; and starship_theme

    for init_file in (/bin/bash "$DOTFILES_DIR/scripts/shell-init.sh" fish)
        source "$init_file"
    end

    if test -f "$HOME/.config/broot/launcher/fish/br"
        source "$HOME/.config/broot/launcher/fish/br"
    end
end

if test -f "$HOME/.config/fish/local.fish"
    source "$HOME/.config/fish/local.fish"
end
