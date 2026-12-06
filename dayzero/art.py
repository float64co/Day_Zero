"""ANSI art: the animated intro, district vignettes and the big cinematic screens."""

import curses
import math
import random

from .term import box, color, put, put_center, watch

_GLYPHS = {
    "D": ["██████╗ ", "██╔══██╗", "██║  ██║", "██║  ██║", "██████╔╝", "╚═════╝ "],
    "A": [" █████╗ ", "██╔══██╗", "███████║", "██╔══██║", "██║  ██║", "╚═╝  ╚═╝"],
    "Y": ["██╗   ██╗", "╚██╗ ██╔╝", " ╚████╔╝ ", "  ╚██╔╝  ", "   ██║   ", "   ╚═╝   "],
    "Z": ["███████╗", "╚══███╔╝", "  ███╔╝ ", " ███╔╝  ", "███████╗", "╚══════╝"],
    "E": ["███████╗", "██╔════╝", "█████╗  ", "██╔══╝  ", "███████╗", "╚══════╝"],
    "R": ["██████╗ ", "██╔══██╗", "██████╔╝", "██╔══██╗", "██║  ██║", "╚═╝  ╚═╝"],
    "O": [" ██████╗ ", "██╔═══██╗", "██║   ██║", "██║   ██║", "╚██████╔╝", " ╚═════╝ "],
    " ": ["    "] * 6,
}
LOGO = ["".join(_GLYPHS[c][row] for c in "DAY ZERO") for row in range(6)]
LOGO_W = len(LOGO[0])

# 256-color ramps with 8-color fallbacks
NEON = [(51, 6), (45, 6), (39, 4), (99, 5), (165, 5), (201, 5)]
LOGOFADE = [(231, 7), (159, 6), (87, 6), (120, 2), (46, 2), (34, 2)]
ACID = [(120, 2), (83, 2), (46, 2), (40, 2), (34, 2), (28, 2)]
GOLD = [(230, 7), (228, 3), (220, 3), (214, 3), (178, 3), (136, 3)]
BLOOD = [(224, 7), (210, 1), (196, 1), (160, 1), (124, 1), (88, 1)]
ICE = [(231, 7), (195, 7), (159, 6), (123, 6), (87, 6), (45, 6)]

MATRIX = "01<>[]{}#$%&*+=/\\|;:?!^~ABCDEF0123456789"

BOOT = [
    ("DAYZERO BIOS v0.0.0-rc13  (c) nobody", (250, 7)),
    ("CORTEX LINK ............ 640K ought to be enough", (250, 7)),
    ("mounting /dev/wetware .................. [ OK ]", (83, 2)),
    ("loading pith-3b.gguf ................... [ OK ]  (confidently)", (83, 2)),
    ("checking wallet ........................ ¢150", (220, 3)),
    ("checking tab at The Dead Pixel ......... -¢1,500", (196, 1)),
    ("scanning for vulnerabilities ........... 1 FOUND", (196, 1)),
    ("  CVE-0000-0001: operator is broke and has nothing to lose", (201, 5)),
    ("$ ./exploit --target=the_whole_world", (51, 6)),
]

SKULL = [
    "      ▄▄████████▄▄      ",
    "    ▄██████████████▄    ",
    "   ██████████████████   ",
    "   ███▀  ▀████▀  ▀███   ",
    "   ███    ████    ███   ",
    "   ████▄▄██▀▀██▄▄████   ",
    "    ▀█████▄  ▄█████▀    ",
    "      ██ █ ██ █ ██      ",
    "      ▀▀ ▀ ▀▀ ▀ ▀▀      ",
]
CHIP = [
    "     ╷ ╷ ╷ ╷ ╷ ╷ ╷     ",
    "   ┌─┴─┴─┴─┴─┴─┴─┴─┐   ",
    " ──┤   ▄▄▄▄▄▄▄▄▄   ├── ",
    " ──┤   █ ¢1,000K█  ├── ",
    " ──┤   ▀▀▀▀▀▀▀▀▀   ├── ",
    "   └─┬─┬─┬─┬─┬─┬─┬─┘   ",
    "     ╵ ╵ ╵ ╵ ╵ ╵ ╵     ",
]
CROWN = [
    r"      o        o        o",
    r"     /\\      /\\      /\\",
    r"    /  \\    /  \\    /  \\",
    r"   /    \\  /    \\  /    \\",
    r"  /      \\/      \\/      \\",
    r"  |  ◆       ◆◆◆       ◆  |",
    r"  |________________________|",
]
EYE = [
    "           ▄▄▄▄████▄▄▄▄           ",
    "      ▄▄██▀▀▀  ▄▄▄▄  ▀▀▀██▄▄      ",
    "   ▄██▀      ▄██████▄      ▀██▄   ",
    " ▄██        ███ ◉◉ ███        ██▄ ",
    "   ▀██▄      ▀██████▀      ▄██▀   ",
    "      ▀▀██▄▄▄  ▀▀▀▀  ▄▄▄██▀▀      ",
    "           ▀▀▀▀████▀▀▀▀           ",
]
BROKEN = [
    "   ┌──────────┐      ┌──────────┐ ",
    "   │ DEBT ▓▓▓ │╲    ╱│ ▓▓▓ DEBT │ ",
    "   └──────────┘ ╲  ╱ └──────────┘ ",
    "                 ╳╳               ",
    "   ┌──────────┐ ╱  ╲ ┌──────────┐ ",
    "   │ 0000.00  │╱    ╲│  0000.00 │ ",
    "   └──────────┘      └──────────┘ ",
]
ISLAND = [
    r"          __ _.--..--._ _      ",
    r"        .-' _/   _/\_   \_'-.  ",
    r"       |__ /   _/\__/\_   \__| ",
    r"          |___/\_\__/  \___|   ",
    r"                 (__)          ",
    r"                 (__)          ",
    r"       ▁▁▂▂▃▃▄▄▄(____)▄▄▃▃▂▂▁▁ ",
    r"    ≈≈≈≈≈≈≈≈≈≈≈≈≈≈≈≈≈≈≈≈≈≈≈≈≈≈≈",
]

# 24 columns x 9 rows, shown beside the headquarters menu
VIGNETTES = {
    "gutter": [
        "    ╷      ░░           ",
        "  ┌─┴──┐  ░ ┌───┐  ╷    ",
        "  │▪ ▫ │░   │▫▪▫│┌─┴─┐  ",
        "  │▫ ▪ ├────┤▪▫▫││▫ ▫│  ",
        "  │▪ ▫ │NOOD│▫▫▪││▪ ▫│  ",
        "  │▫ ▫ │ LES│▪▫▫││▫ ▪│  ",
        "  │ ▐▌ │ ▄▄ │ ▐▌││ ▐▌│  ",
        "▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀",
        " ~  ░   ~    ░  ~   ~   ",
    ],
    "neon": [
        "  ┌──┐   ╔═════╗   ┌─┐  ",
        "  │B │   ║ LIVE║   │H│  ",
        "  │A │┌──╚═════╝─┐ │O│  ",
        "  │R ││ ▪▫▪ ▫▪▫▪ │ │T│  ",
        "  └──┘│ ♥ GIRLS ♦│ │E│  ",
        "   ││ │ BOTS  ♣  │ │L│  ",
        "   ││ │  ▐██▌    │ └─┘  ",
        "▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀",
        " ░▒░  ▒░   ░▒▒░    ░▒░  ",
    ],
    "docks": [
        "     ╔═══════════╗      ",
        "     ║     ╷     ║      ",
        "    ╱╫╲    │    ╱╫╲     ",
        "   ╱ ║ ╲  ▄█▄  ╱ ║ ╲    ",
        "     ║    ███    ║      ",
        "  ▐███▌▐███▌     ║ ▄▄▄  ",
        "  ▐███▌▐███▌▐███▌║ ███▙ ",
        "▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀",
        " ≈≈≈≈  ≈≈≈≈≈  ≈≈≈  ≈≈≈≈ ",
    ],
    "heights": [
        "        ▲               ",
        "       ╱ ╲      ┌────┐  ",
        "  ┌───╱───╲─┐   │░░░░│  ",
        "  │░░ VANTA░│   │░░░░│  ",
        "  │░░░░░░░░░│┌──┤░AI░│  ",
        "  │░░░░░░░░░││░░│░░░░│  ",
        "  │░░░▐█▌░░░││░░│░▐▌░│  ",
        "▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀",
        "  ♣  ♣   ♣    ♣   ♣  ♣  ",
    ],
    "spire": [
        "           ╿            ",
        "          ╱█╲           ",
        "   ┌┐    ▐███▌   ┌┐     ",
        "   ││ ┌┐ ▐█¢█▌ ┌┐││     ",
        "   ││ ││▐█████▌│││├┐    ",
        "  ┌┤├─┤│▐█¢█¢█▌│├┤││    ",
        "  │││ ││▐█████▌││││││   ",
        "▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀",
        "  MERIDIAN · QUILL&VANE ",
    ],
    "flats": [
        "  ╲│╱      ·))) ╲│╱     ",
        "   ┼   ╲│╱       ┼      ",
        "  ╱┼╲   ┼   ╲│╱ ╱┼╲     ",
        "  ╱┼╲  ╱┼╲   ┼  ╱┼╲     ",
        " ╱ ┼ ╲ ╱┼╲  ╱┼╲╱ ┼ ╲    ",
        " ╱╲┼╱╲╱ ┼ ╲ ╱┼╲╱╲┼╱╲    ",
        "╱__┼__╲╱┼╲_╲╱┼╲╱_┼__╲   ",
        "▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀",
        " ░ ·  ·  ░  ·    ·  ░   ",
    ],
    "under": [
        "████▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀████",
        "██▀    ╷    ╷    ╷   ▀██",
        "█▌     ¡    ¡    ¡    ▐█",
        "█▌   ┌───────────┐    ▐█",
        "█▌   │  ◉ CHOIR ◉│    ▐█",
        "█▌ i │ ░▒▓███▓▒░ │ i  ▐█",
        "█▌ █ └───────────┘ █  ▐█",
        "▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀",
        " ≈ ≈≈  ≈ ≈≈≈  ≈≈ ≈  ≈≈ ",
    ],
    "sky": [
        "     ·    ◯═╪═◯    ·    ",
        "  ·         ║           ",
        "       ·    ║      ·    ",
        "            ║  ▄        ",
        "   ·       ▐█▌ ▀   ·    ",
        "            ║           ",
        "        ┌───╨───┐       ",
        "▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀",
        "   S K Y H O O K        ",
    ],
}
VIGNETTE_COLOR = {"gutter": (179, 3), "neon": (207, 5), "docks": (109, 6), "heights": (117, 6),
                  "spire": (221, 3), "flats": (173, 3), "under": (71, 2), "sky": (189, 7)}


def ramp(r, i):
    return color(*r[i % len(r)])


def draw_logo(scr, oy, ox, frame=0, glitch=False):
    x = ox + (80 - LOGO_W) // 2
    shine = (frame * 2) % 100 - 15
    torn = random.randrange(6) if glitch else -1
    for i, line in enumerate(LOGO):
        dx = random.choice((-3, -2, 2, 3)) if i == torn else 0
        if i == torn:
            put(scr, oy + i, x - dx, line, color(201, 5))
        put(scr, oy + i, x + dx, line, ramp(LOGOFADE, i) | curses.A_BOLD)
        s = shine - i
        if 0 <= s < len(line) - 2:
            put(scr, oy + i, x + s, line[s:s + 2], color(231, 7) | curses.A_BOLD)


class City:
    """Two parallax layers of towers, rain, flying cars and neon."""

    def __init__(self, width=80):
        rng = random.Random(2049)
        self.far = self.towers(rng, width, 4, 9)
        self.near = self.towers(rng, width, 2, 6)
        self.rain = [[rng.randrange(0, 20), rng.randrange(0, width), rng.choice((1, 1, 2))] for _ in range(55)]

    @staticmethod
    def towers(rng, width, low, high):
        out, x = [], 0
        while x < width:
            w = min(rng.randint(5, 10), width - x)
            h = rng.randint(low, high)
            lit = {(r, c): rng.random() < 0.32 for r in range(h) for c in range(1, w - 1, 2)}
            out.append((x, w, h, lit, rng.random() < 0.3))
            x += w + rng.choice((0, 1, 1))
        return out

    def draw(self, scr, ox, oy, frame):
        ground = 19
        for layer, body, window, edge in ((self.far, color(237, 4), color(96, 5), color(239, 4)),
                                          (self.near, color(17, 4), None, color(61, 4))):
            for x, w, h, lit, mast in layer:
                top = ground - h
                put(scr, oy + top, ox + x, "▄" * w, edge)
                if mast:
                    put(scr, oy + top - 1, ox + x + w // 2, "╿", edge)
                    if (frame // 5 + x) % 2:
                        put(scr, oy + top - 2, ox + x + w // 2, "•", color(196, 1) | curses.A_BOLD)
                for r in range(1, h):
                    put(scr, oy + top + r, ox + x, "█" * w, body)
                    for c in range(1, w - 1, 2):
                        if lit.get((r, c)):
                            attr = window or color(*((221, 3) if (x + c) % 3 else (51, 6)), bg=(17, 4))
                            put(scr, oy + top + r, ox + x + c, "▪", attr)
        if frame % 3 == 0:
            lit = random.choice(self.near)[3]
            if lit:
                k = random.choice(list(lit))
                lit[k] = not lit[k]
        # neon signs
        for sx, sy, text, c, rate in ((6, 11, "NOODLES", (201, 5), 7), (72, 10, "CHROME", (51, 6), 11),
                                      (22, 14, "0DAY", (83, 2), 5), (55, 13, "HOTEL", (214, 3), 9)):
            on = (frame // rate + sx) % 6 != 0
            for i, ch in enumerate(text):
                if sy + i < ground:
                    put(scr, oy + sy + i, ox + sx, f" {ch} "[1], color(*c) | (curses.A_REVERSE if on else curses.A_DIM))
        # street and its reflection in the puddles
        put(scr, oy + ground, ox, "▀" * 80, color(240, 7))
        for i, (sx, c) in enumerate(((5, (201, 5)), (21, (83, 2)), (38, (51, 6)), (54, (214, 3)), (71, (51, 6)))):
            for r in range(1, 4):
                wobble = ((frame // 3 + r + i) % 3) - 1
                put(scr, oy + ground + r, ox + sx + wobble, ("▒▒▒", "░░░", " ░ ")[r - 1], color(*c) | curses.A_DIM)
        # flying cars
        for lane, speed, phase, going in ((8, 2, 0, 1), (11, 1, 55, -1), (7, 3, 120, 1)):
            x = (frame * speed + phase) % 140 - 30
            if going < 0:
                x = 80 - x
            car, trail = ("◢▆▆◣", "· ─═") if going > 0 else ("◢▆▆◣", "═─ ·")
            put(scr, oy + lane, ox + x, car if 0 <= x < 76 else "", color(231, 7) | curses.A_BOLD)
            tx = x - 4 if going > 0 else x + 4
            if 0 <= tx < 76:
                put(scr, oy + lane, ox + tx, trail, color(201 if going > 0 else 51, 5))
        for d in self.rain:
            d[0] += d[2]
            d[1] -= 1
            if d[0] >= 23:
                d[0], d[1] = random.randrange(0, 3), random.randrange(0, 80)
            if d[0] >= 7:
                put(scr, oy + d[0], ox + d[1] % 80, "╱" if d[2] > 1 else "'", color(67, 4) | curses.A_DIM)


def _boot(scr):
    """Scene one. Returns early on any key."""
    scr.timeout(22)
    scr.erase()
    h, w = scr.getmaxyx()
    top, left = max(1, (h - len(BOOT) - 2) // 2), max(1, (w - 64) // 2)
    for i, (line, c) in enumerate(BOOT):
        for j in range(0, len(line), 3):
            put(scr, top + i, left, line[: j + 3] + "█", color(*c))
            scr.refresh()
            if scr.getch() != -1:
                return True
        put(scr, top + i, left, line + " ", color(*c))
    for _ in range(14):
        scr.refresh()
        if scr.getch() != -1:
            return True
    return False


def _decrypt(scr):
    """Scene two: the logo condenses out of code rain."""
    scr.timeout(45)
    rng = random.Random()
    cells = {(r, c): 8 + rng.randrange(26) + c // 4 for r in range(6) for c in range(LOGO_W) if LOGO[r][c] != " "}
    drops = [[rng.randrange(-24, 0), c, rng.choice((1, 1, 2))] for c in range(0, 80, 1) if rng.random() < 0.7]
    last = max(cells.values())
    for frame in range(last + 14):
        h, w = scr.getmaxyx()
        scr.erase()
        oy, ox = max(0, (h - 24) // 2), max(0, (w - 80) // 2)
        for d in drops:
            for k in range(7):
                y = d[0] - k
                if 0 <= y < 24:
                    attr = color(231, 7) | curses.A_BOLD if k == 0 else ramp(ACID, k) | (curses.A_DIM if k > 3 else 0)
                    put(scr, oy + y, ox + d[1], rng.choice(MATRIX), attr)
            d[0] += d[2]
            if d[0] - 7 > 24 and frame < last - 6:
                d[0] = rng.randrange(-10, 0)
        lx = ox + (80 - LOGO_W) // 2
        for (r, c), when in cells.items():
            if frame >= when:
                put(scr, oy + 9 + r, lx + c, LOGO[r][c], ramp(LOGOFADE, r) | curses.A_BOLD)
            elif frame > when - 8:
                put(scr, oy + 9 + r, lx + c, rng.choice(MATRIX), color(83, 2) | curses.A_BOLD)
        scr.refresh()
        if scr.getch() != -1:
            return True
    return False


def intro(scr):
    """Animated title sequence. A key skips ahead; a second one leaves."""
    curses.flushinp()
    try:
        h, w = scr.getmaxyx()
        if h >= 24 and w >= 80:
            if not _boot(scr):
                _decrypt(scr)
        city = City()
        frame = 0
        scr.timeout(65)
        curses.flushinp()
        while True:
            h, w = scr.getmaxyx()
            scr.erase()
            if h < 24 or w < 80:
                put(scr, 0, 0, "Please enlarge the terminal to 80x24.")
            else:
                oy, ox = (h - 24) // 2, (w - 80) // 2
                city.draw(scr, ox, oy, frame)
                glitch = frame % 37 in (0, 1, 2)
                draw_logo(scr, oy, ox, frame, glitch)
                if frame > 6:
                    tag = " ░▒▓ H A C K   T H E   S P R A W L ▓▒░ "
                    shown = tag[: (frame - 6) * 4]
                    put(scr, oy + 6, ox + (80 - len(tag)) // 2, shown, ramp(NEON, frame // 4) | curses.A_BOLD)
                if frame > 18 and (frame // 7) % 2 == 0:
                    put_center(scr, oy + 23, "[ press any key to jack in ]", color(231, 7) | curses.A_BOLD)
            scr.refresh()
            key = scr.getch()
            if key not in (-1, curses.KEY_RESIZE) and frame > 4:
                return
            frame += 1
    finally:
        scr.timeout(-1)


STORY = [
    "The sprawl, year unclear. The calendar service was ransomwared.",
    "",
    "You live in a coffin pod in Gutterside. You own a cracked handheld,",
    "a three-billion-parameter model that lies, and ¢150.",
    "",
    "You owe a fixer named Sable ¢1,500. She wants it by day twenty.",
    "",
    "Pick up gigs. Hunt bounties. Find zero-days and decide who gets them.",
    "Buy iron. Burn tokens. Run swarms. Rob banks through their phones.",
    "",
    "Something in the Undercity has been watching your traffic.",
]


def story(scr):
    """Typewriter prologue. A key finishes the text, another continues."""
    curses.flushinp()
    scr.timeout(14)
    skipped = False
    try:
        scr.erase()
        h, w = scr.getmaxyx()
        top = max(1, (h - len(STORY) - 4) // 2)
        put_center(scr, top - 1, "// ────────────────── BOOT LOG ────────────────── //", color(201, 5))
        left = max(0, (w - max(map(len, STORY))) // 2)
        for i, line in enumerate(STORY):
            attr = color(51, 6) | curses.A_BOLD if "watching" in line else color(252, 7)
            for j, ch in enumerate(line):
                put(scr, top + 1 + i, left + j, ch, attr)
                if not skipped:
                    scr.refresh()
                    skipped = scr.getch() != -1
        put_center(scr, top + len(STORY) + 2, "[ press any key ]", curses.A_DIM)
        scr.refresh()
        scr.timeout(-1)
        curses.flushinp()
        scr.getch()
    finally:
        scr.timeout(-1)


def cinematic(scr, picture, headline, lines, palette, rain="01"):
    """Raining symbols behind a piece of art. Used for milestones, endings and death."""
    drops = []
    frame = 0
    scr.timeout(70)
    curses.flushinp()
    try:
        while True:
            h, w = scr.getmaxyx()
            scr.erase()
            for _ in range(3):
                drops.append([0, random.randrange(max(1, w)), random.choice((1, 1, 2))])
            for d in drops:
                put(scr, d[0], d[1], random.choice(rain),
                    ramp(palette, d[2] + d[1]) | (curses.A_BOLD if d[2] > 1 else curses.A_DIM))
                d[0] += d[2]
            drops = [d for d in drops if d[0] < h]
            block = len(picture) + len(lines) + 5
            top = max(0, (h - block) // 2)
            width = max(len(p) for p in picture)
            for i, line in enumerate(picture):
                put(scr, top + i, max(0, (w - width) // 2), line, ramp(palette, i + frame // 3) | curses.A_BOLD)
            y = top + len(picture) + 1
            put_center(scr, y, f"  ★ {headline} ★  ", ramp(palette, frame // 2) | curses.A_BOLD | curses.A_REVERSE)
            for i, line in enumerate(lines):
                put_center(scr, y + 2 + i, f" {line} ", color(231, 7) | curses.A_BOLD)
            if frame > 25:
                put_center(scr, y + 3 + len(lines), " [ press Enter ] ", curses.A_DIM)
            scr.refresh()
            watch(scr, "cinematic", ready=frame > 25)
            key = scr.getch()
            if frame > 25 and key in (10, 13, curses.KEY_ENTER, ord(" ")):
                return
            frame += 1
    finally:
        scr.timeout(-1)


_F64 = {
    "F": ["███████╗", "██╔════╝", "█████╗  ", "██╔══╝  ", "██║     ", "╚═╝     "],
    "L": ["██╗     ", "██║     ", "██║     ", "██║     ", "███████╗", "╚══════╝"],
    "O": _GLYPHS["O"], "A": _GLYPHS["A"],
    "T": ["████████╗", "╚══██╔══╝", "   ██║   ", "   ██║   ", "   ██║   ", "   ╚═╝   "],
    "6": [" ██████╗ ", "██╔════╝ ", "███████╗ ", "██╔═══██╗", "╚██████╔╝", " ╚═════╝ "],
    "4": ["██╗  ██╗", "██║  ██║", "███████║", "╚════██║", "     ██║", "     ╚═╝"],
}
F64 = ["".join(_F64[c][r] for c in "FLOAT64") for r in range(6)]


def about(scr):
    """Credits screen: white on blue over green matrix rain. Any key leaves."""
    blue = (19, 4)
    base = color(231, 7, bg=blue)
    bold = base | curses.A_BOLD
    black = (16, 0)
    void = color(231, 7, bg=black)
    tail = [color(22, 2, bg=black), color(28, 2, bg=black), color(34, 2, bg=black), color(40, 2, bg=black)]
    lead = color(157, 2, bg=black) | curses.A_BOLD
    glyphs = MATRIX.replace("\\", "")
    drops = []                                   # one [head, speed, length] per column
    curses.flushinp()
    frame = 0
    scr.timeout(60)
    try:
        while True:
            h, w = scr.getmaxyx()
            scr.erase()
            for y in range(h):
                put(scr, y, 0, " " * w, void)
            if len(drops) != w:
                drops = [[random.uniform(-h, h), random.uniform(0.3, 1.0), random.randint(5, 14)]
                         for _ in range(w)]
            for x, d in enumerate(drops):
                if x % 2:                        # every other column keeps it readable
                    continue
                d[0] += d[1]
                if d[0] - d[2] > h:
                    d[:] = [random.uniform(-8, 0), random.uniform(0.3, 1.0), random.randint(5, 14)]
                head = int(d[0])
                for i in range(d[2]):
                    y = head - i
                    if 0 <= y < h:
                        ch = glyphs[(x * 31 + y * 17 + (frame // 4 if i else frame)) % len(glyphs)]
                        put(scr, y, x, ch, lead if i == 0 else tail[min(3, 3 - i * 4 // d[2])])
            if h < 20 or w < 60:
                put_center(scr, h // 2, " Float64 - (C) 2026 ", bold)
            else:
                oy, ox = (h - 17) // 2, (w - 64) // 2
                box(scr, oy, ox, 17, 64, "ABOUT", bold)
                for r in range(17 - 2):
                    put(scr, oy + 1 + r, ox + 1, " " * 62, base)
                put_center(scr, oy + 2, "D A Y   Z E R O", bold)
                put_center(scr, oy + 4, "a game by", base)
                lx = ox + (64 - len(F64[0])) // 2
                for i, line in enumerate(F64):
                    put(scr, oy + 6 + i, lx, line, bold if (frame // 3 + i) % 6 else color(159, 6, bg=blue) | curses.A_BOLD)
                put_center(scr, oy + 13, "(C) 2026 Float64", bold)
                put_center(scr, oy + 15, "[ press any key ]" if frame % 14 < 9 else "", base)
            scr.refresh()
            frame += 1
            if scr.getch() != -1:
                return
    finally:
        scr.timeout(-1)
