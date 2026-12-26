# What install.sh and uninstall.sh share: the programs and the choice between them.

# In the order of installing. Fan Pilot goes first: it may have to load the kernel module ec_sys again, and Battery Workout
# reads the battery through it. Removing goes the other way round.
PROGRAMS=(fan-pilot overdrive battery-workout)
declare -A TITLE=(["fan-pilot"]="Fan Pilot" ["overdrive"]="Overdrive" ["battery-workout"]="Battery Workout")
declare -A ABOUT=(
    ["fan-pilot"]="кулер, температура и нагрузка процессора"
    ["overdrive"]="профили процессора"
    ["battery-workout"]="разминка аккумулятора"
)
declare -A mark=() # what the menu adds to a line

die() {
    echo "$*" >&2
    exit 1
}
installed() { [[ -x /usr/local/lib/$1/uninstall.sh ]]; }
titles() { # NAME...: "Fan Pilot, Overdrive"
    local text='' name
    for name; do text+=", ${TITLE[$name]}"; done
    echo "${text#, }"
}

choose() { # QUESTION EMPTY WORD...: fills `chosen` out of `offer`. Without words it asks; EMPTY is what a bare Enter means
    local question=$1 empty=$2 wanted=' ' word name n
    shift 2
    if ! (($#)); then
        echo "Purple Palm Dev Hub"
        for n in "${!offer[@]}"; do
            name=${offer[n]}
            printf '  %d  %-16s %s%s\n' $((n + 1)) "${TITLE[$name]}" "${ABOUT[$name]}" "${mark[$name]-}"
        done
        read -rp "$question " word || die "Назовите программы в самой команде, например: $0 all"
        read -ra words <<<"${word:-$empty}"
        set -- "${words[@]}"
    fi
    for word; do
        case $word in
        all | все | всё) wanted+="${offer[*]} " ;;
        q) exit ;;
        *)
            [[ ! $word =~ ^[1-9]$ ]] || word=${offer[word - 1]-$word}
            [[ ${TITLE[$word]-} ]] || die "Нет такой программы: $word. Есть: ${PROGRAMS[*]}."
            [[ " ${offer[*]} " == *" $word "* ]] || die "${TITLE[$word]} не установлен."
            wanted+="$word "
            ;;
        esac
    done
    chosen=()
    for name in "${offer[@]}"; do
        [[ $wanted != *" $name "* ]] || chosen+=("$name")
    done
}

finish() { # DONE FAILED: what has come of it, out of `good` and `bad`
    echo
    if ((${#good[@]})); then echo "$1: $(titles "${good[@]}")."; fi
    if installed overdrive && ! installed fan-pilot; then
        echo "Overdrive стоит без Fan Pilot: профиль «Люто» без него ничем не отличается от «Завода»."
    fi
    if ((${#bad[@]})); then die "$2: $(titles "${bad[@]}"). Причина выше."; fi
}
