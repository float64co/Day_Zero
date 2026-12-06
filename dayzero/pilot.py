"""Autoplay: the bot plays through the real menus, one keypress at a time.

Screens publish what they are showing with term.watch(). AutoScreen stands in
for the curses window and answers getch() with whatever the Pilot would press.
"""

import curses
import time

from . import bot
from . import data as D
from .screens import DECK_SCREENS
from .term import BACK, ENTER, ESC, color, put

SPEEDS = (0.8, 0.4, 0.18, 0.07, 0.02, 0.0)     # seconds per keypress


class Stop(Exception):
    """Ends autoplay from anywhere inside the menus."""


def route(screen):
    """(screen, row) steps from headquarters to `screen`."""
    if screen == "deck":
        return [("hq", "deck")]
    if screen.startswith("robot:"):
        return [("hq", "deck"), ("deck", "robots"), ("robots", screen)]
    if screen in DECK_SCREENS:
        return [("hq", "deck"), ("deck", screen)]
    return [("hq", screen)]


class Task:
    """One bot action, expressed as menus to walk and a key to press at the end."""

    def __init__(self, path, press=ENTER[0], text=None, note=""):
        self.path = path
        self.press = press
        self.text = text          # typed into the prompt that follows, if any
        self.note = note
        self.typing = False


def task_for(action):
    verb, *args = action
    if verb == "travel":
        return Task([("hq", "map"), ("map", args[0])], note=f"head to {D.DISTRICT[args[0]].name}")
    if verb == "sleep":
        return Task([("hq", "sleep")], note="sleep")
    if verb == "explore":
        return Task([("hq", "explore")], note="explore")
    if verb == "hack":
        return Task([("hq", "scan"), ("scan", f"t:{args[0]}")], note=f"hack {D.TARGET[args[0]].name}")
    if verb == "act":
        screen, key, press, amount = args
        return Task(route(screen) + [(screen, key)], ENTER[0] if press == "\n" else ord(press),
                    "" if amount is None else str(int(amount)), f"{screen}: {key}")
    raise ValueError(f"unknown action {action!r}")


class Pilot:
    def __init__(self, game):
        self.g = game
        self.plan = bot.plan(game)
        self.task = None

    def key(self, kind, info):
        """The next key to press, given what is on screen."""
        task = self.task
        if task and task.typing:
            if kind == "prompt":
                typed = len(info["buf"])
                if typed < len(task.text):
                    return ord(task.text[typed])
                self.task = None
                return ENTER[0]
            self.task = None          # no prompt was needed after all
        if kind == "cinematic":
            return ENTER[0]
        if kind == "popup":
            return self.walk(info["sel"], bot.choose(self.g, info["tag"], info["count"]), ENTER[0])
        if kind == "prompt":
            return ESC                # not one of ours
        if kind == "menu" and info["screen"] in ("intrusion", "payload"):
            decide = bot.hack_move if info["screen"] == "intrusion" else bot.payload_choice
            return self.pick(info, decide(self.g, info["run"]), ENTER[0])
        if self.task is None:
            action = next(self.plan, None)
            if action is None:
                raise Stop
            self.task = task_for(action)
        return self.navigate(kind, info)

    def navigate(self, kind, info):
        task = self.task
        here = "map" if kind == "map" else info["screen"]
        screens = [s for s, _ in task.path]
        if here not in screens:
            return ESC
        i = screens.index(here)
        wanted = task.path[i][1]
        final = i == len(task.path) - 1
        if here == "map":
            target = [d.key for d in D.DISTRICTS].index(wanted)
            if info["sel"] != target:
                return ord(str(target + 1))
            self.task = None
            return ENTER[0]
        if not final:
            return self.pick(info, wanted, ENTER[0])
        key = self.pick(info, wanted, task.press)
        if key == task.press and info["rows"][info["sel"]].value_key == wanted:
            if task.text is None:
                self.task = None
            else:
                task.typing = True
        return key

    def pick(self, info, wanted, press):
        """Walk the cursor to the row with this key, then press."""
        target = next((i for i, row in enumerate(info["rows"]) if row.value_key == wanted), None)
        if target is None:
            where = info["screen"]
            raise Stop(f"autoplay lost its way: no {wanted!r} on {where}")
        return self.walk(info["sel"], target, press)

    @staticmethod
    def walk(sel, target, press):
        if sel == target:
            return press
        return curses.KEY_DOWN if target > sel else curses.KEY_UP


class AutoScreen:
    """A curses window whose keyboard is the Pilot. The human controls speed."""

    def __init__(self, scr, pilot):
        self.real = scr
        self.pilot = pilot
        self.context = (None, {})
        self.speed = 2
        self.paused = False
        self.delay_ms = -1
        self.ready_since = None

    def __getattr__(self, name):
        return getattr(self.real, name)

    def timeout(self, ms):
        self.delay_ms = ms

    def banner(self):
        h, w = self.real.getmaxyx()
        state = "PAUSED" if self.paused else f"speed {self.speed + 1}/{len(SPEEDS)}"
        note = self.pilot.task.note if self.pilot.task else ""
        text = f" AUTOPLAY {state} | Space pause  +/- speed  q stop | {note}"
        put(self.real, h - 1, 0, text.ljust(w), color(231, 7, bg=(90, 5)) | curses.A_BOLD)
        self.real.refresh()

    def listen(self, ms):
        """Wait up to ms for the human; returns True if the window was resized."""
        self.real.timeout(ms)
        k = self.real.getch()
        if k in (ord("q"), *BACK):
            raise Stop
        if k == ord(" "):
            self.paused = not self.paused
        elif k in (ord("+"), ord("=")):
            self.speed = min(len(SPEEDS) - 1, self.speed + 1)
        elif k in (ord("-"), ord("_")):
            self.speed = max(0, self.speed - 1)
        return k == curses.KEY_RESIZE

    def getch(self):
        h, w = self.real.getmaxyx()
        if h < 24 or w < 80:
            self.listen(200)
            return curses.KEY_RESIZE
        kind, info = self.context
        self.banner()
        if self.delay_ms >= 0:                       # an animation is polling us
            self.listen(self.delay_ms)
            if kind != "cinematic" or not info["ready"] or self.paused:
                self.ready_since = None
                return -1
            self.ready_since = self.ready_since or time.monotonic()
            if time.monotonic() - self.ready_since < 4:
                return -1
            self.ready_since = None
            return self.pilot.key(kind, info)
        # linger on messages and intrusions so they can be read
        if kind == "popup":
            reading = 7 if info["count"] == 1 else 5
        elif kind == "menu" and info["screen"] in ("intrusion", "payload"):
            reading = 3
        else:
            reading = 1
        start = time.monotonic()
        while True:
            left = start + SPEEDS[self.speed] * reading - time.monotonic()
            if self.listen(max(0, min(30, int(left * 1000)))):
                return curses.KEY_RESIZE
            self.banner()
            if not self.paused and time.monotonic() >= start + SPEEDS[self.speed] * reading:
                return self.pilot.key(kind, info)
