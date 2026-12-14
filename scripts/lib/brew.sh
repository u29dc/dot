#!/usr/bin/env bash
# shellcheck disable=SC2034,SC2154

install_homebrew() {
    local installer
    installer="$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)" || return $?
    /bin/bash -c "$installer"
}

# brew bundle list is slow; read each layer's entries once per run.
load_brewfile_entries() {
    local file="$1"

    [ "${DOT_BREWFILE_LOADED:-}" = "$file" ] && return 0
    DOT_BREWFILE_FORMULAE="$(brew bundle list --formula --file="$file")" || return 1
    DOT_BREWFILE_CASKS="$(brew bundle list --cask --file="$file")" || return 1
    DOT_BREWFILE_LOADED="$file"
}

brewfile_has_formula() {
    load_brewfile_entries "$1" || return 1
    printf '%s\n' "$DOT_BREWFILE_FORMULAE" | grep -Fxq "$2"
}

brewfile_has_cask() {
    load_brewfile_entries "$1" || return 1
    printf '%s\n' "$DOT_BREWFILE_CASKS" | grep -Fxq "$2"
}

brew_formula_installed() {
    brew list --formula --versions "$1" >/dev/null 2>&1
}

# Homebrew moved Vercel to a cask. Only detach an active formula, and keep
# its keg so a failed install can restore both vercel and vc without a download.
migrate_vercel() {
    local file="$1"
    local prefix

    brewfile_has_cask "$file" vercel || return 0
    brew list --cask --versions vercel >/dev/null 2>&1 && return 0
    prefix="$(brew --prefix)" || return 1
    [ -L "$prefix/var/homebrew/linked/vercel" ] || return 0
    case " ${HOMEBREW_BUNDLE_CASK_SKIP:-} " in *" vercel "*) return 0 ;; esac

    dot_progress_run_step --stream "Fetching Vercel CLI" brew fetch --cask vercel || return 1
    dot_progress_run_step --stream "Unlinking old Vercel CLI" brew unlink --formula vercel || return 1
    if dot_progress_run_step --stream "Installing Vercel CLI" brew install --cask vercel; then
        return 0
    fi
    dot_progress_run_step --stream "Restoring previous Vercel CLI" brew link --formula vercel
    return 1
}

# A different 1Password channel may have written incompatible app data.
check_onepassword_channel() {
    local file="$1" selected installed

    for selected in 1password 1password@beta 1password@nightly; do
        brewfile_has_cask "$file" "$selected" || continue
        for installed in 1password 1password@beta 1password@nightly; do
            [ "$selected" != "$installed" ] || continue
            if brew list --cask --versions "$installed" >/dev/null 2>&1; then
                dot_progress_fail "Brewfile selects $selected but $installed is installed. Match DOT_ONEPASSWORD_CHANNEL and check local layers before continuing."
                return 1
            fi
        done
    done
    return 0
}

restore_formula_link() {
    local obsolete="$1"
    local replacement="$2"

    brew unlink "$replacement" >/dev/null 2>&1 || true
    dot_progress_run_step --stream "Restoring Homebrew formula: $obsolete" brew link "$obsolete"
}

migrate_conflicting_formula() {
    local file="$1"
    local obsolete="$2"
    local replacement="$3"

    brewfile_has_formula "$file" "$replacement" || return 0
    brew_formula_installed "$obsolete" || return 0

    if brew_formula_installed "$replacement"; then
        dot_progress_run_step --stream "Unlinking Homebrew formula: $obsolete" brew unlink "$obsolete"
        if dot_progress_run_step --stream "Linking Homebrew formula: $replacement" brew link --overwrite "$replacement"; then
            return 0
        fi

        dot_progress_warn "Could not link $replacement; restoring $obsolete"
        restore_formula_link "$obsolete" "$replacement"
        return 1
    fi

    dot_progress_run_step --stream "Fetching Homebrew formula: $replacement" brew fetch "$replacement"
    dot_progress_run_step --stream "Unlinking Homebrew formula: $obsolete" brew unlink "$obsolete"
    if dot_progress_run_step --stream "Installing Homebrew formula: $replacement" brew install "$replacement"; then
        return 0
    fi

    dot_progress_warn "Could not install $replacement; restoring $obsolete"
    restore_formula_link "$obsolete" "$replacement"
    return 1
}

cleanup_obsolete_formula() {
    local file="$1"
    local obsolete="$2"
    local replacement="$3"

    brewfile_has_formula "$file" "$replacement" || return 0
    brew_formula_installed "$replacement" || return 0
    brew_formula_installed "$obsolete" || return 0

    dot_progress_run_step --stream "Removing obsolete Homebrew formula: $obsolete" brew uninstall "$obsolete"
}

prepare_brewfile_migrations() {
    local file="$1"

    load_brewfile_entries "$file" || return 1
    check_onepassword_channel "$file" || return 1
    migrate_vercel "$file" || return 1
    migrate_conflicting_formula "$file" tldr tlrc
}

finish_brewfile_migrations() {
    local file="$1"

    cleanup_obsolete_formula "$file" neofetch fastfetch
    cleanup_obsolete_formula "$file" tldr tlrc
}

install_brewfile() {
    local file="$1"

    prepare_brewfile_migrations "$file" || return $?
    if brew bundle check --no-upgrade --file="$file" >/dev/null; then
        finish_brewfile_migrations "$file"
        dot_progress_ok "Homebrew layer satisfied: ${file#"$DOTFILES_DIR"/}"
        return 0
    fi

    dot_progress_run_step --stream "Installing ${file#"$DOTFILES_DIR"/}" brew bundle install --no-upgrade --file="$file" || return $?
    finish_brewfile_migrations "$file"
}
