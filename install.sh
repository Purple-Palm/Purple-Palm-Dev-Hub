#!/usr/bin/env bash
# Installs Purple Palm Dev Hub or brings it up to date. Run it as your normal user, not as root:
#   curl -fsSL https://raw.githubusercontent.com/Purple-Palm/Purple-Palm-Dev-Hub/main/install.sh | bash
#   … | bash -s dev      the versions from the branch dev, of the hub and of the programs
#   ./install.sh --sync  only the files, without packages and questions: how the hub renews itself
# Everything lives in the home folder; uninstall.sh takes it away again. tests/test_install.sh watches over both.
set -euo pipefail

GITHUB=${PURPLE_PALM_GITHUB:-https://github.com/Purple-Palm/}
COPY=~/.cache/purple-palm-hub/purple-palm-hub
HUB=~/.local/share/purple-palm-hub
SHARE=~/.local/share
APP=org.cactus.PurplePalmHub
TOOL=$HUB/purple-palm-hub

die() {
    echo "$*" >&2
    exit 1
}
packages() { # sudo asks for the password, and only if something is missing
    local missing
    mapfile -t missing < <(pacman -T "$@")
    ((${#missing[@]} == 0)) || sudo pacman -S --needed --noconfirm "${missing[@]}" ||
        die "Не удалось установить пакеты. Обновите систему командой sudo pacman -Syu и повторите установку."
}

((EUID)) || die "Запустите установку от своего пользователя, без sudo."
command -v pacman >/dev/null || die "Поддерживается только Arch Linux."

# ── piped from curl: fetch the repository and go on from there ──
here=$(dirname "$(realpath "${BASH_SOURCE[0]:-/dev/null}")")
if [[ ! -e $here/bin/purple-palm-hub ]]; then
    branch=${1:-main}
    [[ $branch == main || $branch == dev ]] || die "Неизвестная версия: $branch. Доступны main и dev."
    packages git </dev/null
    echo "Загрузка Purple Palm Dev Hub"
    [[ -e $COPY/.git ]] || { mkdir -p $COPY && git -C $COPY init -q; }
    git -C $COPY fetch -q --force "${GITHUB}Purple-Palm-Dev-Hub" "+refs/heads/$branch:refs/remotes/origin/$branch" ||
        die "Не удалось загрузить программу. Проверьте подключение к интернету."
    git -C $COPY checkout -q --force --detach "origin/$branch"
    exec bash $COPY/install.sh "--$branch" </dev/null
fi
cd "$here"

# ── packages, then the self-test: a version that fails it changes nothing ──
[[ ${1-} == --sync ]] || packages python python-pyqt6 qt6-svg ttf-hack python-pyte git
python3 -IB bin/purple-palm-hub self-test >/dev/null || die "Самопроверка не пройдена. Установка отменена."

# ── the program: put together beside the old one, then swapped ──
rm -rf $HUB.new $HUB.old
mkdir -p $HUB.new ~/.local/bin
install -m755 bin/purple-palm-hub uninstall.sh $HUB.new
install -m644 lib/*.py $HUB.new
[[ ! -e $HUB ]] || mv -T $HUB $HUB.old
mv -T $HUB.new $HUB
rm -rf $HUB.old
ln -sfn $TOOL ~/.local/bin/purple-palm-hub

# ── the menu ──
install -Dm644 share/purplepalmhub.svg $SHARE/icons/hicolor/scalable/apps/purplepalmhub.svg
mkdir -p $SHARE/applications
sed "s|@TOOL@|\"$TOOL\"|" share/purple-palm-hub.desktop >$SHARE/applications/purple-palm-hub.desktop
touch $SHARE/icons/hicolor
kbuildsycoca6 &>/dev/null || true

case ${1-} in
--sync) exit ;;
--dev) $TOOL set early yes ;;
--main) $TOOL set early no ;;
esac

# ── a hub that is running gives way to the new one; one whose window this runs in starts again by itself ──
if [[ ! ${PURPLE_PALM_EVENTS-} && ${WAYLAND_DISPLAY-}${DISPLAY-} ]]; then
    if busctl --user call $APP /app $APP quit &>/dev/null; then
        for _ in {1..40}; do
            busctl --user status $APP &>/dev/null || break
            sleep .1
        done
    fi
    setsid -f $TOOL &>/dev/null </dev/null
fi
echo "Purple Palm Dev Hub установлен. Программа находится в меню приложений."
