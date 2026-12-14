#!/usr/bin/env bash
# System update function

# shellcheck disable=SC2154
# shellcheck source=scripts/lib/progress.sh
source "$DOTFILES_DIR/scripts/lib/progress.sh"

# One greedy snapshot covers both package types. Empty arrays are a success,
# while unreadable inventories must never be reported as up to date.
upd_inventory() {
    local json rows kind token metadata classified
    formulae=()
    casks=()
    manual=()
    automatic=()
    json="$(brew outdated --greedy --json=v2)" || return 1
    rows="$(jq -rs '
        def package: if type == "string" and test("^[A-Za-z0-9_+@.][A-Za-z0-9_+@./-]*$")
                     then . else error("invalid package name") end;
        if length != 1 or (.[0].formulae | type) != "array" or (.[0].casks | type) != "array"
        then error("invalid Homebrew inventory") else .[0] end |
        (.formulae[] | ["formula", (.name | package)]),
        (.casks[] | ["cask", ((.token // .full_token // .name) | package)]) | @tsv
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
        (if (.artifacts | type) != "array" then error("missing cask artifacts")
        elif any(.artifacts[] | objects | .installer? // [] | .[] | objects; has("manual"))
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
    local mode="${2:-prompt}"
    [ "$require_sudo" -gt 0 ] || return 0

    if ! command -v sudo >/dev/null 2>&1; then
        return 0
    fi

    if sudo -n true >/dev/null 2>&1; then
        if [ "$mode" = "refresh" ]; then
            sudo -n -v >/dev/null 2>&1 || true
        fi
        return 0
    fi

    if [ "$mode" = "refresh" ]; then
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

upd_codex_postflight() {
    local codex=/opt/homebrew/bin/codex
    local visible_codex result=0 install_dir="$HOME/.codex/packages/standalone/bin"
    if [ ! -x "$codex" ]; then
        dot_progress_skip "Codex postflight (Brew Codex CLI not installed)."
        return 0
    fi
    visible_codex="$(zsh -lic 'command -v codex' 2>/dev/null || true)"
    if [ "$visible_codex" != "$codex" ]; then
        dot_progress_fail "Login shell Codex resolves to ${visible_codex:-missing}; expected $codex."
        result=1
    fi
    if CODEX_INSTALL_DIR="$install_dir" "$codex" remote-control start --json 2>/dev/null | jq -e '.status == "connected"' >/dev/null; then
        dot_progress_ok "Codex remote-control is connected."
    else
        dot_progress_warn "Codex remote-control unavailable. Check the app sign-in."
        result=1
    fi
    if "$codex" doctor --json | jq -e '.overallStatus == "ok"' >/dev/null; then
        dot_progress_ok "Codex doctor reports ok."
    else
        dot_progress_fail "Codex doctor failed. Run '$codex doctor --summary' for details."
        result=1
    fi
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
        dot_progress_ok "No outdated formulae/casks found."
    fi
    if [ "$mode" = check ]; then
        upd_summary "Manual-install casks" ${manual[@]+"${manual[@]}"}
        return 0
    fi

    upd_sudo "${#automatic[@]}" prompt || return 1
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
    if [ "${#automatic[@]}" -gt 0 ]; then
        changed=1
        upd_sudo "${#automatic[@]}" refresh || return 1
        upd_step --stream "Upgrading casks (greedy)" brew upgrade --cask --greedy "${automatic[@]}" || return $?
    fi
    if [ "$mode" = full ]; then
        upd_step "Removing stale dependencies" brew autoremove || return $?
        upd_step "Cleaning old versions and cache" brew cleanup -s --prune=all || return $?
        upd_codex_postflight || failed=1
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
    if [ "$failed" -ne 0 ]; then
        dot_progress_fail "Homebrew update finished with errors."
        return 1
    fi
    dot_progress_ok "Homebrew update complete in $(dot_progress_format_time "$((SECONDS - start))")."
}
