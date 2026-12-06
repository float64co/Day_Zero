"""Tiny curses helpers: colors, clipped drawing, popups and prompts."""

import curses
import textwrap

ENTER = (10, 13, curses.KEY_ENTER)
ESC = 27
BACKSPACE = (curses.KEY_BACKSPACE, 127, 8)
BACK = (ESC, *BACKSPACE)      # keys that back out of a screen

_pairs = {}


def init_colors():
    _pairs.clear()
    if curses.has_colors():
        curses.start_color()
        try:
            curses.use_default_colors()
        except curses.error:
            pass


def color(c256, c8=7, bg=None):
    """Attribute for a foreground color, given as (256-color, 8-color fallback)."""
    if not curses.has_colors():
        return 0
    rich = curses.COLORS >= 256
    fg = c256 if rich else c8
    back = -1 if bg is None else bg[0 if rich else 1]
    if (fg, back) not in _pairs:
        n = len(_pairs) + 1
        if n >= min(curses.COLOR_PAIRS, 256):
            return 0
        curses.init_pair(n, fg, back)
        _pairs[(fg, back)] = n
    return curses.color_pair(_pairs[(fg, back)])


def gold():
    return color(220, 3)


def green():
    return color(82, 2)


def red():
    return color(196, 1)


def cyan():
    return color(51, 6)


def pink():
    return color(201, 5)


def violet():
    return color(135, 5)


def grey():
    return color(245, 7)


def watch(scr, kind, **info):
    """Tell an autoplay screen what is about to wait for a key."""
    if "context" in getattr(scr, "__dict__", {}):
        scr.context = (kind, info)


def put(scr, y, x, text, attr=0):
    """addstr that clips instead of raising."""
    h, w = scr.getmaxyx()
    if y < 0 or y >= h or x >= w:
        return
    if x < 0:
        text, x = text[-x:], 0
    text = text[: w - x]
    if not text:
        return
    try:
        scr.addstr(y, x, text, attr)
    except curses.error:
        pass          # writing the bottom-right cell always "fails"


def put_center(scr, y, text, attr=0):
    put(scr, y, max(0, (scr.getmaxyx()[1] - len(text)) // 2), text, attr)


def wrap(text, width):
    lines = []
    for para in text.split("\n"):
        lines += textwrap.wrap(para, width) or [""]
    return lines


def box(scr, y, x, h, w, title="", attr=0):
    put(scr, y, x, "╔" + "═" * (w - 2) + "╗", attr)
    for i in range(1, h - 1):
        put(scr, y + i, x, "║" + " " * (w - 2), attr)
        put(scr, y + i, x + w - 1, "║", attr)
    put(scr, y + h - 1, x, "╚" + "═" * (w - 2) + "╝", attr)
    if title:
        t = f"╡ {title} ╞"
        put(scr, y, x + max(1, (w - len(t)) // 2), t, attr | curses.A_BOLD)


def popup(scr, title, text, choices=("OK",), attr=None, cancel=None, background=None, tag=""):
    """Modal dialog. Returns the chosen index, or `cancel` on Esc/q if allowed."""
    attr = cyan() if attr is None else attr
    sel = scroll = 0
    curses.flushinp()
    while True:
        h, w = scr.getmaxyx()
        if background:
            background()
        bw = min(70, w - 2)
        lines = wrap(text, bw - 6)
        room = max(1, h - len(choices) - 6)
        shown = min(len(lines), room)
        bh = shown + len(choices) + 5
        y, x = max(0, (h - bh) // 2), max(0, (w - bw) // 2)
        box(scr, y, x, bh, bw, title, attr)
        scroll = max(0, min(scroll, len(lines) - shown))
        for i, line in enumerate(lines[scroll: scroll + shown]):
            put(scr, y + 2 + i, x + 3, line)
        if len(lines) > shown:
            put(scr, y + 1, x + bw - 16, " PgUp/PgDn ", grey())
        for i, label in enumerate(choices):
            mark = "▶" if i == sel else " "
            row = f" {mark} {i + 1}. {label} " if len(choices) > 1 else f" [ {label} ] "
            put(scr, y + 3 + shown + i, x + 3, row[: bw - 6], curses.A_REVERSE if i == sel else 0)
        scr.refresh()
        watch(scr, "popup", title=title, count=len(choices), sel=sel, tag=tag)
        key = scr.getch()
        if key in (curses.KEY_UP, ord("k")):
            sel = (sel - 1) % len(choices)
            if len(choices) == 1:
                scroll -= 1
        elif key in (curses.KEY_DOWN, ord("j"), 9):
            sel = (sel + 1) % len(choices)
            if len(choices) == 1:
                scroll += 1
        elif key == curses.KEY_PPAGE:
            scroll -= shown
        elif key == curses.KEY_NPAGE:
            scroll += shown
        elif key in ENTER or (key == ord(" ") and len(choices) == 1):
            return sel
        elif 0 <= key - ord("1") < len(choices) and len(choices) > 1:
            sel = key - ord("1")      # highlight first; Enter confirms
        elif key in (*BACK, ord("q")) and cancel is not None:
            return cancel


def confirm(scr, title, text, background=None):
    return popup(scr, title, text, ("No", "Yes"), cancel=0, background=background, tag="confirm") == 1


def parse_amount(s, maximum):
    """'' or 'max' -> maximum; accepts 500, 2k, 1.5m, 3b, 1t and 50%."""
    s = s.strip().lower().replace(",", "").replace("¢", "").replace("$", "")
    if s in ("", "a", "all", "max"):
        return maximum
    mult = 1
    try:
        if s.endswith("%"):
            return int(maximum * float(s[:-1]) / 100)
        if s[-1] in "kmbt":
            mult = {"k": 10**3, "m": 10**6, "b": 10**9, "t": 10**12}[s[-1]]
            s = s[:-1]
        if mult == 1 and "." not in s:
            return int(s)
        return int(float(s) * mult)
    except (ValueError, OverflowError):
        return None


def prompt(scr, title, text, width=24, background=None):
    """One-line text input. Returns None if cancelled."""
    buf = ""
    curses.flushinp()
    while True:
        h, w = scr.getmaxyx()
        if background:
            background()
        bw = min(64, w - 2)
        lines = wrap(text, bw - 6)
        bh = len(lines) + 6
        y, x = max(0, (h - bh) // 2), max(0, (w - bw) // 2)
        box(scr, y, x, bh, bw, title, pink())
        for i, line in enumerate(lines):
            put(scr, y + 2 + i, x + 3, line)
        put(scr, y + 3 + len(lines), x + 3, "> " + (buf + "_").ljust(width), curses.A_BOLD)
        put(scr, y + bh - 1, x + 3, " Enter=ok  Esc/Bksp=cancel ", grey())
        scr.refresh()
        watch(scr, "prompt", title=title, buf=buf)
        key = scr.getch()
        if key in ENTER:
            return buf
        # Backspace edits the text; with nothing left to erase it backs out like Esc
        if key == ESC or (key in BACKSPACE and not buf):
            return None
        if key in BACKSPACE:
            buf = buf[:-1]
        elif 32 <= key < 127 and len(buf) < width - 1:
            buf += chr(key)


def ask_amount(scr, title, text, maximum, background=None):
    answer = prompt(scr, title, f"{text}\nBlank = max. Also: 250, 2k, 1.5m, 50%", background=background)
    if answer is None:
        return None
    n = parse_amount(answer, maximum)
    return n if n and n > 0 else None
