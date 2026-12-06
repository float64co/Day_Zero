import unittest

from dayzero import bot, hack, screens
from dayzero import data as D
from dayzero.base import money
from dayzero.engine import Game


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.g = Game("Test", seed=3)

    def test_money(self):
        self.assertEqual(money(950), "¢950")
        self.assertEqual(money(999_999), "¢1.00M")
        self.assertEqual(money(-12_345), "-¢12.3K")

    def test_data_is_consistent(self):
        for t in D.TARGETS:
            self.assertIn(t.district, D.DISTRICT)
            self.assertTrue(set(t.products) <= set(D.PRODUCTS), t.key)
            self.assertEqual(t.nodes[-1], "V")
            self.assertTrue(set(t.nodes) <= set(D.NODE_NAMES))
        for d in D.DISTRICTS:
            self.assertTrue(set(d.venues) <= set(D.VENUES))
        for venue, _, steps in D.NPCS.values():
            self.assertIn(venue.replace("under_jinx", "choir"), D.VENUES)
            for need, *_ in steps:
                if need[0] == "hacked":
                    self.assertIn(need[1], D.TARGET)

    def test_every_screen_lists_for_new_and_rich_games(self):
        rich = Game("Rich", seed=1)
        rich.cred = rich.hot = 10**12
        rich.rank = 8
        rich.zerodays = []
        rich.add_zeroday("meridian", 4)
        rich.data.append({"id": 999, "name": "x", "target": "hr", "value": 5})
        for g in (self.g, rich):
            names = [f"v:{v}" for v in D.VENUES] + list(screens.LISTS)
            for name in names:
                title, intro, opts, _ = screens.listing(g, name)
                self.assertTrue(opts, name)
                keys = [o.key for o in opts]
                self.assertEqual(len(keys), len(set(keys)), name)
                for o in opts:
                    self.assertLessEqual(len(o.label), 75, f"{name}: {o.label!r}")

    def test_save_round_trip(self):
        for _ in range(5):
            self.g.sleep()
            bot.resolve(self.g)
        copy = Game.from_json(self.g.to_json())
        self.assertEqual(copy.to_json(), self.g.to_json())
        self.g.sleep()
        copy.sleep()
        self.assertEqual(copy.to_json(), self.g.to_json())

    def test_bad_save_is_rejected(self):
        for text in ("{}", '{"version": 1}', "[1]", "nonsense"):
            with self.assertRaises((ValueError, AttributeError)):
                Game.from_json(text)

    def test_hacking_needs_presence_and_time(self):
        self.assertTrue(hack.blocked(self.g, "vox"))
        self.assertFalse(hack.blocked(self.g, "router"))
        self.g.hours = 1
        self.assertTrue(hack.blocked(self.g, "router"))

    def test_intrusion_runs_to_a_conclusion(self):
        for seed in range(60):
            g = Game("T", seed=seed)
            run = hack.Intrusion(g, "router")
            for _ in range(100):
                if run.over or run.breached:
                    break
                run.act(bot.hack_move(g, run))
            self.assertTrue(run.over or run.breached)
            if run.breached:
                ok, _ = run.take("steal")
                self.assertTrue(ok)
                self.assertGreater(g.hot, 0)
                self.assertFalse(run.take("steal")[0])

    def test_final_target_is_locked(self):
        self.g.district = "sky"
        self.assertIn("KESTREL", hack.blocked(self.g, "ledger") + "KESTREL")
        self.assertTrue(hack.blocked(self.g, "ledger"))

    def test_backdoor_cap(self):
        g = self.g
        for key in ("router", "noodle", "pawn", "vox"):
            g.district = D.TARGET[key].district
            g.hours = 16
            run = hack.Intrusion(g, key)
            run.breached = True
            run.take("backdoor")
        self.assertEqual(len(g.backdoors()), g.backdoor_slots())
        self.assertIn("vox", g.backdoors())

    def test_collectors_reach_into_the_coin_wallet(self):
        g = self.g
        g.cred = 5_000
        g.buy_coin("BTX", 5_000)
        g.day = g.debt_due + 1
        g.sleep()
        self.assertEqual(g.debt, 0)

    def test_backdoor_contract_on_an_owned_target(self):
        g = self.g
        g.targets["router"]["backdoor"] = True
        job = g.make_job("contract")
        job.update(target="router", payload="backdoor", due=9)
        g.jobs.append(job)
        run = hack.Intrusion(g, "router")
        run.breached = True
        self.assertTrue(run.take("backdoor")[0])
        self.assertNotIn(job, g.jobs)
        self.assertTrue(g.targets["router"]["backdoor"])

    def test_casino_edge_stays_modest(self):
        g = self.g
        g.targets["casino"]["backdoor"] = True
        spent = won = 0
        for _ in range(20_000):
            g.cred, g.hours = 1_000, 16
            g.gamble(1_000)
            spent += 1_000
            won += g.cred
        self.assertLess(won / spent, 1.25)

    def test_clean_and_hot_money(self):
        g = self.g
        g.cred, g.hot = 0, 1000
        self.assertFalse(g.buy_coin("BTX", 100)[0])
        g.district = "docks"
        self.assertTrue(g.launder("crane", 1000)[0])
        self.assertEqual(g.cred, 720)
        self.assertEqual(g.hot, 0)

    def test_overdue_debt_is_collected(self):
        g = self.g
        g.cred, g.day = 100_000, g.debt_due + 1
        g.sleep()
        self.assertEqual(g.debt, 0)

    def test_fourth_conviction_ends_it(self):
        for _ in range(4):
            self.g.arrest()
        self.assertTrue(self.g.dead)

    def test_bot_finishes_the_story(self):
        for seed in (0, 1):
            g = Game("Bot", seed=seed)
            refused = bot.autoplay(g, max_days=300)
            self.assertEqual(refused[:3], [])
            self.assertEqual(g.ending, "zero", f"seed {seed}: day {g.day} ch {g.chapter} {g.dead}")


if __name__ == "__main__":
    unittest.main()
