"""Reports to the developer. Nothing goes out unless the user has allowed it in the settings, every kind for itself:

laptop    what the laptop is made of (laptop.py), once and again after a new BIOS, so that programs can support new models
errors    a program that could not be installed or whose service broke down, with the end of what it printed
daily     once a day what the programs say about their work: `NAME report --json`
updates   the result of every system update. Arch Update sends that by itself, to the same address and under the same ID; the
          hub only switches it on and off

Before anything is written down to be sent, names, passwords, addresses and serial numbers are taken out (`cleaner`). The
reports go to a small server (relay/ in the repository) that files them in a private repository on GitHub.

~/.local/state/purple-palm-hub/reports/
    state.json    {"id", "laptop", "tables": which laptop they described, "daily", "seen", "last", "wait", "sent": times, "units", "why"}
    outbox/       what waits to be sent: 20 at most, for a month at most
    sent/         the last ones that went out; refused/ those the server did not want
"""

import base64, contextlib, functools, glob, hashlib, io, json, os, platform, pwd, re, secrets, shutil, socket, subprocess, tarfile, time
import urllib.error, urllib.request
import hub

ADDRESS = os.environ.get("PURPLE_PALM_REPORTS", "https://arch-update-reports.cirill11100.workers.dev/report")
SYS = os.environ.get("PURPLE_PALM_SYS", "/sys")  # only for the tests
FOLDER = hub.STATE + "/reports"
OUTBOX, SENT, REFUSED = FOLDER + "/outbox", FOLDER + "/sent", FOLDER + "/refused"
KINDS = dict(laptop="laptop", errors="error", daily="daily")  # the setting and what the server calls it
ARCH = hub.ALL["arch-update"]
THEIRS = hub.HOME + "/.local/state/arch-update-auto/settings.json"  # what Arch Update may do, and its ID
FORMAT = 1  # one more, and every laptop describes itself again
LONGEST = 200_000  # signs of a log
WORDS = dict(install="установка", remove="удаление", purge="удаление", renew="обновление")


# ── what the user has allowed ──
def allowed():
    """{"laptop": True, ...}; "updates" is there only if Arch Update is installed."""
    conf = hub.settings()
    d = {k: conf[k] is True for k in KINDS}
    if ARCH.here:
        d["updates"] = hub.read(THEIRS, {}).get("reports") is True
    return d


def allow(kind, yes):
    """Whatever waits to be sent is dropped together with the permission."""
    hub.settings(**{kind: yes})
    if kind == "updates":
        if ARCH.here:
            theirs = hub.read(THEIRS, {})
            if yes and "report_id" not in theirs:
                hub.write(THEIRS, theirs | {"report_id": machine()})
            hub.run("python3", ARCH.home + "/lib/report.py", "--consent", "yes" if yes else "no")
    elif not yes:
        for path in waiting():
            if hub.read(path, {}).get("kind") == KINDS[kind]:
                with contextlib.suppress(OSError):
                    os.remove(path)
                if kind == "laptop":
                    state(laptop="", tables="")  # nobody has seen it yet, so once more if it is allowed again


def introduce():
    """Before Arch Update is installed: it learns the ID of this laptop and what the user has already said, and does not ask again."""
    said, theirs = hub.settings()["updates"], hub.read(THEIRS, {})
    if said is not None and "reports" not in theirs:
        mine = {"report_id": machine()} if said else {}
        hub.write(THEIRS, theirs | mine | {"reports": said, "reports_decided": time.strftime("%Y-%m-%d")})


# ── files ──
def state(**new):
    d = hub.read(FOLDER + "/state.json", {})
    if new:
        d |= new
        hub.write(FOLDER + "/state.json", d)
    return d


def machine(new=True):
    """The ID under which this laptop sends: a random number, the one of Arch Update if that has one. "" instead of a `new` one."""
    for d in hub.read(THEIRS, {}).get("report_id"), state().get("id"):
        if isinstance(d, str) and re.fullmatch("[0-9a-f]{8}", d):
            return d
    return state(id=secrets.token_hex(4))["id"] if new else ""


def waiting():
    return sorted(glob.glob(OUTBOX + "/*.json"))


def prune():
    for folder, most in (OUTBOX, 20), (SENT, 20), (REFUSED, 5):
        old = sorted(glob.glob(folder + "/*.json"))
        for i, path in enumerate(reversed(old)):
            if i >= most or time.time() - os.path.getmtime(path) > 30 * 86400:
                os.remove(path)


# ── nothing personal ──
# Words that are names on many laptops but stand everywhere in an output; as names they say nothing.
COMMON = {"arch", "archlinux", "linux", "user", "admin", "root", "home", "test", "pc", "computer", "laptop", "desktop", "localhost"}
HEX = "[0-9A-Fa-f]"
ADDRESSES = [  # what gives a laptop away wherever it stands
    (re.compile(rf"(?<![\w:-])(?:{HEX}{{2}}[:-]){{5}}{HEX}{{2}}(?![\w:-])"), "<mac>"),
    (re.compile(r"(?<![\w.-])(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(?![\w.-])"), "<ip>"),
    (re.compile(rf"(?<![\w:.])(?:(?:{HEX}{{1,4}}:){{4,7}}{HEX}{{1,4}}|(?:{HEX}{{1,4}}:)+:(?:{HEX}{{1,4}}:)*{HEX}{{1,4}})(?![\w:.])"), "<ip>"),
]
SECRETS = [
    # typed before its prompt was there, a password is shown on a line of its own above it
    (re.compile(r"(?im)^\S{1,128}\n(?=[^\n]*?(?:password|passphrase|пароль))(?=[^\n]*:[^\S\n]*$)"), "<ввод до запроса пароля>\n"),
    (re.compile(r"://[^\s/?#@:'\"<>]+(?::[^\s/?#'\"]*)?@"), "://<credentials>@"),
    (re.compile(r"(?i)([?&;#][\w.~%+-]{0,40}?(?:token|auth|key|pass|pwd|secret|sig|credential|session)[\w.~%+-]{0,40}=)[^\s&#;'\"<>()\[\],]+"), r"\1<secret>"),
    (re.compile(r"\b(?:gh[a-z]_|github_pat_)\w+"), "<secret>"),
    (re.compile(r"(?<![\w.+-])[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){0,8}\.(?!(?:service|socket|timer|mount|target|path|scope)\b)[A-Za-z]{2,24}\b"), "<email>"),
    (re.compile(rf"(?<!{HEX}){HEX}{{8}}-(?:{HEX}{{4}}-){{3}}{HEX}{{12}}(?!{HEX})"), "<uuid>"),
]
# syncthing@NAME.service, netctl@NETWORK.service; a number or a terminal says nothing
INSTANCE = re.compile(r"@(?!(?:\d+|tty\w*)\.\w+\b)[\w:.\\-]{1,255}(\.(?:service|socket|timer|path|target)\b)"), r"@<instance>\1"


@functools.cache
def serials():
    """What finds the serial numbers of this laptop: those that can be read without root."""
    paths = "class/power_supply/*/serial_number", "class/block/*/device/serial", "class/dmi/id/*serial*", "bus/usb/devices/*/serial"
    found = {one(p).strip() for pattern in paths for p in glob.glob(f"{SYS}/{pattern}")}
    # an address on the PCI bus stands in for the number of a USB controller; the others are what makers put in for "none"
    none = re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.\d|(.)\1*|(?i:not specified|unknown|default string|to be filled.*)")
    found = [re.escape(s) for s in found if len(s) >= 5 and not none.fullmatch(s)]
    return re.compile(rf"(?<!\w)(?:{'|'.join(found) or '(?!)'})(?!\w)")


def cleaner():
    """Takes out of a text whatever says whose laptop this is."""
    rules, homes = [], {os.path.expanduser("~").rstrip("/")}
    users, names = {os.environ.get("USER", ""), os.environ.get("LOGNAME", "")}, set()
    with contextlib.suppress(KeyError):
        me = pwd.getpwuid(os.getuid())
        users.add(me.pw_name)
        homes.add(me.pw_dir.rstrip("/"))
        names.update(w for w in re.split(r"[\s,]+", me.pw_gecos) if re.search(r"[^\W\d_]", w))
    hosts = {socket.gethostname(), socket.gethostname().split(".")[0]}
    for h in sorted(homes - {""}, key=len, reverse=True):
        rules.append((re.compile(r"(?<![\w.-])" + re.escape(h) + r"(?![\w.-])"), "~"))
    for u in users - {""}:  # in these places it is a name whatever it says
        rules += [(re.compile(re.escape(u) + "@" + re.escape(h), re.I), "<user>@<host>") for h in hosts - {""}]
        rules.append((re.compile(r"(?i)(password for |пароль для |/home/|user |пользовател[ья] )" + re.escape(u) + r"(?![\w-])"), r"\1<user>"))
    rules += SECRETS
    for words, instead in (users, "<user>"), (hosts, "<host>"), (names, "<name>"):
        for w in sorted(words, key=len, reverse=True):
            if len(w) >= 3 and w.lower() not in COMMON:
                rules.append((re.compile(r"(?<![\w<-])" + re.escape(w) + r"(?![\w>-])", re.I), instead))
    rules.append(INSTANCE)
    with contextlib.suppress(OSError):
        with open("/etc/machine-id") as f:
            rules.append((re.compile(f.read().strip() or "(?!)"), "<machine-id>"))
    return lambda text: hardware(swap(text, rules))


def swap(text, rules):
    for what, instead in rules:
        text = what.sub(instead, text)
    return text


def hardware(text):
    """The same for what describes the laptop itself: a user called like a word in the name of a chip must not spoil that."""
    return swap(serials().sub("<serial>", text), ADDRESSES)


def all_of(d, clean):
    """Every text in it, but not the names of the values: those come from our programs."""
    if isinstance(d, str):
        return clean(d)
    if isinstance(d, dict):
        return {str(k): all_of(v, clean) for k, v in d.items()}
    return [all_of(v, clean) for v in d] if isinstance(d, (list, tuple)) else d


# ── what goes into a report ──
def one(path, most=4096):
    try:
        with open(path, errors="replace") as f:
            return f.read(most)
    except OSError:
        return ""


def device():
    """In a few words what laptop this is; it stands in every report. The names of the values are those of Arch Update."""
    dmi = lambda name: one(f"{SYS}/class/dmi/id/{name}").strip()
    system = dict(line.split("=", 1) for line in one("/etc/os-release").splitlines() if "=" in line)
    cpu = re.search(r"^model name\s*:\s*(.+)$", one("/proc/cpuinfo"), re.M)
    memory = re.search(r"\d+", one("/proc/meminfo"))
    d = dict(
        vendor=dmi("sys_vendor"), model=dmi("product_name"), model_version=dmi("product_version"), family=dmi("product_family"),
        board_vendor=dmi("board_vendor"), board=dmi("board_name"), bios=dmi("bios_version"), bios_date=dmi("bios_date"),
        cpu=cpu[1].strip() if cpu else "", cores=os.cpu_count(), ram_gib=round(int(memory[0]) / 2**20, 1) if memory else None,
        arch=platform.machine(), kernel=platform.release(), distro=system.get("ID", "").strip('"'),
        desktop=os.environ.get("XDG_CURRENT_DESKTOP", ""), session=os.environ.get("XDG_SESSION_TYPE", ""),
    )  # fmt: skip
    return {k: hardware(v) if isinstance(v, str) else v for k, v in d.items() if v}


def which(d):
    """Another one for another laptop, another BIOS or a new format of its description."""
    return hashlib.sha1(repr([FORMAT] + [d.get(k) for k in ("vendor", "model", "board", "bios", "cpu")]).encode()).hexdigest()[:12]


def describe():
    import laptop

    return all_of(laptop.passport(), hardware)


def day():
    """{program: what it says about its work}."""
    clean, out = cleaner(), {}
    for p in hub.PROGRAMS:
        if p.here and not p.own:
            r = hub.run(f"{hub.LOCAL}/bin/{p.here}", "report", "--json", timeout=20)
            with contextlib.suppress(ValueError):
                d = json.loads(r.stdout)
                if r.returncode == 0 and isinstance(d, dict) and len(r.stdout) < 100_000:
                    out[p.name] = all_of(d, clean)
    return out


def versions():
    known = hub.state()["programs"]
    return {p.name: known.get(p.name, {}).get("commit", "")[:7] for p in hub.ALL.values() if p.here}


def failures(since):
    """What went wrong with the programs after that time: [(time, program, title, facts, log)]."""
    out = []
    for e in reversed(hub.log()):
        code = e.get("code")
        if e["t"] > since and e["name"] in hub.ALL and code not in (None, 0, 2, 3, 130):  # not: no network, does not fit, broken off
            title = f"{hub.ALL[e['name']].title}: {WORDS.get(e['what'], e['what'])}, код {code}"
            facts = {k: e[k] for k in ("what", "commit", "code", "secs", "why") if e.get(k)}
            log = e.get("why", "")
            with contextlib.suppress(OSError):
                with open(hub.saved(e), errors="replace") as f:
                    log = f.read()
            out.append((e["t"], e["name"], title, facts, log[-LONGEST:]))
    return out


def broken():
    """The services of our programs that have broken down: {unit: (since when, program)}."""
    out = {}
    for line in hub.run("systemctl", "list-units", "--failed", "--plain", "--no-legend", "--type=service").stdout.splitlines():
        unit = line.split()[0]
        p = next((p for p in hub.PROGRAMS if p.here and unit.removesuffix(".service") in (p.here, *p.units)), None)
        if p:
            out[unit] = hub.run("systemctl", "show", "--property=InactiveEnterTimestamp", "--value", unit).stdout.strip(), p
    return out


def queue(kind, program, data=None, title="", log="", clean=None):
    """Writes a report down; from here on it is only sent."""
    clean = clean or cleaner()
    known = hub.state()["programs"].get(program, {})
    t = max(int(time.time()), state().get("last", 0) + 1)  # two of the same second would be one for the server
    r = dict(
        schema=2, id=machine(), time=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t)), program=program, version=known.get("commit", "")[:7],
        kind=kind, title=clean(title)[:200], device=device(), data=all_of(data or {}, clean), log=clean(log),
    )  # fmt: skip
    os.makedirs(OUTBOX, mode=0o700, exist_ok=True)
    hub.write(f"{OUTBOX}/{t}-{kind}-{program}.json", r)
    state(last=t)
    prune()


def collect():
    """Writes down whatever is due."""
    now, d, may, this = time.time(), state(), allowed(), which(device())
    if may["laptop"] and d.get("laptop") != this:
        queue("laptop", hub.HUB.name, describe(), clean=hardware)
        state(laptop=this)
    if may["errors"]:
        seen = max(d.get("seen", 0), int(now) - 86400)
        for t, name, title, facts, log in failures(seen):
            queue("error", name, facts, title, log)
            seen = t
        units = broken()
        for unit, (when, p) in units.items():
            if d.get("units", {}).get(unit) != when:
                log = hub.run("journalctl", "--unit", unit, "--lines=200", "--no-pager", "--no-hostname", "--output=short-iso").stdout
                queue("error", p.name, {"unit": unit, "since": when}, f"{p.title}: служба остановлена из-за ошибки", log[-LONGEST:])
        state(seen=seen, units={unit: when for unit, (when, _) in units.items()})
    if may["daily"] and now - d.get("daily", 0) > 86400 - 1800:
        data = day()
        if data:
            queue("daily", hub.HUB.name, {"versions": versions()} | data)
            state(daily=now)


# The tables of the firmware say how a laptop drives its fans and charges its battery. Never MSDM: it holds the key of Windows.
TABLES = "DSDT", "SSDT*", "ECDT", "dynamic/SSDT*"


def tables():
    """Only root may read them, so this comes right after an installation, while sudo still remembers the password."""
    key = which(device())
    root = lambda *a: subprocess.run(["sudo", "-n", *a], stdin=subprocess.DEVNULL, capture_output=True)
    if not allowed()["laptop"] or state().get("tables") == key or not shutil.which("sudo") or root("true").returncode:
        return
    print("Чтение таблиц ACPI для отчёта о ноутбуке", flush=True)
    folder, found = f"{SYS}/firmware/acpi/tables", {}
    for path in sorted(p for t in TABLES for p in glob.glob(f"{folder}/{t}")):
        found[os.path.relpath(path, folder)] = root("cat", path).stdout
    if found:
        packed = io.BytesIO()
        with tarfile.open(fileobj=packed, mode="w:gz") as f:
            for name, data in found.items():
                info = tarfile.TarInfo(name)
                info.size = len(data)
                f.addfile(info, io.BytesIO(data))
        log = base64.encodebytes(packed.getvalue()).decode()
        if len(log) < 1_000_000:
            queue("laptop", hub.HUB.name, {name: len(data) for name, data in found.items()}, "таблицы ACPI", log, lambda text: text)
    state(tables=key)


# ── sending ──
def post(report):
    """(HTTP status, 0 if nobody answered; the answer; how long to wait)."""
    data = json.dumps(report, ensure_ascii=False).encode("utf-8", "replace")
    q = urllib.request.Request(ADDRESS, data, {"Content-Type": "application/json", "User-Agent": "purple-palm-hub"})
    try:
        with urllib.request.urlopen(q, timeout=30) as r:
            return r.status, answer(r), 0
    except urllib.error.HTTPError as e:
        after = e.headers.get("Retry-After") or ""
        return e.code, answer(e), int(after) if after.isdigit() else 0
    except (OSError, ValueError):
        return 0, {"error": "нет связи с сервером"}, 0


def answer(r):
    try:
        d = json.loads(r.read(65536))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def send():
    """What waits, the oldest first: five at a time, because the server takes six an hour from one laptop."""
    now, failed = time.time(), 0
    if now < state().get("wait", 0):
        return
    for path in waiting()[:5]:
        report = hub.read(path, {})
        code, said, after = post(report) if report else (400, {}, 0)
        if 200 <= code < 300:
            put(path, SENT)
            state(sent=now, why="", wait=0)
        elif code in (400, 413) and "schema" not in said.get("error", ""):
            put(path, REFUSED)
            state(why=said.get("error", ""))
        else:  # no network, too much at once, or a server that does not know these reports yet
            failed += 1
            state(why=said.get("error") or f"HTTP {code}", wait=now + max(after, 3000 if code else 0))
            if code not in (500, 502) or failed > 1:
                break
    prune()


def put(path, folder):
    os.makedirs(folder, mode=0o700, exist_ok=True)
    with contextlib.suppress(OSError):  # the permission has been taken back meanwhile
        os.replace(path, f"{folder}/{os.path.basename(path)}")


def work():
    """Everything the background does."""
    with hub.alone("reports", wait=False) as free:
        if free:
            collect()
            send()


# ── to be read ──
def words(d, indent=0):
    """The data as lines a person can read."""
    pad, out = "  " * indent, []
    for k, v in d.items() if isinstance(d, dict) else enumerate(d, 1):
        if isinstance(v, (dict, list)) and v:
            flat = isinstance(v, list) and not any(isinstance(x, (dict, list)) for x in v)
            out += [f"{pad}{k}: " + ", ".join(map(str, v))] if flat else [f"{pad}{k}:"] + words(v, indent + 1)
        elif v not in ("", None, [], {}):
            out.append(f"{pad}{k}: " + str(v).replace("\n", " "))
    return out


def preview():
    """All that would go out now if everything were allowed, and what has become of the last reports."""
    d, out = state(), [f"ID ноутбука: {machine(False) or 'появится при первой отправке'}"]
    if d.get("sent"):
        out.append(time.strftime("Последняя отправка: %d.%m.%Y %H:%M", time.localtime(d["sent"])))
    if waiting():
        out.append(f"Ожидают отправки: {len(waiting())}")
    if d.get("why"):
        out.append("Последняя ошибка: " + ("сервер пока не принимает такие отчёты, отправка повторится" if "schema" in d["why"] else d["why"]))
    out += ["", "ДАННЫЕ НОУТБУКА", "Отправляются один раз и повторно после обновления BIOS.", "", *words(device()), "", *words(describe())]
    out += ["", "ОШИБКИ ПРОГРАММ", "Отправляются, если программа не установилась или её служба остановилась.", ""]
    errors, clean = failures(time.time() - 86400), cleaner()
    for _, _, title, _, log in errors:
        out += [title, *clean(log).splitlines()[-40:], ""]
    out += [] if errors else ["За последние сутки ошибок не было.", ""]
    out += ["РАБОТА ПРОГРАММ", "Отправляется раз в сутки.", "", *(words(day()) or ["Установленные программы пока не передают таких данных."])]
    if ARCH.here:
        out += ["", "ОБНОВЛЕНИЯ СИСТЕМЫ", "Отчёт составляет Arch Update после каждого обновления. Его содержимое показано в настройках Arch Update."]
    return "\n".join(out)
