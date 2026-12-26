#!/usr/bin/env bash
# Installs the programs of Purple Palm that you choose, or brings them up to date. Run it as your normal user, not as root.
# Every program is put in place by its own install.sh from a fresh copy of its repository; here is only the choice, the
# download and the order. Nothing of the hub itself stays in the system.
set -euo pipefail
. "$(dirname "$(realpath "$0")")/lib/hub.sh"

case ${1-} in
-h | --help)
    echo "install.sh              спросить, что поставить или обновить"
    echo "install.sh all          поставить или обновить всё"
    echo "install.sh ИМЯ ...      только названное: ${PROGRAMS[*]}"
    exit
    ;;
esac
((EUID)) || die "Запустите от своего пользователя, без sudo: пароль установщик спросит сам."
command -v pacman >/dev/null || die "Пока поддерживается только Arch Linux."

offer=("${PROGRAMS[@]}")
mark=(["overdrive"]=" (закрытый репозиторий, нужен доступ)")
for name in "${offer[@]}"; do
    if installed "$name"; then mark[$name]=" (установлен)"; fi
done
choose "Что поставить или обновить? Номера через пробел, Enter: всё, q: ничего." all "$@"
command -v git >/dev/null || sudo pacman -S --needed --noconfirm git

copies=$(mktemp -d)
trap 'rm -rf "$copies"' EXIT

fetch() { # NAME. Does not ask for a password, GitHub takes none: a private repository needs a login that git already knows
    local from=Purple-Palm/$1 to=$copies/$1
    GIT_TERMINAL_PROMPT=0 git clone -q --depth 1 "https://github.com/$from" "$to" 2>"$copies/why" ||
        GIT_SSH_COMMAND='ssh -o BatchMode=yes' git clone -q --depth 1 "git@github.com:$from.git" "$to" 2>>"$copies/why" || {
        cat "$copies/why"
        echo "${TITLE[$1]} не скачался. Если репозиторий закрытый, войдите в GitHub: gh auth login (пакет github-cli)."
        return 1
    } >&2
}

good=() bad=()
for name in "${chosen[@]}"; do
    echo
    echo "── ${TITLE[$name]} ──"
    if fetch "$name" && bash "$copies/$name/install.sh"; then good+=("$name"); else bad+=("$name"); fi
done
finish "Установлены" "Не установлены"
