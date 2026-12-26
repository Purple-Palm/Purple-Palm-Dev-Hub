#!/usr/bin/env bash
# Installs the hub into an empty home folder, from curl's pipe and from a copy, renews it, and removes it again:
# afterwards the home folder has to look as before. Needs the hub's packages; nothing outside of a temporary folder changes.
# shellcheck disable=SC2329 # some functions are only run by ok
set -uo pipefail
cd "$(dirname "$(realpath "$0")")/.." || exit
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
export HOME=$T/home PURPLE_PALM_GITHUB=file://$T/github/ GIT_CONFIG_GLOBAL=$T/gitconfig QT_QPA_PLATFORM=offscreen
unset WAYLAND_DISPLAY DISPLAY
mkdir -p "$HOME" "$T/github/Purple-Palm-Dev-Hub"
git config --global user.name T
git config --global user.email t@t
bad=0
ok() { # NAME COMMAND...
    local name=$1
    shift
    if "$@" >"$T/out" 2>&1; then echo "PASS $name"; else
        echo "FAIL $name"
        sed 's/^/     /' "$T/out"
        bad=1
    fi
}
not() { ! "$@"; }
hub() { ~/.local/bin/purple-palm-hub "$@"; }
says() { [[ $(hub list) == *"purple-palm-hub "*"$1"* ]]; }
left() { find "$HOME" ! -type d ! -path "$HOME/.cache/fontconfig/*" ! -path "*/qtshadercache*" ! -name "ksycoca6_*" | sort; }

G=$T/github/Purple-Palm-Dev-Hub
cp -R bin lib share install.sh uninstall.sh README.md "$G"
find "$G" -name __pycache__ -prune -exec rm -rf {} +
git -C "$G" init -q -b main && git -C "$G" add -A && git -C "$G" commit -qm one
git -C "$G" checkout -qb dev && echo '# dev' >>"$G/lib/hub.py" && git -C "$G" commit -qam two && git -C "$G" checkout -q main

ok "an installation from the pipe" bash -c 'bash <install.sh'
ok "the command is there" hub list
ok "the question about the reports is still open" not grep -q '"asked": true' ~/.config/purple-palm-hub.json
ok "so are the menu entry and the icon" test -s ~/.local/share/applications/purple-palm-hub.desktop -a -s ~/.local/share/icons/hicolor/scalable/apps/purplepalmhub.svg
ok "the menu entry starts it" grep -q "^Exec=\"$HOME/.local/share/purple-palm-hub/purple-palm-hub\"$" ~/.local/share/applications/purple-palm-hub.desktop
hub look >/dev/null 2>&1
ok "it knows its own version" says "последняя версия"

echo '# three' >>"$G/lib/hub.py" && git -C "$G" commit -qam three
hub look >/dev/null 2>&1
ok "it sees a new version of itself" says "доступно обновление"
hub renew
ok "it renews itself" test $? = 10
ok "to the last line" grep -q '^# three' ~/.local/share/purple-palm-hub/hub.py
ok "and then knows it" says "последняя версия"

echo 'raise SystemExit(1)' >>"$G/lib/ui.py" && git -C "$G" commit -qam broken
hub renew
ok "a broken version is refused" test $? = 1
ok "and nothing has changed" bash -c '! grep -q SystemExit ~/.local/share/purple-palm-hub/ui.py'
hub renew
ok "it is not tried again right away" test $? = 0
git -C "$G" revert --no-edit HEAD >/dev/null
hub renew
ok "what has been taken back is no news" test $? = 0
echo 'nonsense(' >>"$G/lib/window.py" && git -C "$G" commit -qam "broken window"
hub renew
ok "neither is a version whose window is broken" test $? = 1
git -C "$G" revert --no-edit HEAD >/dev/null
echo '# four' >>"$G/lib/hub.py" && git -C "$G" commit -qam four
hub renew
ok "the next version is taken" test $? = 10

ok "the versions from dev" bash -c 'bash -s dev <install.sh'
ok "are installed" grep -q '^# dev' ~/.local/share/purple-palm-hub/hub.py
ok "and followed" grep -q '"early": true' ~/.config/purple-palm-hub.json
ok "an unknown version is refused" not bash -c 'bash -s nonsense <install.sh'

ok "a removal" ~/.local/share/purple-palm-hub/uninstall.sh
ok "keeps the settings and the journal only" test "$(left | grep -cv 'config/purple-palm-hub.json\|state/purple-palm-hub/')" = 0
ok "an installation from a copy" ./install.sh
ok "a removal of everything by the hub itself" ~/.local/bin/purple-palm-hub remove all --purge
ok "leaves nothing" test -z "$(left)"
left
((bad)) && echo "не прошло" || echo "всё прошло"
exit $bad
