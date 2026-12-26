"""The reports, from the permission to the real server (relay/worker.js, needs node): python3 tests/test_report.py"""

import base64, http.server, io, json, os, shutil, subprocess, sys, tarfile, tempfile, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(prefix="hub-report-")
HOME, LOCAL, SYS, BIN = T + "/home/marlene", T + "/local", T + "/sys", T + "/bin"
STATE, ARCH = HOME + "/.local/state/purple-palm-hub", HOME + "/.local/state/arch-update-auto/settings.json"
bad = 0


def ok(what, yes, more=""):
    global bad
    bad += not yes
    print(("PASS " if yes else "FAIL ") + what + ("" if yes else f"  {more}"))


def put(path, text, mode=0o644):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    os.chmod(path, mode)


def hub(*a, to="", **env):
    env = dict(
        PATH=f"{BIN}:{os.environ['PATH']}", HOME=HOME, USER="marlene", LANG="C.UTF-8", NO_PROXY="*", no_proxy="*", XDG_CURRENT_DESKTOP="sway",
        PURPLE_PALM_LOCAL=LOCAL, PURPLE_PALM_SYS=SYS, PURPLE_PALM_REPORTS=to or f"http://127.0.0.1:{port}/report",
    ) | env  # fmt: skip
    r = subprocess.run([sys.executable, "-B", ROOT + "/bin/purple-palm-hub", *a], env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    r.out = r.stdout + r.stderr
    return r


def files(folder):
    return sorted(os.listdir(f"{STATE}/reports/{folder}")) if os.path.isdir(f"{STATE}/reports/{folder}") else []


def told():
    """What the server has filed since the last time."""
    time.sleep(0.2)
    out, news[:] = news[:], []
    return out


def later(**new):
    """As if it had been so before."""
    with open(STATE + "/reports/state.json") as f:
        d = json.load(f)
    put(STATE + "/reports/state.json", json.dumps(d | new))


def failure(name, text, **more):
    e = dict(t=round(time.time()), what="install", name=name, commit="c" * 40, code=7, secs=3) | more
    os.makedirs(STATE, exist_ok=True)
    with open(STATE + "/log.jsonl", "a") as f:
        f.write(json.dumps(e) + "\n")
    put(f"{STATE}/output/{e['t']}-{name}.log", text)


def server(status, answer):
    """One that always says the same."""

    class Same(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            asked.append(self.path)
            self.send_response(status)
            self.end_headers()
            self.wfile.write(json.dumps(answer).encode())

        def log_message(self, *a):
            pass

    asked = []
    s = http.server.HTTPServer(("127.0.0.1", 0), Same)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{s.server_port}/report", asked


def main():
    for name, text in dict(sys_vendor="HP", product_name="HP Laptop 15-bw0xx", board_name="8332", bios_version="F.52").items():
        put(f"{SYS}/class/dmi/id/{name}", text + "\n")
    put(SYS + "/class/power_supply/BAT0/serial_number", " 41167 83920\n")
    for name in "DSDT", "SSDT1", "MSDM":
        put(f"{SYS}/firmware/acpi/tables/{name}", name * 50)
    put(BIN + "/sudo", "#!/bin/sh\nshift\nexec \"$@\"\n", 0o755)
    put(BIN + "/systemctl", f"#!/bin/sh\n[ $1 = show ] && echo 'Sat 2026-12-26 08:00:00' || cat {T}/units 2>/dev/null\n", 0o755)
    put(BIN + "/journalctl", "#!/bin/sh\necho 'fan-pilot[7]: cannot read /home/marlene/x'\n", 0o755)
    put(LOCAL + "/lib/fan-pilot/uninstall.sh", "")
    put(LOCAL + "/bin/fan-pilot", "#!/bin/sh\n[ \"$*\" = 'report --json' ] && echo '{\"fans\": [{\"rpm\": 2900}], \"note\": \"from marlene at 192.168.1.77\"}'\n", 0o755)
    put(LOCAL + "/lib/battery-workout/uninstall.sh", "")
    put(LOCAL + "/bin/battery-workout", "#!/bin/sh\necho 'Записей ещё нет'\n", 0o755)

    # ── nothing without a permission ──
    failure("fan-pilot", "error")
    hub("report", "--send")
    ok("without a permission nothing is sent and nothing is written down", not told() and not files("outbox") and not files("sent"))
    r = hub("report")
    ok("but everything can be looked at", all(s in r.stdout for s in ("model: HP Laptop 15-bw0xx", "Fan Pilot: установка, код 7", "rpm: 2900")), r.out)
    ok("that makes no ID", "появится при первой отправке" in r.stdout and not os.path.exists(STATE + "/reports/state.json"), r.stdout[:200])

    # ── the laptop ──
    hub("set", "laptop", "yes")
    r = hub("report", "--send")
    (d,) = told() or [{}]
    ok("a laptop describes itself", d.get("path", "").startswith("laptops/") and json.loads(d["text"])["passport"] == 1, (d, r.out))
    ok("the server says which one it is", " · HP Laptop 15-bw0xx · данные ноутбука · " in d["title"] and d["labels"] == ["ноутбук"] and d["open"], d["title"])
    ok("what it is made of and where it runs", all(s in d["body"] for s in ("`F.52`", "`8332`", "`sway`")), d["body"][:900])
    ok("the report is kept", len(files("sent")) == 1 and not files("outbox"))
    hub("report", "--send")
    ok("once is enough", not told())
    put(SYS + "/class/dmi/id/bios_version", "F.53\n")
    hub("report", "--send")
    ok("until there is another BIOS", len(told()) == 1)

    # ── errors ──
    text = "Загрузка: Fan Pilot\nhunter2\n[sudo] password for marlene: \nerror: /home/marlene/x: https://bob:secret@example.org\n"
    text += f"3c:95:09:aa:bb:cc 192.168.1.77 fe80::1 marlene@example.org {T}/home/marlene/y battery 41167 83920, 41167 839201\n"
    text += "ghp_abcdefghijklmnop UUID=1b2c3d4e-5f60-4718-92a3-b4c5d6e7f809 vpn@office.service getty@tty1.service pacman 7.1.0-1\n"
    failure("fan-pilot", text)
    hub("report", "--send")
    ok("errors are a permission of their own", not told())
    hub("set", "errors", "yes")
    hub("report", "--send")
    got = told()
    ok("the failures of the last day are sent, each for itself", [g["title"].split(" · ")[2] for g in got] == ["Fan Pilot: установка, код 7"] * 2, got)
    log = got[-1]["text"]
    gone = "hunter2 marlene bob secret@ 3c:95 192.168 fe80 ghp_ 1b2c3d4e office".split() + ["41167 83920,"]
    ok("nothing in them says whose laptop it is", not [w for w in gone if w in log], log)
    ok("the rest is still there", all(w in log for w in ("Загрузка: Fan Pilot", "~/y", "getty@tty1.service", "pacman 7.1.0-1", "41167 839201")), log)
    hub("report", "--send")
    ok("each only once", not told())
    failure("palm-monitor", "", code=2)
    failure("palm-monitor", "", code=130)
    hub("report", "--send")
    ok("no network and Ctrl+C are no errors", not told())
    put(T + "/units", "fan-pilot.service loaded failed failed x\nsomething.service loaded failed failed x\n")
    hub("report", "--send")
    (d,) = told() or [{}]
    ok("a service that broke down", "Fan Pilot: служба остановлена из-за ошибки" in d.get("title", "") and "cannot read /home/<user>/x" in d["text"], d)
    hub("report", "--send")
    ok("is reported once too", not told())

    # ── a day ──
    hub("set", "daily", "yes")
    hub("report", "--send")
    (d,) = told() or [{}]
    data = json.loads(d.get("text", "{}"))
    ok("what the programs say goes out once a day", data.get("fan-pilot", {}).get("fans") == [{"rpm": 2900}] and not d["open"], d)
    ok("without names and addresses", data["fan-pilot"]["note"] == "from <user> at <ip>", data)
    ok("a program that cannot say anything is left out", "battery-workout" not in data)
    hub("report", "--send")
    later(daily=time.time() - 86400)
    hub("report", "--send")
    ok("and again the next day", len(told()) == 1)

    # ── when the server is not there ──
    failure("fan-pilot", "one")
    hub("report", "--send", to="http://127.0.0.1:1/")
    ok("without a network a report waits", len(files("outbox")) == 1 and not told())
    ok("the page says so", "Ожидают отправки: 1\nПоследняя ошибка: нет связи с сервером" in hub("report").stdout)
    old, asked = server(400, dict(ok=False, error="schema: поддерживается только 1"))
    hub("report", "--send", to=old)
    ok("and with a server that does not know it yet", len(files("outbox")) == 1 and len(asked) == 1, asked)
    ok("the page says so", "Ожидают отправки: 1" in hub("report").stdout and "сервер пока не принимает" in hub("report").stdout)
    hub("report", "--send", to=old)
    ok("such a server is left alone for a while", len(asked) == 1)
    later(wait=0)
    hub("report", "--send")
    ok("then it goes out", len(told()) == 1 and not files("outbox"))
    failure("fan-pilot", "two")
    no, _ = server(400, dict(ok=False, error="log: нужна строка"))
    hub("report", "--send", to=no)
    ok("one the server does not want is laid aside", not files("outbox") and len(files("refused")) == 1)
    failure("fan-pilot", "three")
    hub("report", "--send", to="http://127.0.0.1:1/")
    hub("set", "errors", "no")
    ok("without the permission it does not wait any longer", not files("outbox"))

    # ── the tables of the firmware ──
    sys.path.insert(0, ROOT + "/lib")
    os.environ |= dict(HOME=HOME, PURPLE_PALM_LOCAL=LOCAL, PURPLE_PALM_SYS=SYS, PATH=f"{BIN}:{os.environ['PATH']}")
    import report

    report.tables()
    report.tables()
    hub("report", "--send")
    got = told()
    ok("the tables go out once", len(got) == 1 and " · таблицы ACPI · " in got[0]["title"], got)
    with tarfile.open(fileobj=io.BytesIO(base64.b64decode(got[0]["text"]))) as f:
        ok("without the key of Windows", f.getnames() == ["DSDT", "SSDT1"] and f.extractfile("DSDT").read() == b"DSDT" * 50, f.getnames())

    # ── Arch Update ──
    mine = report.machine()
    report.allow("updates", True)
    report.introduce()
    with open(ARCH) as f:
        d = json.load(f)
    ok("Arch Update learns the ID and the answer", (d["report_id"], d["reports"]) == (mine, True), d)
    os.remove(ARCH)
    report.allow("updates", False)
    report.introduce()
    with open(ARCH) as f:
        d = json.load(f)
    ok("after a no only the answer", d["reports"] is False and "report_id" not in d, d)
    put(ARCH, json.dumps(dict(report_id="12345678", reports=False)))
    report.introduce()
    ok("but its own answer stays", json.load(open(ARCH)) == dict(report_id="12345678", reports=False))
    ok("and its ID is that of the laptop", report.machine() == "12345678")


if __name__ == "__main__":
    began, news = time.time(), []
    relay = subprocess.Popen(["node", ROOT + "/tests/relay.mjs"], stdout=subprocess.PIPE, text=True)
    port = int(relay.stdout.readline())
    threading.Thread(target=lambda: news.extend(map(json.loads, relay.stdout)), daemon=True).start()
    try:
        main()
    finally:
        relay.kill()
        shutil.rmtree(T, ignore_errors=True)
    print(f"{'не прошло: ' + str(bad) if bad else 'всё прошло'}, {time.time() - began:.1f} с")
    sys.exit(bool(bad))
