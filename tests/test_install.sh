#!/usr/bin/env bash
# Installs and removes the programs through the hub in a copy of this system that exists only in memory: an overlay over /
# with its own processes, no network, plain files in place of the laptop, and local folders in place of GitHub. The services
# really run there. The real system is not touched.
# Checks that every choice brings exactly the chosen programs, that they do not get in each other's way, and that removing
# leaves nothing behind. Run: tests/test_install.sh [FOLDER] (asks sudo). FOLDER holds clones of the three programs, what is
# committed in them is tested; without it they are looked for next to the hub.
set -euo pipefail

hub=$(dirname "$(dirname "$(realpath "$0")")")
if [[ -z ${HUB_SANDBOX-} ]]; then
    ((EUID)) || { echo "Запустите от своего пользователя." >&2; exit 1; }
    exec sudo unshare --mount --pid --fork --ipc --net --propagation private \
        env HUB_SANDBOX=1 HUB_USER="$(id -un)" bash "$(realpath "$0")" "$(realpath "${1-$hub/..}")"
fi
programs=$1
uid=$(id -u "$HUB_USER")
gid=$(id -g "$HUB_USER")

# ── the copy ──
t=$(mktemp -d)
trap 'cd /; umount -l "$t"; rmdir "$t"' EXIT
mount -t tmpfs tmpfs "$t"
mkdir "$t"/{up,work,root}
mount -t overlay overlay -o "lowerdir=/,upperdir=$t/up,workdir=$t/work" "$t/root"
r=$t/root
mount -t proc proc "$r/proc"
for v in sys dev tmp run; do mount -t tmpfs -o mode=755 tmpfs "$r/$v"; done
chmod 1777 "$r/tmp"
for v in null zero full random urandom tty; do
    touch "$r/dev/$v"
    mount --bind "/dev/$v" "$r/dev/$v"
done
mkdir -m 1777 "$r/dev/shm" "$r/run/lock"
ln -s /proc/self/fd "$r/dev/fd"
install -d -o "$uid" -g "$gid" "$r/run/user/$uid" "$r/tmp/home"
cp -r "$hub" "$r/tmp/hub"

# ── GitHub: Overdrive is private there, so it answers only over SSH ──
mkdir "$r/tmp/github"
for v in fan-pilot overdrive battery-workout; do
    cp -r "$programs/$v" "$r/tmp/github/$v"
    from=https://github.com/Purple-Palm/$v
    [[ $v != overdrive ]] || from=git@github.com:Purple-Palm/$v.git
    git config -f "$r/tmp/home/.gitconfig" "url.file:///tmp/github/$v.insteadOf" "$from"
done
chown -R "$uid:$gid" "$r"/tmp/{hub,github,home}

# ── the laptop: files with the same names ──
mkdir -p "$r/sys/kernel/debug"
mount -t tmpfs tmpfs "$r/proc/acpi"
mount -t tmpfs tmpfs "$r/sys/kernel/debug"
touch "$r/proc/acpi/call"
sed 's/^model name.*/model name\t: AMD A12-9720P RADEON R7/' /proc/cpuinfo >"$t/cpuinfo"
mount --bind "$t/cpuinfo" "$r/proc/cpuinfo"
mkdir -p "$r"/sys/{class/{dmi/id,hwmon/hwmon0},kernel/debug/ec/ec0,module/ec_sys/parameters,fs/cgroup} \
    "$r"/sys/devices/system/cpu/cpufreq/policy{0..3} "$r"/sys/bus/pci/devices/0000:00:18.{3,4} "$r"/dev/cpu/{0..3}
echo HP >"$r/sys/class/dmi/id/sys_vendor"
board=$r/sys/class/dmi/id/board_name
echo 8332 >"$board"
echo k10temp >"$r/sys/class/hwmon/hwmon0/name"
echo 50000 >"$r/sys/class/hwmon/hwmon0/temp1_input"
echo N >"$r/sys/module/ec_sys/parameters/write_support"
echo 1 >"$r/sys/devices/system/cpu/cpufreq/boost"
tee "$r"/sys/devices/system/cpu/cpufreq/policy{0..3}/scaling_max_freq <<<2700000 >/dev/null
truncate -s 4096 "$r"/sys/bus/pci/devices/0000:00:18.{3,4}/config
truncate -s 4G "$r"/dev/cpu/{0..3}/msr
python3 - "$r/sys/kernel/debug/ec/ec0/io" <<'PY'
import sys
b = bytearray(256)
for at, v in ((0xC6, 11900), (0xE3, 3950), (0xE5, 4100), (0xE7, 3850)):
    b[at], b[at + 1] = v & 255, v >> 8
b[0xA3], b[0xD7] = 0x80, 24
open(sys.argv[1], "wb").write(b)
PY

# ── commands that would reach outside; sudo asks for a password, as it does on most machines ──
mv "$r/usr/bin/systemctl" "$r/usr/bin/systemctl.real"
cat >"$r/usr/bin/systemctl" <<'SH'
#!/bin/bash
# Switches units on and off as the real one does it without systemd, and runs the services as plain processes.
echo "systemctl $*" >>/run/calls
words=() now=
for v; do
    case $v in --now) now=1 ;; -*) ;; *) words+=("${v%.service}") ;; esac
done
set -- "${words[@]}"
verb=$1
shift
says() { sed -n "s/^$1=//p" "/etc/systemd/system/$2.service"; }
alive() { [[ -e /run/$1.pid && -d /proc/$(</run/$1.pid) ]]; }
stop() {
    if alive "$1"; then
        kill "$(</run/$1.pid)"
        while alive "$1"; do sleep .1; done
        $(says ExecStopPost "$1")
    fi
    rm -f "/run/$1.pid"
}
case $verb in
is-active) alive "$1" || exit 3 ;;
start | restart)
    [[ $verb == start ]] && alive "$1" && exit
    stop "$1"
    setsid $(says ExecStart "$1") &>>"/run/$1.out" </dev/null &
    echo $! >"/run/$1.pid"
    for _ in {1..100}; do
        [[ ! -e /run/$1/state.json ]] || exit 0
        alive "$1" || break
        sleep .1
    done
    cat "/run/$1.out"
    exit 1
    ;;
stop) stop "$1" ;;
enable | disable)
    for v; do [[ ! $now ]] || stop "$v"; done
    SYSTEMD_OFFLINE=1 exec systemctl.real "$verb" "$@" 2>/dev/null
    ;;
esac
SH
cat >"$t/modprobe" <<'SH'
#!/bin/sh
echo "${0##*/} $*" >>/run/calls
m=/sys/module/ec_sys
case "${0##*/} $*" in
rmmod*ec_sys*) rm -r $m ;;
modprobe*ec_sys*)
    [ -e $m ] && exit
    mkdir -p $m/parameters
    if grep -qs '^options ec_sys write_support=1' /etc/modprobe.d/*; then echo Y; else echo N; fi >$m/parameters/write_support
    ;;
esac
SH
for v in modprobe rmmod modinfo; do
    rm "$r/usr/bin/$v"
    install -m 755 "$t/modprobe" "$r/usr/bin/$v"
done
chmod 755 "$r/usr/bin/systemctl"
rm -f "$r"/etc/sudoers.d/*
echo "$HUB_USER ALL=(ALL) ALL" >"$r/etc/sudoers.d/test"
mkdir "$r/tmp/bin"
printf '#!/bin/sh\necho test\n' >"$r/tmp/bin/password"
printf '#!/bin/sh\ncase $1 in -kn | -n) exec /usr/bin/sudo "$@" ;; esac\nexec /usr/bin/sudo -A "$@"\n' >"$r/tmp/bin/sudo"
chmod 755 "$r"/tmp/bin/*
chroot "$r" chpasswd <<<"$HUB_USER:test"
chroot "$r" gpasswd -a "$HUB_USER" wheel >/dev/null # who may give orders to Overdrive
install -m 666 /dev/null "$r/run/calls"

user() {
    chroot "$r" setpriv --reuid "$uid" --regid "$gid" --init-groups env -i -C /tmp/home \
        HOME=/tmp/home USER="$HUB_USER" LANG=C.UTF-8 XDG_RUNTIME_DIR="/run/user/$uid" SUDO_ASKPASS=/tmp/bin/password \
        PATH=/tmp/bin:/usr/local/bin:/usr/bin "$@"
}
answers() { # ANSWER, then a command that asks
    local answer=$1
    shift
    user "$@" <<<"$answer"
}
files() { # new or changed, compared with the real system; not /run, where the services write all the time
    {
        find "$t/up" ! -type d ! -type c ! -path '*/var/db/sudo/*' -printf '/%P\n'
        find "$r/tmp" ! -type d ! -path "$r/tmp/github/*" ! -name 'ksycoca6*' -printf '/tmp/%P\n'
    } | sort
}
gone() { find "$t/up" -type c -printf '/%P\n' | sort; } # no longer there
folders() { find "$r"/{etc,opt,usr/local,var/lib,var/log,tmp} -xdev -type d ! -path "$r/tmp/github/*" -printf '%h/%f\n' | sort; }
bad=0
say() { # NAME, then a command that has to succeed
    local name=$1
    shift
    if "$@"; then echo "PASS $name"; else
        echo "FAIL $name"
        bad=1
    fi
}
same() { diff "$t/$1" "$t/$2"; }
no() { ! "$@"; }
quiet() { "$@" &>"$t/out" || { sed 's/^/     /' "$t/out"; return 1; }; }
refuses() { # WORDS, then a command that has to fail saying them
    local words=$1
    shift
    if "$@" &>"$t/out"; then return 1; fi
    grep -q "$words" "$t/out" || { sed 's/^/     /' "$t/out"; return 1; }
}
# whose file is it? Everything the programs bring has the name of its program in its path
FP='[Ff]an-\?[Pp]ilot'
OD='[Oo]verdrive'
BW='[Bb]attery-\?[Ww]orkout\|battery-normal-mode'
only() { # BEFORE AFTER PATTERN...: everything that came (or went) belongs to these programs, and each of them is there
    local v all=
    comm -3 "$t/$1" "$t/$2" | sed 's/^\t//' >"$t/diff"
    shift 2
    for v; do
        grep -q "$v" "$t/diff" || return 1
        all+="${all:+\\|}$v"
    done
    no grep -v "$all" "$t/diff"
}

# ── start clean, whatever is installed on this machine ──
for v in fan-pilot overdrive battery-workout; do
    say "a clean start: $v" quiet user "/tmp/github/$v/uninstall.sh" --purge
done
say "nothing of the programs is left" no grep "$FP\|$OD\|$BW" <(find "$r"/{etc,opt,usr/local,var} -xdev)
files >"$t/f0"
gone >"$t/g0"
folders >"$t/d0"

echo 1234 >"$board"
say "no program goes on another laptop" refuses "Не установлены: Fan Pilot, Overdrive, Battery Workout" user /tmp/hub/install.sh all
echo 8332 >"$board"
say "a wrong name is explained" refuses "Нет такой программы: fanpilot" user /tmp/hub/install.sh fan-pilot fanpilot
say "a number that is not in the menu too" refuses "Нет такой программы: 4" answers "1 4" /tmp/hub/install.sh
say "the menu takes no for an answer" quiet answers q /tmp/hub/install.sh
files >"$t/f1"
say "… and nothing has changed so far" same f0 f1

# ── one after another ──
say "installs what is chosen in the menu" quiet answers "3 1" /tmp/hub/install.sh
files >"$t/f2"
comm -13 "$t/f0" "$t/f2" | sed 's/^/     /'
say "… and nothing else" only f0 f2 "$FP" "$BW"
say "ec_sys is loaded again once, before Battery Workout needs it" test \
    "$(grep -o 'rmmod ec_sys\|enable -q battery-workout' "$r/run/calls" | tr '\n' ,)" = "rmmod ec_sys,enable -q battery-workout,"
say "Overdrive comes over SSH" quiet user /tmp/hub/install.sh overdrive
files >"$t/f3"
comm -13 "$t/f2" "$t/f3" | sed 's/^/     /'
say "… and brings only itself" only f2 f3 "$OD"
say "all services are on" test 4 = "$(find "$r/etc/systemd/system" -type l -path '*.wants/*' | grep -c "$FP\|$OD\|$BW")"
say "the unit files are sound together" quiet chroot "$r" systemd-analyze verify --man=no \
    fan-pilot.service overdrive.service battery-workout.service battery-normal-mode.service
say "the services run side by side" quiet user sh -c 'systemctl is-active fan-pilot && systemctl is-active overdrive'
say "sudo still wants a password" refuses "password" user sudo -n true
say "… but not for the battery" quiet user sudo -n /usr/local/bin/battery-workout status
say "installs everything over itself" quiet user /tmp/hub/install.sh all
files >"$t/f4"
say "… and adds nothing" same f3 f4

# ── some use, then away with it ──
top=$r/sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq
say "Overdrive holds the processor back" quiet user overdrive set quiet
say "… really" grep -qx 1800000 "$top"
say "removes what is chosen in the menu" quiet answers 2 /tmp/hub/uninstall.sh
files >"$t/f5"
say "… and nothing else" only f4 f5 "$OD"
say "… and leaves the processor as the factory has set it" grep -qx 2700000 "$top"
say "Fan Pilot goes on" quiet user systemctl is-active fan-pilot
rm "$r/proc/acpi/call"
mkdir "$r/proc/acpi/call"
say "without the firmware nothing is removed" refuses "Не удалены: Battery Workout, Fan Pilot" user /tmp/hub/uninstall.sh all
files >"$t/f6"
say "… really nothing" same f5 f6
rmdir "$r/proc/acpi/call"
touch "$r/proc/acpi/call"
mv "$r/tmp/github/overdrive" "$r/tmp/github/away"
say "one that does not download does not stop the others" refuses "Не установлены: Overdrive" user /tmp/hub/install.sh all
say "… they are installed" grep -q "Установлены: Fan Pilot, Battery Workout" "$t/out"
mv "$r/tmp/github/away" "$r/tmp/github/overdrive"
say "the next time it does" quiet user /tmp/hub/install.sh overdrive
say "Overdrive without Fan Pilot: says what is missing" quiet user /tmp/hub/uninstall.sh fan-pilot
say "… in words" grep -q "Overdrive стоит без Fan Pilot" "$t/out"
say "all three again" quiet user /tmp/hub/install.sh all
say "the cycles begin" quiet user sudo -n battery-workout start
: >"$r/run/calls"
say "--purge, in the middle of a cycle" quiet user /tmp/hub/uninstall.sh --purge all
say "the battery first, the fan last" test "$(grep -o '\(stop\|--now\) [bof].*' "$r/run/calls" | tr '\n' ,)" = \
    "stop battery-workout,--now overdrive,stop fan-pilot,"
say "the last word to the fan was: factory automatic" grep -qi 'STDC 0x0*1AA$' "$r/proc/acpi/call"
files >"$t/f9"
folders >"$t/d9"
say "nothing is left" same f0 f9
say "nothing else is gone" no grep . <(comm -13 "$t/g0" <(gone))
say "no empty folders either" no grep . <(comm -13 "$t/d0" "$t/d9")
say "nothing in /run" no grep "$FP\|$OD\|$BW" <(find "$r/run" ! -name '*.out')
say "nobody is left running" no grep -l "$FP\|$OD\|$BW" "$r"/proc/[0-9]*/cmdline
say "there is nothing more to remove" refuses "Ничего из набора не установлено" user /tmp/hub/uninstall.sh all
exit $bad
