#!/usr/bin/env bash
# Removes the programs of Purple Palm that you choose, each with its own uninstaller. Run it as your normal user, not as root.
# The journals and the settings stay unless --purge is given.
set -euo pipefail
. "$(dirname "$(realpath "$0")")/lib/hub.sh"

purge=() names=()
for word; do
    case $word in
    -h | --help)
        echo "uninstall.sh            спросить, что удалить; журналы и настройки останутся"
        echo "uninstall.sh all        удалить всё"
        echo "uninstall.sh ИМЯ ...    только названное: ${PROGRAMS[*]}"
        echo "    --purge             вместе с журналами и настройками"
        exit
        ;;
    --purge) purge=(--purge) ;;
    *) names+=("$word") ;;
    esac
done
((EUID)) || die "Запустите от своего пользователя, без sudo: пароль скрипт спросит сам."

offer=()
for name in "${PROGRAMS[@]}"; do
    if installed "$name"; then offer+=("$name"); fi
done
((${#offer[@]})) || die "Ничего из набора не установлено."
choose "Что удалить? Номера через пробел или all, Enter: ничего." q "${names[@]}"

good=() bad=()
for ((n = ${#chosen[@]} - 1; n >= 0; n--)); do
    name=${chosen[n]}
    echo
    echo "── ${TITLE[$name]} ──"
    if "/usr/local/lib/$name/uninstall.sh" "${purge[@]}"; then good+=("$name"); else bad+=("$name"); fi
done
finish "Удалены" "Не удалены"
