"""A command in a terminal of its own, drawn as a part of the window. It goes on when the window is closed or hidden."""

import copy, fcntl, json, os, pty, signal, struct, sys, termios, time
import pyte
from PyQt6.QtCore import QSocketNotifier, QTimer
from draw import *

BASIC = dict(
    black=TRACK, red=BAD, green=GOOD, brown=WARN, blue=rgb("#4f7bff"), magenta=rgb("#d65cff"), cyan=rgb("#00d2ff"), white=TEXT,
    brightblack=MUTED, brightred=BAD, brightgreen=GOOD, brightbrown=WARN, brightblue=rgb("#6f95ff"), brightmagenta=PINK,
    brightcyan=rgb("#00f5c4"), brightwhite=WHITE,
)  # fmt: skip
KEYS = dict(
    enter=b"\r", backspace=b"\x7f", tab=b"\t", backtab=b"\x1b[Z", esc=b"\x1b", space=b" ", delete=b"\x1b[3~", insert=b"\x1b[2~",
    pgup=b"\x1b[5~", pgdn=b"\x1b[6~", home=b"\x1b[H", end=b"\x1b[F",
)  # fmt: skip
ARROWS = dict(up=b"A", down=b"B", right=b"C", left=b"D")


class Screen(pyte.HistoryScreen):
    """A terminal that answers what a program asks it, and has a second page for those that fill all of it."""

    answer = staticmethod(lambda data: None)
    PAGE = {47, 1047, 1049}
    first = None  # the first page, while the second is shown

    def write_process_input(self, data):
        self.answer(data.encode())

    def set_mode(self, *modes, **k):
        super().set_mode(*modes, **k)
        if k.get("private") and self.PAGE & set(modes) and not self.first:
            self.first = {y: dict(row) for y, row in self.buffer.items()}, self.cursor.x, self.cursor.y
            self.erase_in_display(2)

    def reset_mode(self, *modes, **k):
        super().reset_mode(*modes, **k)
        if k.get("private") and self.PAGE & set(modes) and self.first:
            (rows, x, y), self.first = self.first, None
            self.erase_in_display(2)
            for i, row in rows.items():
                self.buffer[i].update(row)
            self.cursor.x, self.cursor.y = min(x, self.columns - 1), min(y, self.lines - 1)
            self.cursor.attrs = self.default_char

    def save_cursor(self):
        """There is one place for it, as in a real terminal: whoever comes back twice comes back to the same spot."""
        self.savepoints.clear()
        super().save_cursor()

    def restore_cursor(self):
        saved = self.savepoints[-1:]
        super().restore_cursor()
        self.savepoints += [s._replace(cursor=copy.copy(self.cursor)) for s in saved]


class Console:
    done = staticmethod(lambda: None)  # called when the command has ended

    def __init__(self, argv, w, h, env=()):
        self.w, self.h = w, h
        self.screen = Screen(w, h, history=3000, ratio=0.5)
        self.stream = pyte.ByteStream(self.screen)
        self.began, self.ended, self.code = time.time(), 0, None
        self.back = 0  # how many lines above the end the view is
        self.colors = {}
        self.pid, self.fd = pty.fork()
        if not self.pid:
            for s in signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGPIPE:
                signal.signal(s, signal.SIG_DFL)
            try:
                os.execvpe(argv[0], argv, dict(os.environ, TERM="xterm-256color", COLORTERM="truecolor", **dict(env)))
            finally:
                os._exit(127)
        os.set_blocking(self.fd, False)
        self.screen.answer = self.send
        self.size(w, h)
        self.watch = QSocketNotifier(self.fd, QSocketNotifier.Type.Read)
        self.watch.activated.connect(self.read)
        self.timer = QTimer()  # somebody left behind may still hold the terminal when the command has ended
        self.timer.timeout.connect(self.ask)
        self.timer.start(150)

    def size(self, w, h):
        self.w, self.h = w, h
        if self.code is None:
            fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", h, w, 0, 0))
        if (self.screen.columns, self.screen.lines) != (w, h):
            self.screen.resize(h, w)

    def read(self, *_):
        try:
            data = os.read(self.fd, 65536)
        except BlockingIOError:
            return False
        except OSError:  # the other end is closed: everybody who had this terminal has gone
            data = b""
        if data:
            self.stream.feed(data)
        else:
            self.watch.setEnabled(False)
        return bool(data)

    def ask(self):
        """Has the command ended?"""
        pid, how = os.waitpid(self.pid, os.WNOHANG)
        if pid:
            while self.read():
                pass
            self.timer.stop()
            self.watch.setEnabled(False)
            os.close(self.fd)
            self.code, self.ended = os.waitstatus_to_exitcode(how), time.time()
            self.done()

    # ── what is typed ──
    def send(self, data):
        if self.code is None:
            try:
                os.write(self.fd, data)
            except OSError:
                pass

    def key(self, k):
        self.back = 0
        if k in ARROWS:
            self.send((b"\x1bO" if 1 << 5 in self.screen.mode else b"\x1b[") + ARROWS[k])
        elif k in KEYS:
            self.send(KEYS[k])
        elif k.startswith("ctrl-") and len(k) == 6:
            self.send(bytes([ord(k[5]) & 31]))
        elif len(k) == 1:
            self.send(k.encode())

    def paste(self, text):
        data = text.replace("\r\n", "\r").replace("\n", "\r").encode()
        self.send(b"\x1b[200~" + data + b"\x1b[201~" if 2004 << 5 in self.screen.mode else data)

    @property
    def secret(self):
        """Is it waiting for a password? Then nothing that is typed is shown."""
        if self.code is not None:
            return False
        try:
            mode = termios.tcgetattr(self.fd)[3]
        except termios.error:
            return False
        return bool(mode & termios.ICANON) and not mode & termios.ECHO

    def stop(self):
        """Ctrl+C for everybody in that terminal."""
        self.send(b"\x03")

    # ── what is seen ──
    @property
    def full(self):
        """Has the program taken the whole terminal for itself?"""
        return self.screen.first is not None

    def scroll(self, n):
        self.back = max(0, min(len(self.screen.history.top), self.back + n))

    def color(self, name, usual, bold=False):
        if name == "default":
            return usual
        k = name, bold
        if k not in self.colors:
            if name in BASIC:
                self.colors[k] = BASIC["bright" + name if bold and "bright" + name in BASIC else name]
            else:
                try:
                    self.colors[k] = rgb("#" + name)
                except ValueError:
                    self.colors[k] = usual
        return self.colors[k]

    def text(self):
        """All of it as plain text."""
        rows = [*self.screen.history.top, *(self.screen.buffer[y] for y in range(self.screen.lines))]
        lines = ["".join(row[x].data for x in range(self.screen.columns)).rstrip() for row in rows]
        return "\n".join(lines).strip() + "\n"

    def draw(self, c, x, y, bg=BG):
        s = self.screen
        top = list(s.history.top)[len(s.history.top) - self.back :] if self.back else []
        rows = top[: self.h] + [s.buffer[j] for j in range(max(0, self.h - len(top)))]
        for j, row in enumerate(rows):
            if not 0 <= y + j < c.h:
                continue
            for i in range(self.w):
                q = row[i]
                if q.data == " " and q.bg == "default" and not q.reverse:
                    continue
                fg, under = self.color(q.fg, TEXT, q.bold), self.color(q.bg, bg)
                if q.reverse:
                    fg, under = under, fg
                c.put(x + i, y + j, q.data or " ", fg, under, q.bold)
        if self.code is None and not self.back and not s.cursor.hidden and s.cursor.y < self.h:
            cx = min(s.cursor.x, self.w - 1)
            c.put(x + cx, y + s.cursor.y, s.buffer[s.cursor.y][cx].data or " ", BG, TEXT)


class Job:
    """What the hub does with the programs right now: its own command in a console, and how far that is."""

    def __init__(self, title, args, names, w, h):
        self.title, self.args, self.names = title, args, names
        self.path = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", f"purple-palm-hub-{os.getpid()}.events")
        open(self.path, "w").close()
        self.events, self.read = [], 0
        tool = os.path.join(os.path.dirname(os.path.realpath(__file__)), "../bin/purple-palm-hub")
        tool = tool if os.path.exists(tool) else os.path.join(os.path.dirname(os.path.realpath(__file__)), "purple-palm-hub")
        self.console = Console([sys.executable, tool, *args], w, h, dict(PURPLE_PALM_EVENTS=self.path))

    def news(self):
        """Reads what the command has said about its progress; returns the last of it."""
        try:
            with open(self.path) as f:
                f.seek(self.read)
                for line in f:
                    if line.endswith("\n"):
                        self.events.append(json.loads(line))
                        self.read += len(line.encode())
        except OSError:
            pass
        return self.events[-1] if self.events else {}

    @property
    def code(self):
        return self.console.code
