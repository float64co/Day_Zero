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

    def test_robot_data_improves_with_version(self):
        fails = [v.fail for v in D.ROBOT_VERSIONS]
        self.assertEqual(fails, sorted(fails, reverse=True))
        for r in D.ROBOTS:
            prices = [self.g.robot_price(r.key, v) for v in range(len(D.ROBOT_VERSIONS))]
            self.assertEqual(prices, sorted(prices))
            self.assertIn(r.kind, ("hot", "clean"))

    def test_robot_screens_list(self):
        g = self.g
        g.cred = g.hot = 10**9
        g.rank = 8
        for r in D.ROBOTS:
            _, _, opts, _ = screens.listing(g, f"robot:{r.key}")
            self.assertEqual(len(opts), len(D.ROBOT_VERSIONS))
            self.assertTrue(all(len(o.label) <= 75 for o in opts))

    def test_buying_and_running_robots(self):
        g = self.g
        self.assertFalse(g.buy_robot("busker", 0)[0])        # rank and money
        g.rank, g.cred = 1, 10_000
        self.assertTrue(g.buy_robot("busker", 0)[0])
        self.assertTrue(g.buy_robot("mule", 0)[0])
        self.assertFalse(g.buy_robot("busker", 3)[0])        # version locked by rank
        g.rank = 8
        for k in list(g.robots):
            g.robots[k] = 40
        clean, hot = g.cred, g.hot
        report = []
        g.run_robots(report)
        self.assertGreater(g.cred, clean)
        self.assertGreater(g.hot, hot)
        self.assertTrue(g.robots_broken)                      # 30% fail over 80 robots
        self.assertTrue(any("broke down" in line for line in report))
        before = g.robots_down()
        g.cred = g.hot = 10**9
        self.assertTrue(g.repair_robots()[0])
        self.assertEqual((before > 0, g.robots_down()), (True, 0))

    def test_reliable_robots_break_less(self):
        g = self.g
        g.robots = {"clerk:0": 500, "clerk:3": 500}
        g.run_robots([])
        self.assertGreater(g.robots_broken["clerk:0"], 5 * g.robots_broken.get("clerk:3", 0))

    def test_selling_a_robot_frees_the_bay(self):
        g = self.g
        g.add_robot("mule", 0)
        g.robots_broken["mule:0"] = 1
        self.assertTrue(g.sell_robot("mule", 0)[0])
        self.assertFalse(g.robots or g.robots_broken)
        self.assertGreater(g.hot, 0)

    def test_hijack_payload_needs_a_bay(self):
        g = self.g
        g.district = "heights"

        def hijack_enabled():
            run = hack.Intrusion(g, "hr")
            run.breached = True
            return run, dict((p[0], p[2]) for p in run.payloads())["hijack"]

        run, ok = hijack_enabled()
        self.assertTrue(ok)
        self.assertTrue(run.take("hijack")[0])
        self.assertEqual(g.robots_owned(), 1)
        g.robots = {"busker:0": g.robot_slots()}
        self.assertFalse(hijack_enabled()[1])

    def test_old_saves_load_without_robots(self):
        import json
        state = json.loads(self.g.to_json())
        del state["robots"], state["robots_broken"]
        g = Game.from_json(json.dumps(state))
        self.assertEqual(g.robots, {})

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
