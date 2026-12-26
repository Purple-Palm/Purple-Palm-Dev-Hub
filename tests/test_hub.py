"""The hub's command against pretended repositories, in a home folder and a /usr/local of its own: python3 tests/test_hub.py"""

import http.server, json, os, shutil, subprocess, sys, tempfile, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(prefix="hub-test-")
HOME, LOCAL, HUBS = T + "/home", T + "/local", T + "/github"
ENV = dict(
    PATH=f"{T}/bin:{os.environ['PATH']}", HOME=HOME, LANG="C.UTF-8", PURPLE_PALM_LOCAL=LOCAL, PURPLE_PALM_GITHUB=f"file://{HUBS}/",
    GIT_CONFIG_GLOBAL=T + "/gitconfig", GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0",
)  # fmt: skip
INSTALL = """#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
L=$PURPLE_PALM_LOCAL
install -Dm755 -t $L/bin bin/*
install -Dm644 -t $L/lib/NAME lib/*.py
install -m755 uninstall.sh $L/lib/NAME
[[ ! -e fail ]] || exit 7
[[ ! -e die ]] || kill $$
echo "NAME установлен"
"""
UNINSTALL = """#!/usr/bin/env bash
rm -r $PURPLE_PALM_LOCAL/lib/NAME $PURPLE_PALM_LOCAL/bin/NAME*
echo "NAME удалён ${1-}"
"""
# like the real one: a checkout in the home folder that follows `stable`, or `dev` if it is told to
ARCH = {"install.sh": """#!/usr/bin/env bash
B=~/.local/bin D=~/.local/share/arch-update-cactus S=~/.local/state/arch-update-auto
[[ ${1-} != --uninstall ]] || exec rm $B/arch-update-launcher $B/arch-update-cactus-sync
cp "$S/settings.json" "$S/before.json"
[[ -e $D ]] || git clone -q "${PURPLE_PALM_GITHUB}arch-update-cactus" $D
if [[ $ARCH_UPDATE_CHANNEL == dev ]]; then echo dev >$S/channel; else rm -f $S/channel; fi
install -Dm755 -t $B "$(dirname "$0")"/bin/*
$B/arch-update-cactus-sync || [[ $? == 10 ]]
""", "bin/arch-update-cactus-sync": """#!/usr/bin/env bash
cd ~/.local/share/arch-update-cactus || exit
git fetch -q --force origin dev:refs/new/dev refs/tags/stable:refs/new/stable
git reset -q --hard "refs/new/$(cat ~/.local/state/arch-update-auto/channel 2>/dev/null || echo stable)"
exit 10
""", "bin/arch-update-launcher": "#!/bin/sh\n"}  # fmt: skip
CHECK = """import sys
if sys.argv[1:] == ['check'] and %d: sys.exit('Нужен другой ноутбук.')
if sys.argv[1:] == ['check', 'control']: sys.exit('Управление проверено на другом ноутбуке.')
if sys.argv[1:] == ['check', '--profiles']: sys.exit('Нет такой команды: check проверка')
print('подходит')
"""
bad = 0


def sh(*a, cwd=None, **env):
    return subprocess.run(a, cwd=cwd, env=ENV | env, capture_output=True, text=True, stdin=subprocess.DEVNULL)


def hub(*a, **env):
    r = sh(sys.executable, "-B", ROOT + "/bin/purple-palm-hub", *a, **env)
    r.out = r.stdout + r.stderr
    return r


def ok(what, yes, more=""):
    global bad
    bad += not yes
    print(("PASS " if yes else "FAIL ") + what + ("" if yes else f"  {more}"))


def git(repo, *a):
    r = sh("git", "-c", "user.name=T", "-c", "user.email=t@t", "-c", "protocol.file.allow=always", *a, cwd=f"{HUBS}/{repo}")
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def put(repo, files, message="change"):
    for path, text in files.items():
        os.makedirs(os.path.dirname(f"{HUBS}/{repo}/{path}"), exist_ok=True)
        with open(f"{HUBS}/{repo}/{path}", "w") as f:
            f.write(text)
        os.chmod(f"{HUBS}/{repo}/{path}", 0o755 if path.endswith(".sh") or path.startswith("bin/") else 0o644)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", message)


def program(repo, name, unfit=0):
    os.makedirs(f"{HUBS}/{repo}")
    git(repo, "init", "-q", "-b", "main")
    put(repo, {
        f"bin/{name}": "#!/usr/bin/env python3\n" + CHECK % unfit, f"bin/{name}-app": "#!/bin/sh\n", "lib/ui.py": "x = 1\n",
        "README.md": "text\n", "install.sh": INSTALL.replace("NAME", name), "uninstall.sh": UNINSTALL.replace("NAME", name),
    })  # fmt: skip


def state(name):
    with open(HOME + "/.local/state/purple-palm-hub/state.json") as f:
        return json.load(f)["programs"].get(name, {})


def line(name):
    return next(s for s in hub("list").stdout.splitlines() if s.startswith(name + " "))


def main():
    os.makedirs(HOME)
    os.makedirs(T + "/bin")
    os.symlink("/bin/true", T + "/bin/pacman")
    program("fan-pilot", "fan-pilot")
    program("battery-workout", "battery-workout", unfit=1)
    program("overdrive", "overdrive")
    program("arch-update-cactus", "arch-update")

    r = hub("look")
    ok("a look at everything", r.returncode == 0, r.out)
    ok("nothing is installed", "не установлена" in line("fan-pilot"), line("fan-pilot"))
    ok("a program that does not fit says so", "не поддерживается" in line("battery-workout") and state("battery-workout")["why"] == "Нужен другой ноутбук.")
    ok("one that fits only in part too", state("fan-pilot")["fits"] is True and state("fan-pilot")["full"] is False, state("fan-pilot"))
    ok("an answer nobody understands is none", state("palm-monitor")["full"] is None, state("palm-monitor"))
    files = ("bin/fan-pilot", "bin/fan-pilot-app", "lib/ui.py", "install.sh", "uninstall.sh")
    ok("its size is known before", state("fan-pilot")["size"] == sum(os.path.getsize(f"{HUBS}/fan-pilot/{f}") for f in files), state("fan-pilot"))

    r = hub("install", "battery-workout")
    ok("it is not installed either", r.returncode == 3 and "Нужен другой ноутбук." in r.out and not os.path.exists(LOCAL + "/lib"), r.out)

    r = hub("install", "fan-pilot")
    ok("an installation", r.returncode == 0 and os.path.exists(LOCAL + "/lib/fan-pilot/ui.py") and "последняя версия" in line("fan-pilot"), r.out)
    here = [f"{LOCAL}/{f}" for f in ("bin/fan-pilot", "bin/fan-pilot-app", "lib/fan-pilot/ui.py", "lib/fan-pilot/uninstall.sh")]
    ok("its size and what works of it", state("fan-pilot")["size"] == sum(map(os.path.getsize, here)) and state("fan-pilot")["full"] is False, state("fan-pilot"))

    put("fan-pilot", {"README.md": "more text\n", "NEWS.md": "# Что нового\n\n## 24.12.2026\n- Второе.\n\n## 23.12.2026\n- Первое.\n"})
    hub("look")
    ok("a new README is no news", "последняя версия" in line("fan-pilot"), line("fan-pilot"))
    ok("the last changes are known", state("fan-pilot")["changes"] == ["Второе."], state("fan-pilot"))
    put("fan-pilot", {"lib/ui.py": "x = 2\n"})
    put("fan-pilot", {"lib/ui.py": "x = 3\n", "lib/new.py": "y = 1\n"})
    r = hub("look")
    ok("new code is", "Fan Pilot: доступно обновление" in r.stdout and state("fan-pilot")["news"] == 2, state("fan-pilot"))
    ok("with all that is new for this laptop", state("fan-pilot")["changes"] == ["Второе.", "Первое."], state("fan-pilot"))
    r = hub("update")
    ok("an update", r.returncode == 0 and open(LOCAL + "/lib/fan-pilot/ui.py").read() == "x = 3\n" and not state("fan-pilot")["news"], r.out)
    with open(HOME + "/.local/state/purple-palm-hub/log.jsonl") as f:
        done = [json.loads(s) for s in f if '"fan-pilot"' in s]
    ok("the journal tells one from the other", [e.get("update") for e in done] == [None, True], done)

    # what stable means, and dev
    git("fan-pilot", "tag", "stable")
    git("fan-pilot", "checkout", "-qb", "dev")
    put("fan-pilot", {"lib/ui.py": "x = 4\n"})
    git("fan-pilot", "checkout", "-q", "main")
    put("fan-pilot", {"lib/other.py": "z = 1\n"})
    hub("look")
    ok("main in front of stable is not offered", "последняя версия" in line("fan-pilot"), line("fan-pilot"))
    hub("set", "early", "yes")
    hub("look")
    ok("dev is, if early versions are wanted", state("fan-pilot")["target"] == git("fan-pilot", "rev-parse", "dev"), state("fan-pilot"))
    hub("install", "fan-pilot")
    ok("and gets installed", open(LOCAL + "/lib/fan-pilot/ui.py").read() == "x = 4\n")
    hub("set", "early", "no")
    hub("look")
    ok("back to stable: a laptop that is ahead is left alone", "последняя версия" in line("fan-pilot"), state("fan-pilot"))
    git("fan-pilot", "merge", "-q", "--no-edit", "dev")
    git("fan-pilot", "tag", "-f", "stable")
    hub("look")
    ok("until stable has caught up", state("fan-pilot")["news"] > 0, state("fan-pilot"))

    # installed by hand, not by the hub
    sh("bash", f"{HUBS}/fan-pilot/install.sh")
    hub("look")
    ok("a program installed by hand is recognized", "последняя версия" in line("fan-pilot"), state("fan-pilot"))
    with open(LOCAL + "/lib/fan-pilot/ui.py", "a") as f:
        f.write("# changed\n")
    hub("look")
    ok("changed files are news of an unknown number", state("fan-pilot")["news"] == -1, state("fan-pilot"))

    put("fan-pilot", {"fail": ""})
    git("fan-pilot", "tag", "-f", "stable")
    r = hub("install", "fan-pilot")
    ok("a failing installer is reported", r.returncode == 7, r.out)
    with open(HOME + "/.local/state/purple-palm-hub/log.jsonl") as f:
        last = json.loads(f.readlines()[-1])
    ok("and noted", (last["what"], last["name"], last["code"]) == ("install", "fan-pilot", 7), last)
    git("fan-pilot", "rm", "-q", "fail")
    put("fan-pilot", {"die": ""})
    git("fan-pilot", "tag", "-f", "stable")
    r = hub("install", "fan-pilot")
    ok("one that was killed counts as broken off", r.returncode == 130, f"{r.returncode} {r.out}")

    # a program that changes its name
    hub("install", "palm-monitor")
    ok("the old name", os.path.exists(LOCAL + "/lib/overdrive") and "последняя версия" in line("palm-monitor"), line("palm-monitor"))
    with open(LOCAL + "/lib/overdrive/overdrive-load", "wb") as f:
        f.write(b"\x7fELF")
    hub("look")
    ok("what was built on the laptop does not hide the version", "последняя версия" in line("palm-monitor"), state("palm-monitor"))
    for old, new in ("bin/overdrive", "bin/palm-monitor"), ("bin/overdrive-app", "bin/palm-monitor-app"):
        git("overdrive", "mv", old, new)
    put("overdrive", {"install.sh": INSTALL.replace("NAME", "palm-monitor") + "rm -rf $L/lib/overdrive $L/bin/overdrive*\n", "uninstall.sh": UNINSTALL.replace("NAME", "palm-monitor")})
    hub("look")
    ok("the new one is an update", "доступно обновление" in line("palm-monitor"), line("palm-monitor"))
    hub("update")
    ok("and takes its place", os.path.exists(LOCAL + "/lib/palm-monitor") and not os.path.exists(LOCAL + "/lib/overdrive") and "последняя версия" in line("palm-monitor"), line("palm-monitor"))

    # Arch Update, which goes along its branch by itself
    arch = HOME + "/.local/share/arch-update-cactus"
    head = lambda: sh("git", "rev-parse", "HEAD", cwd=arch).stdout.strip()
    branch = lambda name: git("arch-update-cactus", "rev-parse", name)
    put("arch-update-cactus", ARCH)
    git("arch-update-cactus", "tag", "stable")
    git("arch-update-cactus", "checkout", "-qb", "dev")
    put("arch-update-cactus", {"lib/ui.py": "x = 2\n"})
    git("arch-update-cactus", "checkout", "-q", "main")
    hub("set", "updates", "yes")
    r = hub("install", "arch-update")
    ok("Arch Update is installed", r.returncode == 0 and head() == branch("stable") and "последняя версия" in line("arch-update"), r.out)
    with open(HOME + "/.local/state/arch-update-auto/before.json") as f:
        d = json.load(f)
    ok("and knows already whether it may report", d["reports"] is True and len(d["report_id"]) == 8, d)
    hub("set", "early", "yes")
    hub("look")
    ok("its early version is offered", state("arch-update")["news"] == 1, state("arch-update"))
    r = hub("install", "arch-update")
    ok("and installed", r.returncode == 0 and head() == branch("dev") and "последняя версия" in line("arch-update"), r.out)
    git("arch-update-cactus", "checkout", "-q", "dev")
    put("arch-update-cactus", {"lib/ui.py": "x = 3\n"})
    hub("look")
    r = hub("install", "arch-update")
    ok("so is the next one", r.returncode == 0 and head() == branch("dev") and "последняя версия" in line("arch-update"), r.out)
    hub("set", "early", "no")
    hub("look")
    ok("the way back is offered too", "доступно обновление" in line("arch-update"), state("arch-update"))
    r = hub("install", "arch-update")
    ok("and works", r.returncode == 0 and head() == branch("stable") and "последняя версия" in line("arch-update"), r.out)
    r = hub("remove", "arch-update", "--purge")
    ok("it is removed with everything", r.returncode == 0 and not os.path.exists(arch) and "не установлена" in line("arch-update"), r.out)

    r = hub("remove", "fan-pilot", "--purge")
    ok("a removal", r.returncode == 0 and "удалён --purge" in r.out and "не установлена" in line("fan-pilot"), r.out)
    k = state("fan-pilot")
    ok("what there is on GitHub stays known", k["date"] and k["target"] and not {"commit", "mark", "when", "news"} & set(k), k)
    r = hub("remove", "all")
    ok("a removal of everything", r.returncode == 0 and not os.listdir(LOCAL + "/lib") and "не установлена" in line("palm-monitor"), r.out)
    sh("bash", f"{HUBS}/overdrive/install.sh")  # by hand; the hub does not know it yet

    # a server that says no, and no server
    class No(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="GitHub"')
            self.end_headers()

        def log_message(self, *a):
            pass

    s = http.server.HTTPServer(("127.0.0.1", 0), No)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    shutil.rmtree(HOME + "/.cache")
    r = hub("look", PURPLE_PALM_GITHUB=f"http://127.0.0.1:{s.server_port}/", NO_PROXY="*", no_proxy="*")
    ok("a closed repository", "требуется вход в GitHub" in line("fan-pilot"), r.out + line("fan-pilot"))
    ok("of an installed program too", "требуется вход в GitHub" in line("palm-monitor"), line("palm-monitor"))
    s.shutdown()
    r = hub("look", PURPLE_PALM_GITHUB="http://127.0.0.1:1/", NO_PROXY="*", no_proxy="*")
    ok("no network", r.returncode == 1 and "Нет связи" in r.out, r.out)
    r = hub("install", "fan-pilot", PURPLE_PALM_GITHUB="http://127.0.0.1:1/", NO_PROXY="*", no_proxy="*")
    ok("nothing is installed without it", r.returncode == 2 and "Нет связи" in r.out, r.out)
    ok("help", hub("help").returncode == 0 and hub("nonsense").returncode == 1)

    # the sign-in: gh must not get a terminal, or it would ask questions
    def gh(*lines):
        with open(T + "/bin/gh", "w") as f:
            f.write("\n".join(["#!/bin/sh", f'echo "$@" >>{T}/gh.log', "[ ! -t 0 ] && [ ! -t 1 ] || exit 9", *lines]) + "\n")
        os.chmod(T + "/bin/gh", 0o755)

    gh('[ "$2" != login ] || echo "! First copy your one-time code: WDJB-MJHT" >&2')
    events = T + "/events"
    r = hub("login", PURPLE_PALM_EVENTS=events)
    with open(events) as f:
        d = json.loads(f.readline())
    ok("the code for GitHub in our words", r.returncode == 0 and "Код для входа: WDJB-MJHT\n" in r.stdout and "https://github.com/login/device" in r.stdout and "First" not in r.out, r.out)
    ok("the window gets it", (d["stage"], d["code"]) == ("code", "WDJB-MJHT"), d)
    with open(T + "/gh.log") as f:
        said = f.read().splitlines()
    ok("then git knows who is there", said[-1] == "auth setup-git --hostname github.com", said)
    gh('echo "failed to authenticate via web browser: authentication timed out" >&2', "exit 1")
    r = hub("login")
    ok("a code that is too old", r.returncode == 1 and "Срок действия кода истёк" in r.stderr, r.out)
    gh("echo something else >&2", "exit 4")
    r = hub("login")
    ok("any other trouble in the words of gh", r.returncode == 4 and "something else" in r.stderr, r.out)


if __name__ == "__main__":
    began = time.time()
    try:
        main()
    finally:
        shutil.rmtree(T, ignore_errors=True)
    print(f"{'не прошло: ' + str(bad) if bad else 'всё прошло'}, {time.time() - began:.1f} с")
    sys.exit(bool(bad))
