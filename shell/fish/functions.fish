# Fish function parity layer for the Zsh setup.

function fish_title
    pwd
end

function starship_theme
    set -l style (defaults read -g AppleInterfaceStyle 2>/dev/null)
    if test "$style" = Dark
        set -gx STARSHIP_CONFIG "$HOME/.config/starship/starship-dark.toml"
    else
        set -gx STARSHIP_CONFIG "$HOME/.config/starship/starship-light.toml"
    end
end

function b --wraps bun
    command bun run $argv
end

function context --wraps bunx
    command bunx contextcalc@1.4.4 --bars --depth 3 --min-tokens 1000 --sort name --output tree $argv
end

function cls
    clear
    starship_theme
end

function cat --wraps bat
    command bat --paging=never $argv
end

function find --wraps fd
    command fd $argv
end

function eza --wraps eza
    set -l args $argv
    if contains -- --tree $args; or contains -- -T $args
        command eza --icons --git-ignore -I "$EZA_DEFAULT_IGNORE" $argv
    else
        command eza --icons $argv
    end
end

function ls --wraps eza
    eza -I (printf 'Icon\r') $argv
end

function ll --wraps eza
    eza -la $argv
end

function lt --wraps eza
    eza --tree $argv
end

function tree --wraps eza
    eza -T $argv
end

function treed --wraps eza
    eza -T --only-dirs $argv
end

function htop --wraps btm
    command btm $argv
end

function top --wraps btm
    command btm $argv
end

function scc --wraps scc
    command scc --no-cocomo $argv
end

function python --wraps uv
    command uv run python $argv
end

function python3 --wraps uv
    command uv run python3 $argv
end

function virtualenv --wraps uv
    command uv venv $argv
end

function pip --wraps uv
    command uv pip $argv
end

function pip3 --wraps uv
    command uv pip $argv
end

function zed --wraps zed-preview
    if not type -q zed-preview
        echo 'zed-preview not found; install the zed@preview cask' >&2
        return 127
    end

    if test (count $argv) -eq 0
        command zed-preview .
    else
        command zed-preview $argv
    end
end

function _dot_cd_required
    set -l label $argv[1]
    set -l path $argv[2]

    if test -z "$path"
        echo "$label is not configured in setup.env" >&2
        return 1
    end

    cd -- "$path"
end

function gdrive
    _dot_cd_required DOT_GDRIVE_HOME "$DOT_GDRIVE_HOME"
end

function dropbox
    _dot_cd_required DOT_DROPBOX_HOME "$DOT_DROPBOX_HOME"
end

function dd
    dropbox $argv
end

function oo
    _dot_cd_required DOT_VAULT_HOME "$DOT_VAULT_HOME"
end

function vault
    oo $argv
end

function bfmt --wraps 'bun fmt'
    command bun --config="$DOTFILES_DIR/bunfig.toml" fmt --no-script $argv
end

function blint --wraps 'bun lint'
    command bun --config="$DOTFILES_DIR/bunfig.toml" lint --no-script $argv
end

function bup --wraps bun
    command bun update --latest $argv
end

function upd
    "$DOTFILES_DIR/terminal/bin/upd" $argv
end
