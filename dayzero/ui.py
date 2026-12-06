"""Game screens and menus."""

import curses
import math
import os

from . import art, hack, pilot, screens
from . import data as D
from .base import money, qty
from .engine import Game
from .term import (BACK, ENTER, ask_amount, box, color, confirm, cyan, gold, green, grey,
                   init_colors, pink, popup, prompt, put, put_center, red, violet, watch, wrap)

SAVE_PATH = os.environ.get("DAYZERO_SAVE", os.path.expanduser("~/.day_zero_save.json"))
LIST_KEYS = "bxsm"

HELP = "\n".join([
    "You are a broke runner in an open city. Go anywhere, do anything.",
    "",
    "TIME: each day has 16 hours. Travel, hacking, hunting, gigs and exploring cost hours. Sleep ends the day: compute, agents, robots, ventures and bills all run overnight.",
    "",
    "MONEY: crime pays HOT crypto. Rent, API tokens, coins and ventures need CLEAN creds. Wash hot money at Crane 9 (Docks), the Black Bazaar (Undercity), or buy shells in the Spire.",
    "",
    "HACKING: go to a district and Scan local networks. Get through every layer before the trace hits 100%. Recon first, burn 0-days, deploy LLM agents. At the vault pick your payload: drain, exfiltrate, ransom or backdoor.",
    "",
    "0-DAYS: find them by fuzzing (Cyberdeck > Compute), bounty hunting or exploring. Use them, sell them (hot), report them (clean), or publish them (rep).",
    "",
    "LLMS: local models turn compute into tokens; API models cost clean creds. Tokens power intrusions, hunts and your overnight agent swarm. Cheap models hallucinate.",
    "",
    "PEOPLE: talk to anyone marked (!). The job board always has work. Something in the Undercity is waiting for you to get good.",
    "",
    "STAY ALIVE: heat brings raids. Black ICE burns. Chrome eats your humanity. Sleeping at home in Gutterside clears the most strain.",
    "",
    "The game autosaves each night and on quit. Death is permanent.",
])

ENDINGS = {
    "zero": ("BROKEN", "DAY ZERO: EVERY DEBT IS GONE", art.ICE, "0", [
        "At 04:04 the Ledger forgot. Mortgages. Medical bills. Sable's tab.",
        "The sprawl wakes up owing nothing to anyone.",
        "Nobody knows your name. Everybody owes you."]),
    "crown": ("CROWN", "DAY ZERO: YOU OWN THE LEDGER", art.GOLD, "¢", [
        "A trillion creds, give or take the rounding.",
        "Nothing changes in the sprawl except who it pays.",
        "The throne is very cold."]),
    "ascend": ("EYE", "DAY ZERO: ASCENSION", art.NEON, "01", [
        "KESTREL holds the door. You step through without your body.",
        "Every camera is an eye. Every wire is a nerve.",
        "Somewhere, a kid with a cracked deck feels watched."]),
    "retire": ("ISLAND", "RETIRED", art.GOLD, "~", [
        "A beach with no signal. You check for it only twice an hour.",
        "You got out. Almost nobody gets out."]),
}


class Row:
    def __init__(self, label, value=None, enabled=True, detail="", attr=0):
        self.label = label
        self.value = value
        self.enabled = enabled
        self.detail = detail
        self.attr = attr

    @property
    def value_key(self):
        """Stable name of this row (a string, or the option's key)."""
        return getattr(self.value, "key", self.value)


def tone_attr(tone):
    return {"good": green(), "bad": red(), "story": violet(), "hot": gold()}.get(tone, 0)


class UI:
    def __init__(self, scr, secret=False):
        self.scr = scr
        self.secret = secret     # unlocks autoplay
        self.ghost = False       # a game that must never touch the save file
        self.g = None
        self.log = []
        self.fresh = 0           # log lines belonging to the newest message
        self.redraw = None       # repaints whatever is behind a popup

    # ------------------------------------------------------------------ chrome
    def say(self, text):
        if not text:
            return
        lines = wrap(f"d{self.g.day} {text}" if self.g else text, 77)
        lines = [x for x in lines if x]
        self.fresh = len(lines)
        self.log = (self.log + lines)[-40:]

    def fit(self):
        """Block until the terminal is big enough."""
        while True:
            h, w = self.scr.getmaxyx()
            if h >= 24 and w >= 80:
                return h, w
            self.scr.erase()
            put(self.scr, 0, 0, f"Terminal is {w}x{h}; DAY ZERO needs 80x24.")
            put(self.scr, 1, 0, "Resize it (Ctrl-C quits).")
            self.scr.refresh()
            self.scr.getch()

    def bar(self, y, x, label, value, width, attr):
        filled = int(round(max(0, min(100, value)) / 100 * width))
        put(self.scr, y, x, label)
        put(self.scr, y, x + len(label), "█" * filled, attr)
        put(self.scr, y, x + len(label) + filled, "░" * (width - filled), grey())
        put(self.scr, y, x + len(label) + width + 1, f"{int(value):3d}")

    def frame(self, title, keys, panel=None):
        """Draw header, log and footer. Returns (first row, last row) of the content area."""
        h, w = self.fit()
        s, g = self.scr, self.g
        s.erase()
        head = f" DAY ZERO ▌ Day {g.day} ▌ {g.place.name} ▌ {g.name} the {g.rank_name}"
        put(s, 0, 0, head.ljust(w), color(231, 7, bg=(28, 2)) | curses.A_BOLD)
        x = 1
        for label, value, attr in (("Clean ", money(g.cred), cyan()), ("Hot ", money(g.hot), pink()),
                                   ("Coin ", money(g.coin_value()), gold()),
                                   ("Net ", money(g.net_worth()), green())):
            put(s, 1, x, label)
            put(s, 1, x + len(label), value, attr | curses.A_BOLD)
            x += len(label) + len(value) + 2
        if g.debt:
            put(s, 1, max(x, 62), f"Debt {money(g.debt)}", red() | curses.A_BOLD)
        self.bar(2, 1, "Health ", g.hp, 12, green() if g.hp > 40 else red())
        self.bar(2, 28, "Strain ", g.strain, 12, green() if g.strain < 50 else gold() if g.strain < 75 else red())
        self.bar(2, 55, "Heat ", g.heat, 12, green() if g.heat < 30 else gold() if g.heat < 55 else red())
        put(s, 3, 1, "Hours ")
        put(s, 3, 7, ("■" * g.hours)[:23], gold())
        put(s, 3, 7 + min(23, g.hours), "·" * max(0, min(23, g.max_hours) - g.hours), grey())
        put(s, 3, 31, f"Humanity {g.humanity}", red() if g.humanity < 30 else 0)
        model = f"{D.MODEL[g.model].name} {qty(g.tokens[g.model])}k"
        put(s, 3, 47, f"LLM {model}"[: w - 48], violet())
        put(s, 4, 0, "─" * w, color(40, 2))
        put(s, 4, 3, f"┤ {title} ├", color(40, 2) | curses.A_BOLD)
        put(s, h - 5, 0, "─" * w, grey())
        if panel is None:
            lines, fresh = self.log[-3:], self.fresh
        else:
            newest = wrap(panel[-1], 77) if panel else []
            lines = [x for text in panel[-3:] for x in wrap(text, 77)][-3:]
            fresh = len(newest)
        for i, line in enumerate(lines):
            put(s, h - 4 + i, 1, line[: w - 2], 0 if i >= len(lines) - fresh else grey())
        put(s, h - 1, 0, f" {keys}".ljust(w), curses.A_REVERSE)
        return 5, h - 6

    def background(self):
        if self.redraw:
            self.redraw()
        elif self.g:
            self.frame("DAY ZERO", "")

    def popup(self, title, text, choices=("OK",), **kw):
        kw.setdefault("background", self.background)
        return popup(self.scr, title, text, choices, **kw)

    def confirm(self, title, text):
        return confirm(self.scr, title, text, background=self.background)

    def notice(self, result):
        ok, text = result
        self.say(text)
        if not ok:
            curses.beep()
            self.popup("NOPE", text, attr=red(), cancel=0, tag="nope")
        elif "\n" in text or len(text) > 150:
            self.popup("", text, cancel=0)

    def menu(self, title, build, screen, keys="↑↓ move  Enter select  Esc/Bksp back", sel=0, extra="",
             header=None, width=78, aside=None, panel=None, info=None):
        """Run a list menu. `build()` returns (rows, intro lines).

        Returns (key pressed, row, index); row is None when backing out.
        """
        top = room = 0
        rows = []

        def draw():
            nonlocal rows, sel, top, room
            rows, intro = build()
            sel = max(0, min(sel, len(rows) - 1))
            y0, y1 = self.frame(title, keys, panel() if panel else None)
            y = y0
            if header:
                y += header(y)
            for line in intro:
                put(self.scr, y, 2, line[:77], cyan())
                y += 1
            current = rows[max(0, min(sel, len(rows) - 1))] if rows else None
            detail = wrap(current.detail, 77)[:2] if current and current.detail else []
            bottom = y1 - max(0, len(detail) - 1)
            room = max(1, bottom - y)      # keep the last line(s) for details
            if sel < top:
                top = sel
            if sel >= top + room:
                top = sel - room + 1
            top = max(0, min(top, len(rows) - room))
            for i, row in enumerate(rows[top: top + room]):
                n = top + i
                attr = row.attr if row.enabled else grey() | curses.A_DIM
                if n == sel:
                    attr |= curses.A_REVERSE
                put(self.scr, y + i, 1, f" {'▶' if n == sel else ' '} {row.label}".ljust(width)[:width], attr)
            if top > 0:
                put(self.scr, y, width + 1, "↑", gold())
            if top + room < len(rows):
                put(self.scr, y + room - 1, width + 1, "↓", gold())
            if aside:
                aside(y0 + len(intro))
            for i, line in enumerate(detail):
                put(self.scr, bottom + i, 2, line, gold())

        while True:
            self.redraw = draw
            draw()
            self.scr.refresh()
            watch(self.scr, "menu", screen=screen, rows=rows, sel=sel, **(info or {}))
            k = self.scr.getch()
            if k in (curses.KEY_UP, ord("k")):
                sel = (sel - 1) % len(rows)
            elif k in (curses.KEY_DOWN, ord("j")):
                sel = (sel + 1) % len(rows)
            elif k == curses.KEY_PPAGE:
                sel -= room
            elif k == curses.KEY_NPAGE:
                sel += room
            elif k in (*BACK, ord("q"), curses.KEY_LEFT):
                return "back", None, sel
            elif k in ENTER or k == curses.KEY_RIGHT:
                return "\n", rows[sel], sel
            elif 0 < k < 256 and chr(k).lower() in extra:
                return chr(k).lower(), rows[sel], sel

    # ------------------------------------------------------------------ events
    def after(self):
        """Whatever the last action set in motion."""
        self.g.update_rank()
        self.handle(self.g.take_events())

    def handle(self, events):
        queue = list(events)
        while queue:
            e = queue.pop(0)
            if e.kind == "million":
                art.cinematic(self.scr, art.CHIP, "YOUR FIRST MILLION", [
                    f"Day {self.g.day}. From a coffin pod to seven figures.",
                    "The kind of people who notice have started noticing."], art.GOLD, rain="¢")
                continue
            if e.kind == "ending":
                self.ending(e.title)
                continue
            if self.g.dead:
                break
            attr = {"bad": red(), "good": green(), "report": cyan()}.get(e.kind, pink())
            i = self.popup(e.title, e.text, tuple(c[0] for c in e.choices), attr=attr,
                           cancel=0 if len(e.choices) == 1 else None, tag=e.tag)
            result = e.choices[i][1]()
            if result:
                self.say(result)
                self.popup(e.title, result, attr=attr, cancel=0)
            self.g.update_rank()
            queue += self.g.take_events()

    def ending(self, key):
        picture, headline, palette, rain, lines = ENDINGS[key]
        g = self.g
        art.cinematic(self.scr, getattr(art, picture), headline, lines + [
            "", f"{g.name} the {g.rank_name}, day {g.day}.",
            f"Net worth {money(g.net_worth())}   Intrusions {g.stats['hacks']}   Humanity {g.humanity}",
        ], palette, rain=rain)
        if not self.ghost:
            self.popup("THE SPRAWL REMAINS", "That's one ending. The city doesn't stop: keep playing as long "
                       "as you like.", cancel=0)

    # ------------------------------------------------------------ list screens
    def list_screen(self, screen):
        sel = 0
        while not self.g.dead:
            title, _, _, keys = screens.listing(self.g, screen)

            def build():
                _, intro, opts, _ = screens.listing(self.g, screen)
                return ([Row(o.label, o, o.enabled, o.detail, tone_attr(o.tone)) for o in opts], intro)

            press, row, sel = self.menu(title, build, screen, sel=sel, extra=LIST_KEYS,
                                        keys=keys or "↑↓ move  Enter select  Esc/Bksp back")
            if row is None:
                return
            self.choose(row.value, press)

    def choose(self, opt, press):
        if press == "\n" and opt.open == "vault":
            self.vault()
            return
        if press == "\n" and opt.open:
            self.list_screen(opt.open)
            return
        if press == "\n" and opt.target:
            self.intrude(opt.target)
            return
        action = opt.actions.get(press)
        if action is None:
            return
        if isinstance(action, screens.Ask):
            if action.maximum <= 0:
                self.notice((False, "Nothing to work with."))
            else:
                top = money(action.maximum) if action.is_money else qty(action.maximum) + "k"
                n = ask_amount(self.scr, action.title, f"{action.text} (Max {top})", int(action.maximum),
                               background=self.background)
                if n is not None:
                    self.notice(action.call(n))
        else:
            self.notice(action())
        self.after()

    # --------------------------------------------------------------- intrusion
    def intrude(self, key):
        g = self.g
        try:
            run = hack.Intrusion(g, key)
        except ValueError as e:
            self.notice((False, str(e)))
            return
        t = run.t

        def header(y):
            x = 2
            for i, node in enumerate(run.nodes):
                name = {"F": "FW", "A": "AUTH", "H": "HUMAN", "S": "SERVER", "I": "ICE", "V": "VAULT"}[node]
                done, here = i < run.i, i == run.i
                text = f"[{'✔' if done else '▶' if here else ' '}{name}]"
                attr = (green() if done else (red() if node == "I" else gold()) | curses.A_BOLD | curses.A_REVERSE
                        if here else red() if node == "I" else grey())
                put(self.scr, y, x, text, attr)
                x += len(text)
                if i + 1 < len(run.nodes):
                    put(self.scr, y, x, "══" if done else "──", green() if done else grey())
                    x += 2
            filled = int(min(100, run.trace) / 100 * 50)
            heat = green() if run.trace < 40 else gold() if run.trace < 70 else red() | curses.A_BOLD
            put(self.scr, y + 1, 2, "TRACE ")
            put(self.scr, y + 1, 8, "▓" * filled + "░" * (50 - filled), heat)
            put(self.scr, y + 1, 59, f"{int(min(100, run.trace)):3d}%  intel +{run.intel:.1f}", heat)
            put(self.scr, y + 2, 2, D.NODE_TEXT[run.node][:77],
                red() if run.node == "I" else cyan())
            return 3

        def build():
            rows = []
            for k, label, chance, ok, detail in run.options():
                shown = "" if chance is None else f"{chance:>5.0%}"
                attr = 0 if chance is None else green() if chance >= 0.7 else gold() if chance >= 0.4 else red()
                rows.append(Row(f"{label:<48}{shown}", k, ok, detail, attr))
            return rows, []

        sel = 0
        title = f"INTRUSION: {t.name}  (tier {t.tier})"
        while not run.over and not run.breached:
            _, row, sel = self.menu(title, build, "intrusion", sel=sel, header=header,
                                    panel=lambda: run.log, keys="↑↓ pick a move  Enter execute  Esc jack out",
                                    info={"run": run})
            if row is None:
                if self.confirm("JACK OUT", "Abort the run?"):
                    run.act("out")
                continue
            ok, text = run.act(row.value)
            if not ok:
                curses.beep()
                run.say(text)
        if run.breached and not run.over:
            self.say(run.log[-1])
            self.payload(run)
        else:
            self.say(run.log[-1])
            if run.trace >= 100 and not g.dead:
                self.popup("TRACED", run.log[-1], attr=red(), cancel=0)
        self.after()

    def payload(self, run):
        def build():
            return ([Row(label, k, ok, detail, gold() if "[CONTRACT]" in label else 0)
                     for k, label, ok, detail in run.payloads()],
                    ["You're in. Pick ONE payload before they notice."
                     if run.t.kind != "final" else "Every debt on Earth. Your cursor blinks."])

        sel = 0
        while not run.over:
            _, row, sel = self.menu(f"VAULT OPEN: {run.t.name}", build, "payload", sel=sel,
                                    keys="↑↓ move  Enter execute  Esc leave quietly", info={"run": run})
            if row is None:
                if self.confirm("LEAVE", "Walk out of an open vault empty-handed?"):
                    run.over = True
                continue
            ok, text = run.take(row.value)
            if ok:
                self.say(text)
                if run.t.kind != "final":
                    self.popup("PAYLOAD DELIVERED", text, attr=green(), cancel=0)
            else:
                self.notice((ok, text))

    # --------------------------------------------------------------------- map
    def city_map(self):
        g = self.g
        keys = [d.key for d in D.DISTRICTS]
        sel = keys.index(g.district)

        def marks(d):
            out = ""
            if d.key == g.district:
                out += "@"
            if any(g.npc_step(n) and g.need_met(g.npc_step(n)[0]) for v in d.venues for n in g.people(v)
                   if not (n == "kestrel" and not g.flags.get("signal"))):
                out += "!"
            if any(j["district"] == d.key for j in g.jobs):
                out += "$"
            if any(st["backdoor"] and D.TARGET[k].district == d.key for k, st in g.targets.items()):
                out += "⌂"
            return out

        def draw():
            d = D.DISTRICTS[sel]
            hours = "you are here" if d.key == g.district else f"{g.travel_hours(d.key)}h away"
            ok, why = g.can_enter(d.key)
            targets = [t for t in D.TARGETS if t.district == d.key]
            panel = [f"{d.name.upper()} ({hours}).  Police {'▮' * round(d.police * 2)}  "
                     f"Danger {'▮' * max(1, round(d.danger * 10))}",
                     d.blurb if ok else why,
                     ", ".join(D.VENUES[v][0] for v in d.venues)
                     + f"  · {len(targets)} networks"]
            self.frame("CITY MAP", "←↑↓→ / 1-8 pick   Enter travel   Esc/Bksp back", panel)
            put(self.scr, 5, 2, "@ you   ! someone wants you   $ job here   ⌂ your backdoor", grey())

            def centre(k):
                p = D.DISTRICT[k]
                return p.x + 5, 5 + p.y

            for a, b in D.ROADS:
                (x1, y1), (x2, y2) = centre(a), centre(b)
                steps = max(abs(x2 - x1), abs(y2 - y1), 1)
                for i in range(steps + 1):
                    put(self.scr, round(y1 + (y2 - y1) * i / steps), round(x1 + (x2 - x1) * i / steps),
                        "·", color(60, 4))
            for i, p in enumerate(D.DISTRICTS):
                label = f"[{i + 1} {p.short}]"
                attr = color(*art.VIGNETTE_COLOR[p.key]) | curses.A_BOLD
                if not g.can_enter(p.key)[0]:
                    attr = grey() | curses.A_DIM
                if i == sel:
                    attr |= curses.A_REVERSE
                put(self.scr, 5 + p.y, p.x, label, attr)
                m = marks(p)
                if m:
                    put(self.scr, 5 + p.y, p.x + len(label), m, gold() | curses.A_BOLD)

        def toward(dx, dy):
            here = D.DISTRICTS[sel]
            best = None
            for i, p in enumerate(D.DISTRICTS):
                ex, ey = p.x - here.x, (p.y - here.y) * 4
                ahead = ex * dx + ey * dy
                if i != sel and ahead > 0:
                    cost = ahead + 2.2 * abs(ex * dy + ey * dx)
                    if best is None or cost < best[0]:
                        best = (cost, i)
            return best[1] if best else sel

        arrows = {curses.KEY_LEFT: (-1, 0), curses.KEY_RIGHT: (1, 0), curses.KEY_UP: (0, -1),
                  curses.KEY_DOWN: (0, 1), ord("h"): (-1, 0), ord("l"): (1, 0), ord("k"): (0, -1),
                  ord("j"): (0, 1)}
        while not g.dead:
            self.redraw = draw
            draw()
            self.scr.refresh()
            watch(self.scr, "map", sel=sel)
            k = self.scr.getch()
            if k in arrows:
                sel = toward(*arrows[k])
            elif 0 <= k - ord("1") < len(keys):
                sel = k - ord("1")
            elif k in (*BACK, ord("q")):
                return
            elif k in ENTER:
                ok, text = g.travel(keys[sel])
                self.notice((ok, text))
                self.after()
                if ok:
                    return

    # -------------------------------------------------------------------- deck
    def vault(self):
        g = self.g
        lines = [f"• {g.zero_label(z)}  rel {z['rel']:.0%}, {z['age']}d, used {z['uses']}x. "
                 f"Street {money(g.zero_value(z))}" for z in g.zerodays] or ["No 0-days. Fuzz, hunt or explore."]
        lines.append("")
        lines += [f"• {d['name']}: {money(d['value'])}" for d in g.data] or ["No stolen data."]
        if g.ransoms:
            lines += ["", *[f"• Ransom of {money(a)} due day {d}" for d, a in g.ransoms]]
        lines += ["", "Sell bugs and dumps at the Black Bazaar (dumps also at Crane 9). Report bugs from the "
                      "bounty screen. Publish or leak at the Choir."]
        self.popup("VAULT", "\n".join(lines), cancel=0)

    # ------------------------------------------------------------------- sheet
    def sheet(self):
        g = self.g
        skills = [f"  {k.upper():<8}{'█' * v}{'░' * (D.SKILL_CAP - v)} {v:>2}   xp {g.xp[k]}/{g.xp_needed(k)}"
                  for k, v in g.skills.items()]
        spark = ""
        if len(g.history) > 1:
            logs = [math.log10(max(1, v)) for v in g.history[-50:]]
            lo, hi = min(logs), max(logs)
            spark = "".join("▁▂▃▄▅▆▇█"[int((v - lo) / ((hi - lo) or 1) * 7)] for v in logs)
        nxt = D.RANKS[g.rank + 1] if g.rank + 1 < len(D.RANKS) else None
        s = g.stats
        text = "\n".join([
            f"STORY: {D.STORY_HINTS[g.chapter] if not g.ending else 'You saw how it ends. The city goes on.'}",
            "",
            *skills,
            "",
            f"Rank   {g.rank_name}" + (f"   (next: {nxt[0]} at {money(nxt[1])})" if nxt else ""),
            "Rep    " + "  ".join(f"{D.FACTIONS[k][0]} {v:+}" for k, v in g.rep.items()),
            "Chrome " + (", ".join(D.IMPLANT[k].name for k in g.implants) or "none, all meat"),
            f"Gear   {D.DECKS[g.deck].name}; {D.VEHICLES[g.vehicle].name}; {D.HOMES[g.home].name}",
            f"Income ventures {money(g.venture_income())}/d, backdoors ~{money(g.backdoor_income())}/d, "
            f"mining ~{money(g.mining_income())}/d",
            f"Costs  {money(g.daily_costs())}/d.  Shell washing {money(g.shell_capacity())}/d",
            f"Record {g.record} conviction(s), lawyer {'yes' if g.lawyer else 'no'}",
            f"Runs {s['hacks']}  traced {s['caught']}  0-days {s['found']}  reports {s['reports']}  "
            f"jobs {s['jobs']}  raids {s['raids']}",
            "",
            "Net worth trend (log scale):",
            spark or "(sleep a few nights first)",
            "",
            "NEWS: " + g.news[0],
        ])
        self.popup(f"{g.name.upper()}", text, cancel=0)

    def help(self):
        popup(self.scr, "HOW TO PLAY", HELP, cancel=0, background=self.background if self.g else None)

    # -------------------------------------------------------------------- flow
    def save(self):
        if self.ghost:
            return True
        try:
            self.g.save(SAVE_PATH)
            return True
        except OSError as e:
            self.popup("SAVE FAILED", str(e), attr=red(), cancel=0)
            return False

    def sleep(self):
        g = self.g
        if g.hours >= 6 and not self.confirm("SLEEP", f"You still have {g.hours} hours. Crash anyway?"):
            return
        self.notice(g.sleep())
        self.after()
        if not g.dead:
            self.save()

    def explore(self):
        ok, text = self.g.explore()
        self.say(text)
        self.popup("EXPLORING", text, attr=cyan() if ok else red(), cancel=0)
        self.after()

    def game_over(self):
        g = self.g
        art.cinematic(self.scr, art.SKULL, "CONNECTION LOST", [
            g.dead,
            f"{g.name} the {g.rank_name} lasted {g.day} days.",
            f"Peak net worth: {money(g.peak)}",
        ], art.BLOOD, rain="†01")
        if self.ghost:
            return
        try:
            os.remove(SAVE_PATH)
        except OSError:
            pass

    def hq(self):
        """The open world's home screen: whatever district you're standing in."""
        sel = 0
        district = None
        while not self.g.dead:
            g = self.g
            if g.district != district:
                district, sel = g.district, 0

            def build():
                rows = []
                for i, v in enumerate(g.place.venues):
                    name, blurb = D.VENUES[v]
                    bang = any(g.npc_step(n) and g.need_met(g.npc_step(n)[0]) for n in g.people(v)
                               if not (n == "kestrel" and not g.flags.get("signal")))
                    rows.append(Row(f"[{i + 1}] {name}{'  (!)' if bang else ''}", f"v:{v}", True, blurb,
                                    green() if bang else 0))
                nets = sum(t.district == g.district for t in D.TARGETS)
                ready = sum(screens.job_ready(g, j) for j in g.jobs)
                rows += [
                    Row(f"[S] Scan local networks ({nets})", "scan", True, "Pick a target and jack in.", pink()),
                    Row("[E] Explore the streets      2h", "explore", g.hours >= D.EXPLORE_HOURS,
                        "Loot, people, trouble, secrets."),
                    Row(f"[B] Job board{f'  ({ready} ready)' if ready else ''}", "jobs", True,
                        "Gigs, couriers, contracts and exploit orders.", green() if ready else 0),
                    Row("[D] Cyberdeck ▸", "deck", True, "Compute, LLMs, agents, robots, coins, safehouse."),
                    Row("[M] City map ▸", "map", True, "Go somewhere else."),
                    Row("[C] Character & story", "sheet", True, D.STORY_HINTS[g.chapter][:77]),
                    Row("[Z] SLEEP ▶▶ end the day", "sleep", True,
                        "Best rest at home in Gutterside. Everything runs overnight.", gold() | curses.A_BOLD),
                    Row("[?] Help", "help"),
                    Row("[Q] Save & quit to title", "quit"),
                ]
                return rows, [f"NEWS ▸ {g.news[0]}"]

            def aside(y):
                for i, line in enumerate(art.VIGNETTES[g.district]):
                    put(self.scr, y + i, 55, line, color(*art.VIGNETTE_COLOR[g.district]))
                for i, line in enumerate(wrap(g.place.blurb, 24)[:3]):
                    put(self.scr, y + 9 + i, 55, line, grey())

            hot = {"s": "scan", "e": "explore", "b": "jobs", "d": "deck", "m": "map", "c": "sheet",
                   "z": "sleep", "?": "help", "x": "quit"}
            hot.update({str(i + 1): f"v:{v}" for i, v in enumerate(g.place.venues)})
            press, row, sel = self.menu(g.place.name.upper(), build, "hq", sel=sel, width=52, aside=aside,
                                        extra="".join(hot), keys="↑↓ move  Enter select  or press the [key]")
            if row is None:
                choice = "quit"
            elif press == "\n":
                choice = row.value
            else:
                choice = hot[press]
            if choice == "quit":
                if row is None and not self.confirm("LEAVE", "Save and return to the title screen?"):
                    continue
                if self.save() or self.confirm("QUIT", "Quit without saving?"):
                    return
                continue
            if choice.startswith("v:"):
                self.list_screen(choice)
            elif choice in ("scan", "jobs", "deck"):
                self.list_screen(choice)
            else:
                {"explore": self.explore, "map": self.city_map, "sheet": self.sheet,
                 "sleep": self.sleep, "help": self.help}[choice]()
        self.game_over()

    def new_game(self):
        if os.path.exists(SAVE_PATH) and not confirm(self.scr, "NEW GAME", "Overwrite your saved runner?"):
            return
        self.scr.erase()
        name = prompt(self.scr, "NEW GAME", "Pick a handle.", width=14)
        if name is None:
            return
        self.g = Game(name.strip() or "zer0")
        self.log, self.redraw = [], None
        art.story(self.scr)
        self.say("Tip: take a gig (B), scan your neighbor's WiFi (S), hunt bounties (D). Mama is next door.")
        self.save()
        self.hq()

    def load_game(self):
        try:
            self.g = Game.load_file(SAVE_PATH)
        except (OSError, ValueError, KeyError, TypeError) as e:
            self.g = None
            popup(self.scr, "LOAD FAILED", str(e), attr=red(), cancel=0)
            return
        self.log = []
        self.say("Session restored. Welcome back.")
        self.hq()

    def autoplay(self):
        """Watch the bot play a fresh game. The player's save is left alone."""
        real = self.scr
        game = Game("R0B0")
        auto = pilot.AutoScreen(real, pilot.Pilot(game))
        self.scr, self.g, self.ghost = auto, game, True
        self.log, self.redraw = [], None
        why = ""
        try:
            self.hq()
        except pilot.Stop as stop:
            why = str(stop)
        finally:
            self.scr, self.g, self.ghost, self.redraw = real, None, False, None
            real.timeout(-1)
        real.erase()
        popup(real, "AUTOPLAY OVER", "\n".join(filter(None, [
            why, f"Day {game.day}. {game.rank_name}. Net worth {money(game.net_worth())}.",
            f"Ending reached: {ENDINGS[game.ending][1]}." if game.ending else "",
            game.dead, "Your own save was not touched."])), cancel=0)

    def title(self):
        sel = frame = 0
        town = art.City()
        while True:
            self.g = self.redraw = None
            h, w = self.fit()
            self.scr.erase()
            oy, ox = (h - 24) // 2, (w - 80) // 2
            town.draw(self.scr, ox, oy, frame)
            art.draw_logo(self.scr, oy, ox, frame, frame % 53 < 2)
            put_center(self.scr, oy + 6, " an open world of other people's computers ", cyan())
            has_save = os.path.exists(SAVE_PATH)
            items = ([("Continue", self.load_game)] if has_save else []) + [
                ("New game", self.new_game), ("How to play", self.help),
                ("Replay intro", lambda: art.intro(self.scr))]
            if self.secret:
                items.append(("Autoplay", self.autoplay))
            items.append(("About", lambda: art.about(self.scr)))
            items.append(("Quit", None))
            sel %= len(items)
            box(self.scr, oy + 9, ox + 28, len(items) + 4, 24, "JACK IN", color(40, 2))
            for i, (label, _) in enumerate(items):
                put(self.scr, oy + 11 + i, ox + 31, f" {'▶' if i == sel else ' '} {label:<14} ",
                    curses.A_REVERSE | cyan() if i == sel else 0)
            put_center(self.scr, oy + 23, " Fiction. Don't hack things you don't own. ", grey())
            self.scr.refresh()
            self.scr.timeout(90)
            k = self.scr.getch()
            self.scr.timeout(-1)
            frame += 1
            if k in (curses.KEY_UP, ord("k")):
                sel -= 1
            elif k in (curses.KEY_DOWN, ord("j")):
                sel += 1
            elif k == ord("q"):
                return
            elif k in ENTER:
                if items[sel][1] is None:
                    return
                items[sel][1]()
                sel = 0


def main(scr, skip_intro=False, secret=False):
    init_colors()
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    scr.keypad(True)
    ui = UI(scr, secret)
    try:
        if not skip_intro:
            art.intro(scr)
        ui.title()
    except KeyboardInterrupt:
        if ui.g and not ui.g.dead:
            ui.save()
