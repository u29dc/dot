#!/bin/bash
# Emit only paths we can safely source. A broken optional tool must not break login.
set -eu
umask 077
shell=${1:-}
case "$shell" in
    fish | zsh) ;;
    *) exit 2 ;;
esac

root=${XDG_CACHE_HOME:-$HOME/.cache}
[[ $root == /* && $root != *$'\n'* ]] || exit 0
cache=$root/dot/shell
for dir in "$root" "$root/dot" "$cache"; do
    [[ ! -L $dir ]] || exit 0
    [[ -d $dir ]] || /bin/mkdir "$dir" 2>/dev/null || [[ -d $dir ]] || exit 0
    [[ -O $dir && ! -L $dir ]] || exit 0
    mode=$(/usr/bin/stat -f '%Lp' "$dir")
    (((8#$mode & 0022) == 0)) || exit 0
done
/bin/chmod 700 "$cache"
tmp=
trap 'if [[ -n $tmp ]]; then /bin/rm -f "$tmp"; fi' EXIT
trap 'exit 130' INT HUP TERM

generate() {
    local dest="$cache/$1.$shell" bin
    shift
    bin=$(type -P "$1") || return 0
    shift
    [[ $bin == /* && ! -L $dest ]] || return 0
    if [[ -e $dest ]]; then
        [[ -f $dest && -O $dest ]] || return 0
    fi
    if [[ ! -s $dest || $bin -nt $dest || $0 -nt $dest ]]; then
        tmp=$(/usr/bin/mktemp "$cache/.init.XXXXXXXX")
        if "$bin" "$@" >"$tmp" 2>/dev/null && [[ -s $tmp ]] &&
            { if [[ $shell == fish ]]; then fish --no-config -n "$tmp"; else /bin/zsh -fn "$tmp"; fi; }; then
            /bin/mv -f "$tmp" "$dest"
        else
            /bin/rm -f "$tmp"
            tmp=
            return 0
        fi
        tmp=
    fi
    printf '%s\n' "$dest"
}

generate zoxide-init zoxide init "$shell"
generate atuin-init atuin init "$shell"
if [[ ${TERM:-dumb} != dumb ]]; then
    generate starship-init starship init "$shell"
fi
generate uv-completion uv generate-shell-completion "$shell"
generate direnv-hook direnv hook "$shell"
