#!/usr/bin/env bash
# System update function

# shellcheck disable=SC2154
# shellcheck source=scripts/lib/progress.sh
source "$DOTFILES_DIR/scripts/lib/progress.sh"

# Ask Homebrew to check :latest downloads and use its normal bundle-version
# checks for self-updaters. Full --greedy also forces stale installer receipts.
upd_inventory() {
    local json rows kind token metadata classified
    formulae=()
    casks=()
    manual=()
    automatic=()
    json="$(brew outdated --greedy-latest --json=v2)" || return 1
    rows="$(jq -rs '
        def package:
            if type == "string" and
               test("^[A-Za-z0-9_+@][A-Za-z0-9_+@.-]*(/[A-Za-z0-9_+@][A-Za-z0-9_+@.-]*){0,2}\\z")
            then . else error("invalid package name") end;
        if length != 1 or (.[0].formulae | type) != "array" or (.[0].casks | type) != "array"
        then error("invalid Homebrew inventory") else .[0] end |
        [(.formulae[] | ["formula", (.name | package)]),
         (.casks[] | ["cask", ((.token // .full_token // .name) | package)])] |
        if length != (unique | length) then error("duplicate packages") else .[] end | @tsv
    ' <<<"$json")" || return 1
    while read -r kind token; do
        case "$kind" in
            formula) formulae+=("$token") ;;
            cask) casks+=("$token") ;;
        esac
    done <<<"$rows"

    [ "${#casks[@]}" -gt 0 ] || return 0
    # Require a complete metadata match before passing any tokens to upgrade.
    metadata="$(brew info --cask --json=v2 "${casks[@]}")" || return 1
    classified="$(jq -rs --args '
        if length != 1 or (.[0].casks | type) != "array" or
           (.[0].casks | map(.token // .full_token // .name) | sort) != ($ARGS.positional | sort)
        then error("missing cask metadata") else .[0].casks[] end |
        (if (.artifacts | type) != "array" or (.artifacts | length) == 0 or
            any(.artifacts[]; type != "object" or length == 0)
        then error("invalid cask artifacts")
        elif any(.artifacts[] | select(has("installer")) | .installer;
                 type != "array" or length == 0 or any(.[]; type != "object" or length == 0))
        then error("invalid installer metadata")
        elif any(.artifacts[] | .installer[]?; has("manual"))
        then "manual" else "automatic" end) as $kind |
        [$kind, (.token // .full_token // .name)] | @tsv
    ' "${casks[@]}" <<<"$metadata")" || return 1
    while read -r kind token; do
        case "$kind" in
            manual) manual+=("$token") ;;
            automatic) automatic+=("$token") ;;
        esac
    done <<<"$classified"
}

upd_summary() {
    local label="$1" item summary="" count=0
    shift
    [ "$#" -gt 0 ] || return 0
    for item in "$@"; do
        if [ "$count" -eq 6 ]; then
            summary="$summary, and $(($# - count)) more"
            break
        fi
        summary="${summary:+$summary, }$item"
        count=$((count + 1))
    done
    dot_progress_info "$label ($#): $summary"
}

upd_step() {
    local result=0
    dot_progress_run_step "$@" || result=$?
    case "$result" in
        0) ;;
        130 | 143)
            dot_progress_warn "Update interrupted."; return 130
            ;;
        *) failed=1 ;;
    esac
}

upd_sudo() {
    local require_sudo="${1:-0}"
    [ "$require_sudo" -gt 0 ] || return 0

    if ! command -v sudo >/dev/null 2>&1; then
        return 0
    fi

    if sudo -n true >/dev/null 2>&1; then
        sudo -n -v >/dev/null 2>&1 || true
        return 0
    fi

    if [ ! -t 0 ] || [ ! -t 1 ]; then
        echo -e "${YELLOW}[WARN]${RESET} Sudo may be requested during cask upgrade (no interactive TTY)."
        return 0
    fi

    printf '%b[RUN ]%b Please enter your password...\n' "$BLUE" "$RESET"
    if sudo -v; then
        if sudo -n true >/dev/null 2>&1; then
            printf '%b[OK  ]%b Administrator session ready.\n' "$BLUE" "$RESET"
        else
            echo -e "${YELLOW}[WARN]${RESET} Sudo credentials cannot be cached on this system; prompts may still appear during cask upgrades."
        fi
        return 0
    fi

    echo -e "${RED}[FAIL]${RESET} Failed to authenticate sudo session."
    return 1
}

# Services run as root can leave unwritable executable directories in old
# kegs. Defer only affected formulae for this run, never change ownership.
upd_guard_cleanup() {
    local prefix="${HOMEBREW_PREFIX:-/opt/homebrew}" dir keg rack name
    local cellar="${HOMEBREW_CELLAR:-$prefix/Cellar}"
    for dir in "$cellar"/*/*/{bin,sbin}; do
        [ -d "$dir" ] && [ ! -L "$dir" ] && [ ! -w "$dir" ] || continue
        keg="${dir%/*}"
        rack="${keg%/*}"
        name="${rack##*/}"
        [ -d "$prefix/opt/$name" ] && [ ! "$keg" -ef "$prefix/opt/$name" ] || continue
        case ",$HOMEBREW_NO_CLEANUP_FORMULAE," in
            *",$name,"*) continue ;;
        esac
        HOMEBREW_NO_CLEANUP_FORMULAE="${HOMEBREW_NO_CLEANUP_FORMULAE:+$HOMEBREW_NO_CLEANUP_FORMULAE,}$name"
        dot_progress_warn "Cleanup deferred for $name. Old directory is not writable: $dir (see SETUP.md)."
    done
    return 0
}

upd_codex_postflight() {
    local codex="${HOMEBREW_PREFIX:-/opt/homebrew}/bin/codex"
    local visible_codex result=0 report
    if [ ! -x "$codex" ]; then
        dot_progress_skip "Codex postflight (Brew Codex CLI not installed)."
        return 0
    fi
    visible_codex="$(zsh -lic 'command -v codex' 2>/dev/null || true)"
    if [ "$visible_codex" != "$codex" ]; then
        dot_progress_fail "Login shell Codex resolves to ${visible_codex:-missing}; expected $codex."
        result=1
    fi
    # A package update should never start a remote session or restart a live daemon.
    if ! "$codex" login status >/dev/null 2>&1; then
        dot_progress_warn "Check 'codex login status'. To sign in, use 'codex login'."
    fi
    if ! report="$("$codex" doctor --json | jq -ers '
        if length == 1 then .[0].overallStatus | strings else empty end
    ')"; then
        dot_progress_fail "Cannot read Codex diagnostics. Run '$codex doctor --summary'."
        return 1
    fi
    case "$report" in
        ok) dot_progress_ok "Codex doctor reports ok." ;;
        warning) dot_progress_warn "Codex doctor reported warnings. Run '$codex doctor --summary'." ;;
        *)
            dot_progress_fail "Codex doctor failed. Run '$codex doctor --summary' for details."
            result=1
            ;;
    esac
    return "$result"
}

upd() {
    local RED="$DOT_PROGRESS_RED" BLUE="$DOT_PROGRESS_BLUE" YELLOW="$DOT_PROGRESS_YELLOW" RESET="$DOT_PROGRESS_RESET"
    local start=$SECONDS failed=0 changed=0 mode=full taps
    local -a formulae casks manual automatic
    local usage="Usage: upd [--check | --quick | --help]"
    [ "$#" -le 1 ] || {
        echo "$usage" >&2; return 2
    }
    case "${1-}" in
        "") ;;
        --check) mode=check ;;
        --quick) mode=quick ;;
        --help | -h)
            echo "$usage"
            echo "Check uses local metadata. Quick skips cleanup and Codex postflight."; return 0
            ;;
        *)
            echo "$usage" >&2; return 2
            ;;
    esac
    if ! command -v brew >/dev/null || ! command -v jq >/dev/null; then
        dot_progress_fail "upd requires Homebrew and jq (brew install jq)."
        return 1
    fi

    if [ "$mode" != check ]; then
        dot_progress_run_step "Refreshing Homebrew metadata" brew update || return $?
    fi
    # The explicit refresh above is sufficient. --check never requests a refresh.
    local -x HOMEBREW_NO_AUTO_UPDATE=1
    upd_inventory || {
        dot_progress_fail "Cannot verify Homebrew inventory. No upgrades attempted."; return 1
    }
    upd_summary "Formulae" ${formulae[@]+"${formulae[@]}"}
    upd_summary "Casks" ${automatic[@]+"${automatic[@]}"}
    if [ "${#formulae[@]}" -eq 0 ] && [ "${#casks[@]}" -eq 0 ]; then
        dot_progress_ok "No pending Homebrew updates."
    fi
    if [ "$mode" = check ]; then
        upd_summary "Manual-install casks" ${manual[@]+"${manual[@]}"}
        return 0
    fi

    if [ "$mode" = quick ] && [ "${#formulae[@]}" -eq 0 ] && [ "${#automatic[@]}" -eq 0 ]; then
        upd_summary "Manual-install casks skipped" ${manual[@]+"${manual[@]}"}
        return 0
    fi

    local -x HOMEBREW_NO_CLEANUP_FORMULAE="${HOMEBREW_NO_CLEANUP_FORMULAE:-}"
    local -x HOMEBREW_NO_INSTALL_CLEANUP=1
    upd_guard_cleanup
    if [ "${#formulae[@]}" -gt 0 ]; then
        if [[ "${formulae[*]}" == */* ]]; then
            taps="$(brew tap)" || return 1
            if ! grep -Fxq homebrew/core <<<"$taps"; then
                upd_step --stream "Preparing Homebrew core tap" brew tap --force homebrew/core || return $?
            fi
        fi
        if [ "$failed" -eq 0 ]; then
            changed=1
            upd_step "Upgrading formulae" brew upgrade --formula || return $?
        fi
    fi
    if [ "$failed" -eq 0 ] && [ "${#automatic[@]}" -gt 0 ]; then
        upd_sudo "${#automatic[@]}" || return 1
        changed=1
        upd_step --stream "Upgrading casks" brew upgrade --cask --greedy-latest "${automatic[@]}" || return $?
    fi
    # With no upgrade attempted the original snapshot still covers every candidate.
    if [ "$changed" -eq 1 ]; then
        upd_inventory || {
            dot_progress_fail "Unable to verify remaining updates."; return 1
        }
    fi
    upd_summary "Manual-install casks skipped" ${manual[@]+"${manual[@]}"}
    if [ "${#formulae[@]}" -gt 0 ] || [ "${#automatic[@]}" -gt 0 ]; then
        upd_summary "Remaining formulae" ${formulae[@]+"${formulae[@]}"}
        upd_summary "Remaining casks" ${automatic[@]+"${automatic[@]}"}
        dot_progress_warn "Review pinned or held packages."
        failed=1
    fi
    # Keep recovery material if an upgrade failed or verification is incomplete.
    if [ "$mode" = full ] && [ "$failed" -eq 0 ]; then
        upd_step "Removing stale dependencies" brew autoremove || return $?
        if [ "$failed" -eq 0 ]; then
            upd_step "Cleaning old versions and cache" brew cleanup -s --prune=all || return $?
        fi
        upd_codex_postflight || failed=1
        # Report updates without changing either Mac's shared manifest or lockfile.
        if ! (cd "$DOTFILES_DIR" && bun --no-env-file outdated --no-progress); then
            dot_progress_warn "Could not check dot tooling updates. Run bun outdated in dot."
        fi
    fi
    if [ "$failed" -ne 0 ]; then
        dot_progress_fail "Homebrew update finished with errors."
        return 1
    fi
    dot_progress_ok "Homebrew update complete in $(dot_progress_format_time "$((SECONDS - start))")."
}
