"""What the hub knows and does: which programs there are, what is installed, what is new, and how each of them is put in, renewed
and removed. Nothing here draws: the window and the icon read state.json, which `look` writes.

Every program stays in a repository of its own with its own installer. The hub keeps a copy of the repository and runs
install.sh from it, and the installed uninstall.sh; so a program can always be installed without the hub, and the hub notices
one that was.

state.json    {"checked": when, "online": is GitHub in reach, "programs": {name: {"commit", "mark", "when", "target", "date", "news", "changes", "fits", "why", "full", "size", "trouble"}}}
              commit: what is installed; mark: how its files looked then; target: what it should be; news: how many changes in
              between; changes: what they are, in words; full: does all of it work on this laptop; size: in bytes
log.jsonl     one line for everything that was done: {"t", "what", "name", "commit", "code", "secs"}, with "update" if it was there already
output/       what was printed meanwhile, if it was done in the window
reports/      see report.py
"""

import concurrent.futures, contextlib, fcntl, glob, hashlib, json, os, re, shutil, subprocess, sys, time

HOME = os.path.expanduser("~")
CACHE, STATE = HOME + "/.cache/purple-palm-hub", HOME + "/.local/state/purple-palm-hub"
OUTPUT = STATE + "/output"
CONF = HOME + "/.config/purple-palm-hub.json"
LOCAL = os.environ.get("PURPLE_PALM_LOCAL", "/usr/local")  # both only for the tests
GITHUB = os.environ.get("PURPLE_PALM_GITHUB", "https://github.com/Purple-Palm/")
REFS = [f"+refs/{a}*:refs/{b}*" for a, b in (("heads/main", "remotes/origin/main"), ("heads/dev", "remotes/origin/dev"), ("tags/stable", "tags/stable"))]
PARTS = "bin", "lib", "share", "install.sh", "uninstall.sh"  # a change anywhere else is no news for the laptop
QUIET = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_SSH_COMMAND="ssh -oBatchMode=yes -oConnectTimeout=10", LC_ALL="C.UTF-8")
DEVICE = "https://github.com/login/device"  # where the one-time code of a sign-in belongs
CLOSED = re.compile("could not read Username|[Rr]epository not found|Authentication failed|Permission denied|error: 40[134]|Host key")


class Trouble(Exception):
    """`kind`: "offline" or "closed" (the repository asks who is there); the text is for the log."""

    def __init__(self, kind, text):
        super().__init__(text)
        self.kind = kind


# ── files ──
def read(path, usual):
    try:
        with open(path) as f:
            d = json.load(f)
        return d if isinstance(d, type(usual)) else usual
    except (OSError, ValueError):
        return usual


def write(path, d):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(f"{path}.{os.getpid()}", "w") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(f"{path}.{os.getpid()}", path)


USUAL = dict(background=True, notify=True, motion=True, early=False)
PERMITS = dict(laptop=False, errors=False, daily=False, updates=None)  # what may be reported (report.py)


def settings(**new):
    """background: look for news every hour; notify: tell about them; motion: a moving sky; early: versions from `dev`. Of the PERMITS
    `updates` is only what was answered: whether Arch Update reports is written in its own settings. asked: has there been a question?"""
    d = USUAL | PERMITS | dict(asked=False) | read(CONF, {})
    if new:
        d |= new
        write(CONF, d)
    return d


@contextlib.contextmanager
def alone(name, wait=True, folder=STATE):
    """One at a time. Gives False instead of waiting if someone is already at it."""
    os.makedirs(folder, exist_ok=True)
    with open(f"{folder}/{name}.lock", "w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        except OSError:
            yield False
        else:
            yield True


def state():
    return {"checked": 0, "online": True, "programs": {}} | read(STATE + "/state.json", {})


def learn(name, **new):
    """Changes what is known about one program."""
    with alone("state"):
        d = state()
        d["programs"].setdefault(name, {}).update(new)
        write(STATE + "/state.json", d)


def log():
    """What was done, the latest first."""
    try:
        with open(STATE + "/log.jsonl") as f:
            lines = f.readlines()[-200:]
    except OSError:
        return []
    out = []
    for line in reversed(lines):
        with contextlib.suppress(ValueError):
            out.append(json.loads(line))
    return out


def note(**d):
    os.makedirs(STATE, exist_ok=True)
    with open(STATE + "/log.jsonl", "a") as f:
        f.write(json.dumps({"t": round(time.time()), **d}, ensure_ascii=False) + "\n")


def saved(e):
    """Where the output of an entry of the log is kept."""
    return f"{OUTPUT}/{e['t']}-{e['name']}.log"


def run(*a, cwd=None, timeout=60):
    """A quiet command; one that takes too long counts as failed."""
    try:
        return subprocess.run(a, cwd=cwd, env=QUIET, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(a, 124, "", "timed out")
    except OSError as e:
        return subprocess.CompletedProcess(a, 127, "", str(e))


def blob(path):
    """The name git gives to the contents of a file."""
    with open(path, "rb") as f:
        d = f.read()
    return hashlib.sha1(b"blob %d\0" % len(d) + d).hexdigest()


def weight(path):
    """The bytes of a file, or of everything in a folder besides what git and Python put there."""
    if not os.path.isdir(path):
        return os.path.getsize(path) if os.path.exists(path) else 0
    return sum(weight(f"{path}/{f}") for f in os.listdir(path) if f not in (".git", "__pycache__"))


def built(path):
    """Was it compiled on this laptop? Then no commit has it."""
    with open(path, "rb") as f:
        return f.read(4) == b"\x7fELF"


# ── a program ──
class Program:
    """A program whose install.sh puts bin/* into /usr/local/bin and lib/* with uninstall.sh into /usr/local/lib/NAME."""

    own = False  # does it keep itself up to date?

    def __init__(self, name, title, what, repo="", older=(), units=(), full="check", part=""):
        self.name, self.title, self.what = name, title, what
        self.repo, self.names = repo or name, (name, *older)
        self.units = units  # its services besides the one that is called like the program
        self.full, self.part = full, part  # how it tells whether all of it works on this laptop, and what does if not
        self.copy = f"{CACHE}/{name}"

    # ── what is installed ──
    @property
    def here(self):
        """The name it is installed under, "" if it is not."""
        return next((n for n in self.names if os.path.exists(f"{LOCAL}/lib/{n}/uninstall.sh")), "")

    @property
    def window(self):
        """The command that opens it."""
        return [f"{LOCAL}/bin/{self.here}-app"]

    def files(self):
        n = self.here
        paths = f"{LOCAL}/bin/{n}", f"{LOCAL}/bin/{n}-app", *glob.glob(f"{LOCAL}/lib/{n}/*")
        return {os.path.basename(p): blob(p) for p in paths if os.path.isfile(p) and not built(p)}

    def mark(self):
        return hashlib.sha1(repr(sorted(self.files().items())).encode()).hexdigest()

    def commit(self, known):
        """The commit that is installed: the one we put in, or else the newest whose files look like that; "" if there is none."""
        if known.get("commit") and known.get("mark") == self.mark():
            return known["commit"]
        files = self.files()
        for c in self.git("rev-list", "--all", "--max-count=300", "--", *PARTS).stdout.split():
            tree = self.git("ls-tree", "-r", c, "bin", "lib", "uninstall.sh").stdout
            tree = {os.path.basename(path): meta.split()[2] for meta, path in (line.split("\t") for line in tree.splitlines())}
            if files and all(tree.get(n) == b for n, b in files.items()):
                return c
        return ""

    # ── what there is on GitHub ──
    def git(self, *a, timeout=60):
        return run("git", *a, cwd=self.copy, timeout=timeout)

    def fetch(self):
        """Brings the copy of the repository up to date: as a stranger, then with the login of git, then with an SSH key."""
        if not os.path.isdir(self.copy + "/.git"):
            shutil.rmtree(self.copy, ignore_errors=True)
            os.makedirs(self.copy)
            self.git("init", "--quiet")
        ways = [["-c", "credential.helper=", GITHUB + self.repo], [GITHUB + self.repo]]
        if GITHUB.startswith("https://github.com/"):
            ways.append([GITHUB.replace("https://github.com/", "git@github.com:") + self.repo])
        usual = int(self.git("config", "hub.way").stdout or 0)
        why = ""
        for i in sorted(range(len(ways)), key=lambda i: i != usual):
            *options, url = ways[i]
            r = self.git(*options, "fetch", "--quiet", "--force", "--prune", "--no-tags", url, *REFS)
            if r.returncode == 0:
                if i != usual:
                    self.git("config", "hub.way", str(i))
                return
            why += r.stderr
            if not CLOSED.search(r.stderr):
                raise Trouble("offline", why.strip())
        raise Trouble("closed", why.strip())

    def sha(self, ref):
        return self.git("rev-parse", "--verify", "--quiet", ref + "^{commit}").stdout.strip()

    def target(self, early=False):
        """What the laptop should have: the version that has passed its tests, or with `early` the one that is to come."""
        main, dev = self.sha("origin/main"), self.sha("origin/dev")
        if early and dev and not self.within(dev, main):
            return dev
        return main if early else self.sha("refs/tags/stable") or main

    def within(self, a, b):
        """Does `b` have everything `a` has?"""
        return bool(a and b) and self.git("merge-base", "--is-ancestor", a, b).returncode == 0

    def news(self, old, new):
        """How many changes `new` brings to a laptop that has `old`; 0 for none, -1 if nobody knows what is installed."""
        if not old or self.git("cat-file", "-e", old + "^{commit}").returncode:
            return -1
        if self.within(new, old) or self.git("diff", "--quiet", old, new, "--", *PARTS).returncode == 0:
            return 0
        return int(self.git("rev-list", "--count", f"{old}..{new}", "--", *PARTS).stdout or 0) or -1

    def changes(self, old, new):
        """What is new, in the words of NEWS.md: what `old` did not know yet, or the latest entry if there is nothing to compare."""
        text = self.git("show", new + ":NEWS.md").stdout
        if old and old != new:
            before = set(self.git("show", old + ":NEWS.md").stdout.splitlines())
        else:
            before, text = set(), re.split(r"^## ", text, flags=re.M)[1:2]
            text = text[0] if text else ""
        return [s[2:].strip() for s in text.splitlines() if s.startswith("- ") and s not in before][:20]

    def checkout(self, commit):
        r = self.git("checkout", "--quiet", "--force", "--detach", commit)
        self.git("clean", "-fdxq")
        if r.returncode:
            raise Trouble("", r.stderr.strip())

    def suits(self):
        """Does the version in the copy fit this laptop, and if not, why: the program itself answers that."""
        tool = min(os.listdir(self.copy + "/bin"), key=len)
        r = run("python3", "-IB", f"bin/{tool}", "check", cwd=self.copy, timeout=20)
        return r.returncode == 0, (r.stderr or r.stdout).strip()

    def supports(self):
        """Does all of it work on this laptop? None if an older version does not know the question."""
        tool = [f"{LOCAL}/bin/{self.here}"] if self.here else ["python3", "-IB", "bin/" + min(os.listdir(self.copy + "/bin"), key=len)]
        r = run(*tool, *self.full.split(), cwd=self.copy, timeout=20)
        return True if r.returncode == 0 else False if "провере" in r.stdout + r.stderr else None

    def weigh(self):
        """How many bytes it is."""
        n = self.here
        paths = [f"{LOCAL}/bin/{n}", f"{LOCAL}/bin/{n}-app", f"{LOCAL}/lib/{n}"] if n else [f"{self.copy}/{p}" for p in PARTS]
        return sum(map(weight, paths))

    def look(self, early=False):
        """Everything state.json says about it."""
        known = state()["programs"].get(self.name, {})
        d = dict(trouble="")
        try:
            self.fetch()
        except Trouble as e:
            d["trouble"] = e.kind
            if not self.sha("origin/main"):
                return d
        t = self.target(early)
        d |= dict(target=t, date=int(self.git("log", "-1", "--format=%ct", t).stdout or 0), news=0)
        if self.here:
            c = self.commit(known)
            d |= dict(commit=c, mark=self.mark() if c else "", news=self.news(c, t))
            d |= dict(changes=self.changes(c if d["news"] else "", t), full=self.supports(), size=self.weigh())
        elif not d["trouble"]:
            d["changes"] = self.changes("", t)
            with alone(self.name, wait=False, folder=CACHE) as free:
                if free:
                    self.checkout(t)
                    d["fits"], d["why"] = self.suits()
                    d |= dict(full=self.supports(), size=self.weigh())
        return d

    # ── changes ──
    def put(self):
        return subprocess.call(["bash", "./install.sh"], cwd=self.copy)

    def drop(self, purge):
        return subprocess.call(["bash", f"{LOCAL}/lib/{self.here}/uninstall.sh", *["--purge"] * purge])


class ArchUpdate(Program):
    """Lives in the home folder and follows its own `stable` every hour, or `dev`, so the hub only starts what it brings along."""

    own = True
    home = HOME + "/.local/share/arch-update-cactus"
    channel = HOME + "/.local/state/arch-update-auto/channel"
    window = [HOME + "/.local/bin/arch-update-launcher"]

    @property
    def here(self):
        return self.name if os.path.isdir(self.home + "/.git") and os.path.exists(self.window[0]) else ""

    @property
    def early(self):
        """Does it follow `dev`?"""
        return os.path.exists(self.channel)

    def mark(self):
        return "own"

    def commit(self, known):
        return run("git", "rev-parse", "HEAD", cwd=self.home).stdout.strip()

    def news(self, old, new):
        """The way back from `dev` has to be walked, even if there is nothing newer at its end."""
        return -1 if self.early and not settings()["early"] else super().news(old, new)

    def suits(self):
        return (True, "") if shutil.which("pacman") else (False, "Требуется Arch Linux.")

    def supports(self):
        return self.suits()[0]

    def weigh(self):
        return weight(self.home) if self.here else super().weigh()

    def put(self):
        """Its installer brings it here and moves it from one branch to the other; along a branch it goes by itself."""
        early = settings()["early"] and self.sha("HEAD") == self.sha("origin/dev")
        if self.here and self.early == early:
            code = subprocess.call([HOME + "/.local/bin/arch-update-cactus-sync"])
            return 0 if code == 10 else code
        if self.early and not early and self.sha("origin/dev"):
            self.checkout("origin/dev")  # the installer that knows the way back
        if not self.here:
            import report

            report.introduce()
        return subprocess.call(["bash", "./install.sh"], cwd=self.copy, env=os.environ | {"ARCH_UPDATE_CHANNEL": "dev" if early else "stable"})

    def drop(self, purge):
        code = subprocess.call(["bash", self.home + "/install.sh", "--uninstall"])
        if purge and not code:
            for path in self.home, HOME + "/.local/state/arch-update-auto":
                shutil.rmtree(path, ignore_errors=True)
        return code


class Hub(Program):
    """The hub itself: the same in the home folder, and nobody has to agree to a new version that passes its self-test."""

    own = True
    home = HOME + "/.local/share/purple-palm-hub"

    @property
    def here(self):
        return self.name if os.path.exists(self.home + "/uninstall.sh") else ""

    def files(self):
        return {os.path.basename(p): blob(p) for p in glob.glob(self.home + "/*") if os.path.isfile(p)}

    def suits(self):
        """Exit code 4: the new version needs packages this laptop does not have, so somebody has to type a password."""
        r = run("python3", "-IB", "bin/purple-palm-hub", "self-test", cwd=self.copy, timeout=90)
        return r.returncode == 0, "packages" if r.returncode == 4 else (r.stderr or r.stdout).strip()[-600:]

    def drop(self, purge):
        return subprocess.call(["bash", self.home + "/uninstall.sh", *["--purge"] * purge])

    def renew(self):
        """Without anybody watching: 10 there is a new version now, 0 nothing to do, 1 the new one did not pass."""
        known = state()["programs"].get(self.name, {})
        self.fetch()
        t = self.target(settings()["early"])
        news = self.news(self.commit(known), t)
        if not news or known.get("refused") == t and time.time() - known.get("refused_at", 0) < 86400:
            return 0
        self.checkout(t)
        ok, why = self.suits()
        if ok:
            r = run("bash", "./install.sh", "--sync", cwd=self.copy, timeout=120)
            ok, why = r.returncode == 0, r.stderr.strip()
        note(what="renew", name=self.name, commit=t, code=0 if ok else 1, why=why[-600:])
        if not ok:
            learn(self.name, refused=t, refused_at=time.time(), why=why)
            return 1
        learn(self.name, commit=t, mark=self.mark(), when=time.time(), target=t, news=0, why="")
        return 10


HUB = Hub("purple-palm-hub", "Purple Palm Dev Hub", "Установка, обновление и удаление программ Purple Palm.", "Purple-Palm-Dev-Hub")
PROGRAMS = [
    ArchUpdate("arch-update", "Arch Update", "Обновление системы: ответы на вопросы pacman, проверка результата, журнал.", "arch-update-cactus"),
    Program("battery-workout", "Battery Workout", "Тренировочные циклы батареи, заряд и напряжение каждой ячейки, заключение о её состоянии.", units=("battery-normal-mode",)),
    Program(
        "fan-pilot", "Fan Pilot", "Вентиляторы, температура и нагрузка процессора, управление кулером на HP 15-bw0xx.",
        full="check control", part="доступно наблюдение",
    ),  # fmt: skip
    Program(
        "palm-monitor", "Palm Monitor", "Процессор, память, диски, сеть, процессы и профили скорости процессора.", "overdrive",
        older=("overdrive",), full="check --profiles", part="без профилей процессора",
    ),  # fmt: skip
]
ALL = {p.name: p for p in (*PROGRAMS, HUB)}
LEAVING = [ALL[n] for n in ("battery-workout", "palm-monitor", "fan-pilot", "arch-update", "purple-palm-hub")]  # the order of a removal


# ── the work, as the terminal and the window see it ──
def look():
    """Asks GitHub about everything at once. Returns False if somebody else is just doing it."""
    with alone("look", wait=False) as free:
        if not free:
            return False
        early = settings()["early"]
        with concurrent.futures.ThreadPoolExecutor() as pool:
            answers = dict(zip(ALL, pool.map(lambda p: p.look(early) if p is not HUB else glance(early), ALL.values())))
        with alone("state"):
            d = state()
            for name, new in answers.items():
                old = d["programs"].setdefault(name, {})
                if ALL[name].here:
                    old.pop("fits", None)
                    old.pop("why", None)
                else:
                    for k in "commit", "mark", "when":
                        old.pop(k, None)
                old.update(new)
            if any(a["trouble"] != "offline" for a in answers.values()):
                d["checked"] = time.time()
            d["online"] = any(a["trouble"] != "offline" for a in answers.values())
            write(STATE + "/state.json", d)
        return True


def glance(early):
    """The hub in the list: its files may be those of a folder somebody works in, so there is no self-test here."""
    known = state()["programs"].get(HUB.name, {})
    try:
        HUB.fetch()
    except Trouble as e:
        return dict(trouble=e.kind)
    t, c = HUB.target(early), HUB.commit(known)
    date = int(HUB.git("log", "-1", "--format=%ct", t).stdout or 0)
    return dict(trouble="", target=t, date=date, commit=c, mark=HUB.mark(), news=HUB.news(c, t))


def tell(**d):
    """Something for the window that has started this command."""
    if "PURPLE_PALM_EVENTS" in os.environ:
        with open(os.environ["PURPLE_PALM_EVENTS"], "a") as f:
            f.write(json.dumps({"t": time.time(), **d}) + "\n")


def loud(text):
    return f"\x1b[1m{text}\x1b[0m" if sys.stdout.isatty() else text


def stage(p, what):
    """Tells the window how far the work is, and the terminal too."""
    names = dict(download="Загрузка", check="Проверка", install="Установка", remove="Удаление")
    if what in names:
        print(loud(f"{names[what]}: {p.title}"), flush=True)
    tell(name=p.name, stage=what)


WHY = dict(
    offline="Нет связи с GitHub. Проверьте подключение к интернету.",
    closed="Репозиторий закрыт. Для установки требуется вход в GitHub.",
)


def ended(code):
    """The exit code of a program's own script; one that was killed counts as broken off, like with Ctrl+C."""
    return 130 if code < 0 else code


def install(p):
    """Puts a program in or renews it; the exit code of its installer, 3 if it does not fit, 2 if it could not be had."""
    began, update = time.time(), dict(update=True) if p.here else {}
    commit, code = "", 2
    try:
        stage(p, "download")
        with alone(p.name, folder=CACHE):
            p.fetch()
            commit = p.target(settings()["early"])
            p.checkout(commit)
            stage(p, "check")
            ok, why = p.suits()
            if ok or p is HUB and why == "packages":
                stage(p, "install")
                code = ended(p.put())
            else:
                print(why, file=sys.stderr)
                code = 3
    except Trouble as e:
        print(WHY.get(e.kind) or e, file=sys.stderr)
        commit = ""
    except KeyboardInterrupt:
        code = 130
    if code == 0:
        learn(p.name, commit=p.commit({}) if p.own and p is not HUB else commit, mark=p.mark(), when=began, news=0, target=commit, trouble="")
        if p is not HUB:
            learn(p.name, full=p.supports(), size=p.weigh())
        import report

        report.tables()
    note(what="install", name=p.name, commit=commit, code=code, secs=round(time.time() - began), **update)
    stage(p, "done" if code == 0 else "failed")
    return code


def remove(p, purge=False):
    began = time.time()
    stage(p, "remove")
    try:
        code = ended(p.drop(purge))
    except KeyboardInterrupt:
        code = 130
    if code == 0 and p is not HUB:
        with alone("state"):
            d = state()
            for k in "commit", "mark", "when", "news", "told":  # what there is on GitHub stays known
                d["programs"].get(p.name, {}).pop(k, None)
            write(STATE + "/state.json", d)
    if p is not HUB or code:
        note(what="purge" if purge else "remove", name=p.name, code=code, secs=round(time.time() - began))
    stage(p, "done" if code == 0 else "failed")
    return code


UNSIGNED = {  # why a sign-in did not work out: what gh says, and our words for it
    "timed out|expired": "Срок действия кода истёк.", "denied": "Доступ не подтверждён.", "dial tcp|no such host|connection": "Нет связи с GitHub.",
}  # fmt: skip


def login():
    """Signs git in to GitHub, for the repositories that are not public yet. The command of GitHub does it, but without a terminal: so it
    asks nothing, and its one-time code is told in our words. The window opens the page by itself, it may bring the browser to the front."""
    if not shutil.which("gh"):
        print("Для входа устанавливается программа GitHub.", flush=True)
        code = subprocess.call(["sudo", "pacman", "-S", "--needed", "--noconfirm", "github-cli"])
        if code:
            return code
    said, shown = [], ""
    ask = "gh", "auth", "login", "--hostname", "github.com", "--git-protocol", "https", "--web"
    pipe = dict(stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    with subprocess.Popen(ask, env=os.environ | dict(NO_COLOR="1", GH_PROMPT_DISABLED="1"), **pipe) as p:
        for line in p.stdout:
            said.append(line)
            code = re.search(r"\b[0-9A-Z]{4}-[0-9A-Z]{4}\b", line)
            if code and not shown:
                shown = code[0]
                print(f"Код для входа: {loud(shown)}\n\n1. Откройте страницу {DEVICE}\n2. Войдите в свою учётную запись GitHub.")
                print("3. Введите код и подтвердите доступ.\n\nОжидание подтверждения.", flush=True)
                tell(name="", stage="code", code=shown)
                if "PURPLE_PALM_EVENTS" not in os.environ and shutil.which("xdg-open"):
                    quiet = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    subprocess.Popen(["xdg-open", DEVICE], start_new_session=True, **quiet)
    code, text = ended(p.returncode), "".join(said[-3:]).strip()
    if code:
        print("Вход не выполнен.", next((words for sign, words in UNSIGNED.items() if re.search(sign, text)), text), file=sys.stderr)
        return code
    code = subprocess.call(["gh", "auth", "setup-git", "--hostname", "github.com"])
    if not code:
        print("Вход выполнен.")
    return code


def waiting(d=None):
    """The installed programs that have something new."""
    d = (d or state())["programs"]
    return [p for p in ALL.values() if p.here and d.get(p.name, {}).get("news")]


def status(p, d=None):
    """(what the list says about a program, its kind: "fine", "new", "absent", "unfit", "closed", "unknown")."""
    k = (d or state())["programs"].get(p.name, {})
    if p.here:
        if k.get("news"):
            return "доступно обновление", "new"
        if k.get("trouble") == "closed":
            return "требуется вход в GitHub", "closed"
        return ("последняя версия", "fine") if k.get("target") else ("версия не проверена", "unknown")
    if k.get("trouble") == "closed":
        return "требуется вход в GitHub", "closed"
    if k.get("fits") is False:
        return "не поддерживается", "unfit"
    return "не установлена", "absent"


HELP = """purple-palm-hub                          открыть окно
purple-palm-hub --tray                   только значок в трее
purple-palm-hub list                     программы и их состояние
purple-palm-hub look                     проверить обновления
purple-palm-hub install ИМЯ              установить или обновить программу
purple-palm-hub update                   обновить всё установленное
purple-palm-hub login                    войти в GitHub (для закрытых репозиториев)
purple-palm-hub remove ИМЯ [--purge]     удалить программу, с --purge вместе с настройками и журналами
purple-palm-hub remove all [--purge]     удалить все программы и хаб
purple-palm-hub set НАСТРОЙКА yes|no     изменить настройку
purple-palm-hub report                   показать, какие данные отправляются разработчику
Имена: """ + ", ".join(ALL) + "\nНастройки: " + ", ".join(USUAL | PERMITS)


def main(a):
    what, names = a[0], [x for x in a[1:] if x != "--purge"]
    purge = "--purge" in a
    if what == "list":
        for p in ALL.values():
            print(f"{p.name:17}{p.title:22}{status(p)[0]}")
        return 0
    if what == "look":
        look()
        d = state()
        for p in waiting(d):
            print(f"{p.title}: доступно обновление")
        return 0 if d["online"] else print(WHY["offline"], file=sys.stderr) or 1
    if what == "login":
        try:
            return login()
        except KeyboardInterrupt:
            return 130
    if what == "set" and len(names) == 2 and names[0] in USUAL | PERMITS and names[1] in ("yes", "no"):
        if names[0] in PERMITS:
            import report

            report.allow(names[0], names[1] == "yes")
            settings(asked=True)
        else:
            settings(**{names[0]: names[1] == "yes"})
        return 0
    if what == "report":
        import report

        if names != ["--send"]:
            return print(report.preview()) or 0
        report.work()
        return 0
    if what == "renew":
        with alone("work", wait=False) as free:
            try:
                return HUB.renew() if free else 0
            except Trouble:
                return 0
    if what == "install" and names and set(names) <= set(ALL):
        todo = [(install, ALL[n]) for n in names]
    elif what == "update" and not names:
        todo = [(install, p) for p in waiting()]
    elif what == "remove" and names and set(names) <= {*ALL, "all"}:
        todo = [(lambda p: remove(p, purge), p) for p in LEAVING if p.here and (p.name in names or "all" in names)]
    else:
        print(HELP)
        return 0 if what in ("help", "-h", "--help") else 1
    with alone("work", wait=False) as free:
        if not free:
            print("Выполняется другая операция. Дождитесь её завершения.", file=sys.stderr)
            return 1
        worst = 0
        for do, p in todo:
            worst = do(p) or worst
            if worst and do is not install:
                break  # what is left may need what could not be removed
        return worst
