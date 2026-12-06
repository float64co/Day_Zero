"""Drive the real screens with scripted keypresses, no terminal needed."""

import curses
import os
import random
import tempfile
import unittest
from unittest import mock

from dayzero import data as D
from dayzero import pilot, screens, ui
from dayzero.engine import Game

ENTER, ESC, DOWN = 10, 27, curses.KEY_DOWN


class OutOfKeys(Exception):
    pass


class FakeScreen:
    def __init__(self, keys, size=(24, 80)):
        self.keys = [ord(k) if isinstance(k, str) else k for k in keys]
        self.size = size

    def getch(self):
        if not self.keys:
            raise OutOfKeys
        return self.keys.pop(0)

    def getmaxyx(self):
        return self.size

    def addstr(self, *args):
        pass

    def erase(self):
        pass

    def refresh(self):
        pass

    def timeout(self, ms):
        pass


@mock.patch.multiple(curses, has_colors=lambda: False, flushinp=lambda: None, beep=lambda: None)
class UITests(unittest.TestCase):
    def make(self, keys, rich=False, seed=5):
        screen = ui.UI(FakeScreen(keys))
        g = screen.g = Game("Test", seed=seed)
        if rich:
            g.rank, g.peak = 8, 10**13
            g.cred = g.hot = 10**10
            g.flags.update(signal=True, million=True)
            g.skills = {k: 10 for k in g.skills}
            g.rigs = {"rack": 2}
            g.home = 3
            g.tokens["pith"] = 5000
            for product in ("opengate", "tapnpay", "meridian"):
                g.add_zeroday(product, 4)
            g.data.append({"id": 900, "name": "dump", "target": "hr", "value": 50})
        return screen

    def test_random_keys_everywhere(self):
        names = [f"v:{v}" for v in D.VENUES] + list(screens.LISTS)
        keys = [ENTER] * 6 + [ESC, DOWN, DOWN, DOWN, curses.KEY_UP, curses.KEY_LEFT, curses.KEY_RIGHT,
                              curses.KEY_BACKSPACE, *"bsxmz12345cdej?"]
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(ui, "SAVE_PATH", os.path.join(tmp, "save.json")), \
                mock.patch.multiple(ui.art, intro=lambda s: None, story=lambda s: None,
                                    cinematic=lambda *a, **k: None):
            for name in names + ["hq", "city_map", "sheet", "help", "title"]:
                for seed in range(30):
                    rng = random.Random(seed)
                    u = self.make([rng.choice(keys) for _ in range(400)], rich=seed % 2 == 0, seed=seed)
                    u.g.district = rng.choice(D.DISTRICTS).key
                    with self.subTest(screen=name, seed=seed):
                        try:
                            u.list_screen(name) if name in names else getattr(u, name)()
                        except OutOfKeys:
                            pass

    def test_intrusion_through_the_menus(self):
        for seed in range(30):
            rng = random.Random(seed)
            u = self.make([rng.choice([ENTER, ENTER, DOWN, ESC]) for _ in range(500)], seed=seed, rich=seed % 2 == 0)
            u.g.district = "spire"
            with mock.patch.object(ui.art, "cinematic", lambda *a, **k: None):
                try:
                    u.intrude("creditu")
                except OutOfKeys:
                    pass

    def test_headquarters_hotkeys(self):
        for key, title in (("s", "scan"), ("b", "jobs"), ("d", "deck"), ("1", "v:mama")):
            u = self.make([key])
            seen = []
            with mock.patch.object(u, "list_screen", seen.append), self.assertRaises(OutOfKeys):
                u.hq()
            self.assertEqual(seen, [title], key)

    def test_vim_keys_still_move(self):
        u = self.make(["j", ENTER])
        seen = []
        with mock.patch.object(u, "list_screen", seen.append), self.assertRaises(OutOfKeys):
            u.hq()
        self.assertEqual(seen, ["v:scrap"])

    def test_travel_by_map(self):
        u = self.make(["2", ENTER] + [ENTER] * 5)
        u.city_map()
        self.assertEqual(u.g.district, "neon")

    def test_save_and_continue(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "save.json")
            with mock.patch.object(ui, "SAVE_PATH", path):
                u = self.make(["x"])
                u.hq()
                self.assertEqual(Game.load_file(path).name, "Test")
                with open(path, "w") as f:
                    f.write("garbage")
                u = self.make([ENTER])
                u.load_game()

    def test_autoplay_finishes_through_the_menus(self):
        class Instant(pilot.AutoScreen):
            def getch(self):
                kind, info = self.context
                if kind == "cinematic" and not info["ready"]:
                    return -1
                return self.pilot.key(kind, info)

        u = self.make([])
        u.g, u.ghost = Game("R0B0", seed=0), True
        game = u.g
        u.scr = Instant(u.scr, pilot.Pilot(game))
        with mock.patch.object(ui.art, "color", lambda *a, **k: 0), self.assertRaises(pilot.Stop) as stop:
            u.hq()
        self.assertEqual(str(stop.exception), "")
        self.assertEqual(game.ending, "zero")
        self.assertTrue(game.robots, "the pilot should have bought or hijacked robots through the menus")

    def test_autoplay_entry_is_secret_and_spares_the_save(self):
        self.assertFalse(ui.UI(FakeScreen([])).secret)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "save.json")
            with open(path, "w") as f:
                f.write("precious")
            u = self.make(["q"])
            u.scr.keys.append(ENTER)       # dismiss the summary
            with mock.patch.object(ui, "SAVE_PATH", path):
                u.autoplay()
            with open(path) as f:
                self.assertEqual(f.read(), "precious")


if __name__ == "__main__":
    unittest.main()
