#!/usr/bin/env bash
# Removes the hub. The programs it has installed stay and go on working; `purple-palm-hub remove all` takes them too.
# The settings and the journal stay unless --purge is given.
set -euo pipefail

APP=org.cactus.PurplePalmHub
HUB=~/.local/share/purple-palm-hub
SHARE=~/.local/share

main() { # read as a whole before it starts: it removes its own installed copy
    case ${1-} in
    '' | --purge) ;;
    *)
        echo "uninstall.sh           удалить хаб, настройки и журнал оставить"
        echo "uninstall.sh --purge   удалить хаб вместе с настройками и журналом"
        [[ $1 == -h || $1 == --help ]]
        exit
        ;;
    esac
    [[ ${PURPLE_PALM_EVENTS-} ]] || busctl --user call $APP /app $APP quit &>/dev/null || true
    [[ $(readlink ~/.local/bin/purple-palm-hub) != $HUB/* ]] || rm -f ~/.local/bin/purple-palm-hub
    rm -rf $HUB $HUB.new $HUB.old ~/.cache/purple-palm-hub
    rm -f $SHARE/applications/purple-palm-hub.desktop $SHARE/icons/hicolor/scalable/apps/purplepalmhub.svg \
        ~/.config/autostart/purple-palm-hub.desktop
    touch $SHARE/icons/hicolor 2>/dev/null || true
    kbuildsycoca6 &>/dev/null || true
    if [[ ${1-} == --purge ]]; then
        rm -rf ~/.config/purple-palm-hub.json ~/.local/state/purple-palm-hub ~/.local/state/purple-palm-hub.json
        echo "Purple Palm Dev Hub удалён вместе с настройками и журналом."
    else
        echo "Purple Palm Dev Hub удалён. Настройки и журнал сохранены: ~/.config/purple-palm-hub.json, ~/.local/state/purple-palm-hub."
    fi
}

main "$@"
