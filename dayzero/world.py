"""The living world: travel, exploring, jobs, people, bounties and the passing of days."""

import math

from . import data as D
from .base import clamp, money, qty

BOARD_SIZE = 7


class World:
    # ------------------------------------------------------------------ travel
    def can_enter(self, key):
        if key != "sky":
            return True, ""
        if self.chapter >= 5 or self.rank >= 5:
            return True, ""
        return False, "Skyhook security laughs. (Reach Zero-Day Broker, or finish KESTREL's errands.)"

    def travel_hours(self, key):
        a, b = self.place, D.DISTRICT[key]
        distance = abs(a.x - b.x) + abs(a.y - b.y) * 3
        return max(1, min(3, 1 + distance // 24) - D.VEHICLES[self.vehicle].saves)

    def travel(self, key):
        if key == self.district:
            return False, "You're standing in it."
        ok, why = self.can_enter(key)
        if not ok:
            return False, why
        hours = self.travel_hours(key)
        if not self.spend_hours(hours):
            return False, f"That trip takes {hours}h. Sleep first."
        self.district = key
        here = self.place
        text = f"{here.name}. ({hours}h)"
        for job in [j for j in self.jobs if j["type"] == "courier" and j["district"] == key]:
            text += " " + self.complete_job(job)
        if self.rng.random() < here.danger * (1.0 - 0.05 * self.vehicle * 2):
            self.street_encounter()
        return True, text

    # ----------------------------------------------------------------- explore
    def explore(self):
        if not self.spend_hours(D.EXPLORE_HOURS):
            return False, "Too late to wander. Sleep."
        self.add_strain(3)
        key = self.district
        first = self.explored[key] == 0
        self.explored[key] += 1
        if key in ("under", "gutter") and "jinx" not in self.known_npcs and (self.explored[key] >= 2 or first and key == "under"):
            self.known_npcs.append("jinx")
            self.post("A FACE IN THE VENTS", "A kid with a cracked drone has been following you. 'Name's Jinx. "
                      "I'm in the Undercity if you wanna talk business.'", tag="info")
            return True, "You met Jinx. (Visit the Undercity.)"
        r = self.rng.random()
        scale = self.scale ** 0.85
        if r < 0.22:
            loot = int(self.rng.uniform(40, 220) * scale)
            self.earn(loot, dirty=True)
            return True, f"A dead drop nobody picked up: a wallet shard worth {money(loot)} (hot)."
        if r < 0.34:
            local = [t for t in D.TARGETS if t.district == key]
            if local:
                t = self.rng.choice(local)
                st = self.targets[t.key]
                st["intel"] = min(3.0, st["intel"] + 1.5)
                note = self.train("net", 3)
                return True, f"Wardriving pays off: new intel on {t.name}.{note}"
        if r < 0.42:
            item = self.rng.choice(list(D.ITEMS))
            self.items[item] += 1
            return True, f"Scavenged: 1x {D.ITEMS[item][0]}."
        if r < 0.48 and self.slots_used() < D.HOMES[self.home].slots:
            rig = "gaming" if self.rng.random() < 0.25 else "scrapgpu"
            self.rigs[rig] = self.rigs.get(rig, 0) + 1
            return True, f"Dumpster treasure: a working {D.RIG[rig].name}! You haul it home."
        if r < 0.55:
            pool = ["tapnpay", "opengate", "opengate", "nimbus"] + (["lumen", "synapse"] if self.rank >= 3 else [])
            z = self.add_zeroday(self.rng.choice(pool), self.rng.choice((1, 2, 2, 3)))
            return True, f"A data shard in the gutter holds a live exploit: {self.zero_label(z)}!"
        if r < 0.75:
            self.street_encounter()
            return True, "You turn a corner into trouble."
        if r < 0.85:
            note = self.train("street", 3)
            self.add_strain(-8)
            return True, f"You learn which alleys are safe. The walk clears your head.{note}"
        return True, self.rng.choice((
            "Nothing but rain and an ad that knows your name.",
            "A busker plays dial-up tones. Strangely moving.",
            "You find a payphone. It rings. You don't answer.",
            "A vending machine dispenses a fortune: SEGMENTATION FAULT.",
        ))

    # -------------------------------------------------------------- encounters
    def street_power(self):
        return self.skills["street"] + (3 if "reflex" in self.implants else 0)

    def odds(self, power, difficulty):
        return clamp(0.55 + 0.1 * (power - difficulty), 0.08, 0.93)

    def street_encounter(self):
        kinds = ["mugger", "drone", "vendor", "runner", "credstick", "recruiter"]
        if self.heat < 15 and self.hot < 500:
            kinds.remove("drone")
        getattr(self, "meet_" + self.rng.choice(kinds))()

    def meet_mugger(self):
        foe = 1 + self.rng.uniform(0, 2.5) + self.rank * 0.8
        toll = max(30, int((self.cred * 0.12 + self.hot * 0.08)))
        chance = self.odds(self.street_power(), foe)

        def fight():
            note = self.train("street", 5)
            if self.rng.random() < chance:
                loot = int(self.rng.uniform(40, 150) * self.scale ** 0.7)
                self.earn(loot, dirty=True)
                return f"You put them on the pavement and take {money(loot)}.{note}"
            lost = min(int(self.funds), toll)
            self.pay(lost, dirty_ok=True)
            self.hurt(self.rng.randint(10, 28), "Gutted by a chrome-jawed mugger.")
            return f"They carve you up and take {money(lost)}.{note}"

        def pay():
            lost = min(int(self.funds), toll)
            self.pay(lost, dirty_ok=True)
            return f"You hand over {money(lost)}. Everyone goes home."

        def run():
            note = self.train("street", 2)
            if self.rng.random() < min(0.9, chance + 0.2):
                return f"You vanish into the steam.{note}"
            self.hurt(self.rng.randint(6, 18), "Shot in the back while running.")
            return f"A parting shot clips you.{note}"

        self.post("MUGGER!", f"Chrome jaw, vibroknife, bad attitude. 'Wallet. Now.'\n\n"
                  f"Fight odds: {chance:.0%}", [("Pay them off", pay), ("Fight", fight), ("Run", run)],
                  kind="bad", tag="mugger")

    def meet_drone(self):
        cost = int(max(60, self.hot * 0.06 + self.scale * 40))
        talk = self.odds(self.skills["social"] + (2 if "voice" in self.implants else 0), 2 + self.rank)

        def bribe():
            if not self.pay(cost, dirty_ok=True):
                self.add_heat(14)
                return "Your wallet is empty. The drone takes a long, long photo. +14 heat."
            return f"The drone's operator accepts {money(cost)} and looks elsewhere."

        def bluff():
            note = self.train("social", 4)
            if self.rng.random() < talk:
                return f"'Maintenance contractor.' It apologizes.{note}"
            lost = int(self.hot * 0.25)
            self.hot -= lost
            self.add_heat(16)
            return f"It doesn't buy it. {money(lost)} of hot crypto frozen. +16 heat.{note}"

        def bolt():
            note = self.train("street", 3)
            if self.rng.random() < self.odds(self.street_power(), 2 + self.rank * 0.7):
                return f"You lose it in a noodle-steam cloud.{note}"
            self.add_heat(18)
            self.hurt(12, "Tased off a catwalk by a police drone.")
            return f"Tased. Logged. +18 heat.{note}"

        self.post("DRONE CHECKPOINT", f"A police drone lowers to eye level. 'CITIZEN. PRESENT YOUR DECK.'\n\n"
                  f"Bluff odds: {talk:.0%}", [(f"Bribe ({money(cost)})", bribe), ("Bluff", bluff), ("Bolt", bolt)],
                  kind="bad", tag="drone")

    def meet_vendor(self):
        item = self.rng.choice(list(D.ITEMS))
        name, price, desc = D.ITEMS[item]
        deal = price // 2

        def buy():
            if not self.pay(deal, dirty_ok=True):
                return "Come back with money."
            self.items[item] += 1
            if self.rng.random() < 0.12:
                self.items[item] -= 1
                return "It's an empty box. The cart is already gone."
            return f"One {name}, hardly used."

        self.post("STREET CART", f"'Psst. {name}. {desc} Half price: {money(deal)}.'",
                  [("No thanks", lambda: "You walk on."), ("Buy", buy)], tag="vendor")

    def meet_runner(self):
        def help_them():
            self.humanity = min(100, self.humanity + 7)
            kit = ""
            if self.items["medkit"]:
                self.items["medkit"] -= 1
                kit = "You burn a trauma kit. "
            r = self.rng.random()
            if r < 0.45:
                z = self.add_zeroday(self.rng.choice(("opengate", "nimbus", "lumen")), self.rng.choice((2, 3)))
                return f"{kit}'You didn't have to...' They press a shard into your palm: {self.zero_label(z)}."
            if r < 0.85:
                self.add_rep("choir", 6)
                return f"{kit}They were Choir. Word gets around. (+6 Choir)"
            self.add_heat(12)
            return f"{kit}It was a sting. +12 heat."

        def loot():
            self.lose_humanity(6)
            take = int(self.rng.uniform(80, 260) * self.scale ** 0.8)
            self.earn(take, dirty=True)
            return f"You take {money(take)} off them and don't look back. -6 humanity."

        self.post("BLEEDING RUNNER", "Someone's slumped in a doorway, deck still smoking, black ICE burns "
                  "down both temples.", [("Walk past", lambda: "Not your problem. Probably."),
                                         ("Help them", help_them), ("Rob them", loot)], tag="runner")

    def meet_credstick(self):
        amount = int(self.rng.uniform(50, 200) * self.scale ** 0.8)

        def pocket():
            if self.rng.random() < 0.8:
                self.earn(amount, dirty=True)
                return f"{money(amount)}, unlocked. Sometimes the city loves you."
            self.add_heat(10)
            return "It's a tracker. You throw it in the canal. +10 heat."

        self.post("LOST CREDSTICK", "A credstick glitters in a puddle.",
                  [("Leave it", lambda: "Probably wise."), ("Pocket it", pocket)], tag="credstick")

    def meet_recruiter(self):
        bonus = int(300 * self.scale ** 0.9)

        def sign():
            self.earn(bonus)
            self.add_rep("corps", 10)
            self.add_rep("choir", -10)
            self.lose_humanity(3)
            return f"You sign something long. {money(bonus)} signing bonus. -3 humanity."

        self.post("VANTA RECRUITER", f"'We love your passion. {money(bonus)} to sit on our talent bench. "
                  "No obligations. Some obligations.'",
                  [("Decline", lambda: "Their smile doesn't move."), ("Sign", sign)], tag="recruiter")

    # -------------------------------------------------------------------- jobs
    def make_job(self, kind=None):
        rng = self.rng
        kind = kind or rng.choices(("gig", "courier", "contract", "buyer"), (4, 2, 4, 1.4))[0]
        scale = self.scale ** 0.85
        job = {"id": self.new_id(), "type": kind, "district": None, "target": None, "payload": None,
               "product": None, "sev": 0, "skill": None, "diff": 0, "hours": 0, "clean": False,
               "faction": None, "days": 0, "due": 0}
        job["expires"] = self.day + rng.randint(2, 4)
        if kind == "gig":
            skill, title, desc = rng.choice(D.GIGS)
            district = rng.choice([d.key for d in D.DISTRICTS if d.key != "sky"])
            job.update(title=title, desc=desc, skill=skill, district=district, days=3, clean=True,
                       hours=rng.randint(2, 4), diff=round(1 + self.rank * 1.1 + rng.uniform(-0.5, 1.5), 1),
                       pay=int(rng.uniform(90, 200) * scale))
        elif kind == "courier":
            district = rng.choice([d.key for d in D.DISTRICTS if d.key not in ("sky", self.district)])
            job.update(title=f"Courier a sealed shard to {D.DISTRICT[district].name}",
                       desc="Don't read it. It reads you.", district=district, days=2,
                       pay=int(rng.uniform(80, 170) * scale))
        elif kind == "contract":
            top = clamp(self.rank + 1, 1, 6)
            pool = [t for t in D.TARGETS if t.tier <= top and t.kind != "final"
                    and (t.district != "sky" or self.can_enter("sky")[0])]
            t = rng.choices(pool, [t.tier ** 2 for t in pool])[0]
            payload = rng.choice(("exfil", "backdoor", "sabotage"))
            faction = rng.choice(("syndicate", "choir", "corps"))
            verb = {"exfil": "Exfiltrate data from", "backdoor": "Plant a backdoor in", "sabotage": "Sabotage"}[payload]
            pay = t.loot * rng.uniform(0.7, 1.2) * (1.25 if self.flags.get("sable_vip") else 1)
            job.update(title=f"{verb} {t.name}", desc=f"For: {D.FACTIONS[faction][0]}.",
                       target=t.key, payload=payload, faction=faction, district=t.district, days=7,
                       pay=int(pay))
        else:
            top = clamp(self.rank + 2, 2, 7)
            products = [k for k, p in D.PRODUCTS.items() if k != "settle" and p.hardness <= 1 + top * 1.5]
            product = rng.choice(products)
            sev = rng.choice((1, 2, 2, 3))
            job.update(title=f"Wanted: {D.SEVERITY[sev][0]}+ bug in {D.PRODUCTS[product].name}",
                       desc="Buyer pays a premium for a working exploit.", product=product, sev=sev, days=14,
                       pay=int(D.PRODUCTS[product].value * D.SEVERITY[sev][1] * rng.uniform(1.5, 2.1)))
        return job

    def refresh_offers(self):
        self.offers = [j for j in self.offers if j["expires"] > self.day]
        while len(self.offers) < BOARD_SIZE:
            # always keep a little honest work around
            gigs = sum(j["type"] == "gig" for j in self.offers)
            self.offers.append(self.make_job("gig" if gigs < 2 else None))

    def accept_job(self, jid):
        job = next((j for j in self.offers if j["id"] == jid), None)
        if not job:
            return False, "That posting is gone."
        if len(self.jobs) >= D.MAX_ACTIVE_JOBS:
            return False, f"You can juggle {D.MAX_ACTIVE_JOBS} jobs. Finish or drop one."
        self.offers.remove(job)
        job["due"] = self.day + job["days"]
        self.jobs.append(job)
        return True, f"Accepted: {job['title']} (due day {job['due']})."

    def drop_job(self, jid):
        job = next((j for j in self.jobs if j["id"] == jid), None)
        if not job:
            return False, "No such job."
        self.jobs.remove(job)
        if job["faction"]:
            self.add_rep(job["faction"], -4)
        return True, f"Dropped: {job['title']}."

    def complete_job(self, job, quality=1.0):
        self.jobs.remove(job)
        pay = int(job["pay"] * quality)
        self.earn(pay, dirty=not job["clean"])
        self.stats["jobs"] += 1
        if job["faction"]:
            self.add_rep(job["faction"], 8)
        if job["type"] == "courier":
            self.add_rep("syndicate", 1)
        return f"JOB DONE: {job['title']}. +{money(pay)}{'' if job['clean'] else ' (hot)'}."

    def gig_odds(self, job):
        power = self.skills[job["skill"]] + (self.quality() * 0.5 if job["skill"] in ("code", "net", "social") else 0)
        if job["skill"] == "street":
            power = self.street_power()
        return clamp(0.68 + 0.1 * (power - job["diff"]), 0.15, 0.97)

    def work_job(self, jid):
        job = next((j for j in self.jobs if j["id"] == jid), None)
        if not job:
            return False, "No such job."
        if job["type"] == "buyer":
            fits = [z for z in self.zerodays if z["product"] == job["product"] and z["sev"] >= job["sev"]]
            if not fits:
                return False, "You don't hold a bug that fits the order."
            z = min(fits, key=self.zero_value)
            self.zerodays.remove(z)
            self.add_heat(2)
            return True, f"Delivered {z['name']}. " + self.complete_job(job)
        if job["type"] == "contract":
            t = D.TARGET[job["target"]]
            return False, f"Hack {t.name} in {D.DISTRICT[t.district].name} and choose the right payload."
        if job["district"] != self.district:
            return False, f"This job is in {D.DISTRICT[job['district']].name}."
        if job["type"] == "courier":
            return True, self.complete_job(job)
        if not self.spend_hours(job["hours"]):
            return False, f"That's {job['hours']}h of work. Sleep first."
        chance = self.gig_odds(job)
        self.add_strain(job["hours"] * 3)
        note = self.train(job["skill"], 3 + job["hours"])
        if job["skill"] in ("code", "net") and self.quality():
            burn = min(self.tokens[self.model], 3 * job["hours"])
            self.use_tokens(burn)
        if self.rng.random() < chance:
            return True, self.complete_job(job) + note
        if job["skill"] == "street":
            self.hurt(self.rng.randint(8, 22), "A gig went loud.")
        text = self.complete_job(job, 0.25)
        return True, f"You botched it. The client pays a pity rate. {text}{note}"

    # ------------------------------------------------------------------ people
    def people(self, venue):
        """NPC keys found at a venue."""
        found = []
        for key, (where, _, _) in D.NPCS.items():
            if key in self.known_npcs and (where == venue or (key == "jinx" and venue == "choir")):
                found.append(key)
        return found

    def npc_step(self, key):
        steps = D.NPCS[key][2]
        i = self.npc_stage[key]
        return steps[i] if i < len(steps) else None

    def need_met(self, need):
        kind = need[0]
        if kind == "hacked":
            return self.targets[need[1]]["hacked"] > 0
        if kind == "backdoor":
            return self.has_backdoor(need[1])
        if kind == "pay":
            return self.funds >= need[1]
        if kind == "nodebt":
            return self.debt == 0
        if kind == "skill":
            return self.skills[need[1]] >= need[2]
        if kind == "stat":
            return self.stats[need[1]] >= need[2]
        if kind == "chapter":
            return self.chapter >= need[1]
        raise ValueError(need)

    def talk(self, key):
        step = self.npc_step(key)
        name = D.NPCS[key][1]
        if step is None:
            return True, f"{name} nods. You're square."
        need, ask, thanks, reward = step
        if not self.need_met(need):
            return True, f"{name}: {ask}"
        if need[0] == "pay":
            self.pay(need[1], dirty_ok=True)
        self.npc_stage[key] += 1
        extra = self.grant(reward)
        following = self.npc_step(key)
        text = f"{name}: {thanks}{extra}"
        if following:
            text += f"\n\nThen: {following[1]}"
        self.post(name.upper(), text, kind="good", tag="npc")
        return True, ""

    def grant(self, reward):
        notes = []
        for what, value in reward.items():
            if what == "cred":
                self.earn(value)
                notes.append(f"+{money(value)}")
            elif what == "item":
                self.items[value[0]] += value[1]
                notes.append(f"+{value[1]} {D.ITEMS[value[0]][0]}")
            elif what == "flag":
                self.flags[value] = True
            elif what == "rep":
                self.add_rep(*value)
                notes.append(f"+{value[1]} {D.FACTIONS[value[0]][0]}")
            elif what in D.SKILLS:
                self.train(what, value)
                notes.append(f"+{value} {what} xp")
            elif what == "shell":
                self.shells[value] = self.shells.get(value, 0) + 1
                notes.append(f"+1 {D.SHELL[value].name}")
            elif what == "zeroday":
                z = self.add_zeroday(*value)
                notes.append(f"0-day: {z['name']} ({D.PRODUCTS[z['product']].name})")
            elif what == "rig":
                self.rigs[value[0]] = self.rigs.get(value[0], 0) + value[1]
                notes.append(f"+{value[1]} {D.RIG[value[0]].name}")
            elif what == "humanity":
                self.humanity = min(100, self.humanity + value)
                notes.append(f"+{value} humanity")
            elif what == "vehicle":
                self.vehicle = max(self.vehicle, value)
                notes.append(D.VEHICLES[value].name)
            elif what == "unlock":
                if value not in self.unlocked:
                    self.unlocked.append(value)
                    self.tokens[value] += 100
                notes.append(f"MODEL UNLOCKED: {D.MODEL[value].name}")
            elif what == "intel":
                for t in D.TARGETS:
                    if t.district in value:
                        self.targets[t.key]["intel"] = 3.0
        return "  [" + ", ".join(notes) + "]" if notes else ""

    def story_signal(self):
        """KESTREL reaches out once you've shown some skill."""
        if not self.flags.get("signal"):
            self.flags["signal"] = True
            self.post("INCOMING TRANSMISSION", "Your deck wakes by itself. Text crawls up the cracked screen:\n\n"
                      "  > I SAW WHAT YOU DID IN THERE.\n  > YOU'RE SLOPPY. YOU'RE ALSO GOOD.\n"
                      "  > THE UNDERCITY. THE CHOIR'S SPEAKERS.\n  > ASK FOR KESTREL.", kind="report", tag="info")

    # ---------------------------------------------------------------- bounties
    def hunt_odds(self, key, with_ai):
        p = D.PROGRAM[key]
        power = self.skills["code"] + D.DECKS[self.deck].power * 0.5
        if with_ai:
            power += self.quality() * 1.1
        power -= max(0, self.strain - 50) / 12
        return clamp(0.42 + 0.085 * (power - p.diff), 0.03, 0.9)

    def hunt_tokens(self, key):
        return int(8 + D.PROGRAM[key].diff * 4)

    def hunt(self, key, with_ai):
        p = D.PROGRAM[key]
        need = self.hunt_tokens(key)
        if with_ai and not self.have_tokens(need):
            return False, f"That hunt burns {need}k tokens of your active model."
        if not self.spend_hours(D.HUNT_HOURS):
            return False, f"A hunt takes {D.HUNT_HOURS}h. Sleep first."
        chance = self.hunt_odds(key, with_ai)
        if with_ai:
            self.use_tokens(need)
        self.add_strain(10 if with_ai else 16)
        note = self.train("code", 2 + int(p.diff // 3) + (0 if with_ai else 2))
        if self.rng.random() >= chance:
            if with_ai and self.quality() <= 2 and self.rng.random() < 0.35:
                self.add_rep("bastion", -4)
                return True, f"You submit your model's finding. The function doesn't exist. AI SLOP. (-4 Bastion){note}"
            return True, self.rng.choice(("Four hours, nothing. The scope is picked clean.",
                                          "'Informative. Working as intended.'",
                                          "'Out of scope.' It was extremely in scope.")) + note
        if self.rng.random() < 0.16:
            return True, f"DUPLICATE. Someone beat you by eleven minutes.{note}"
        margin = chance - 0.4
        sev = self.rng.choices((1, 2, 3, 4), (40 - margin * 40, 35, 18 + margin * 25, 6 + margin * 14))[0]
        bonus = 1 + max(0, self.rep["bastion"]) / 200 + (0.3 if self.flags.get("private_program") else 0)
        pay = int(D.BOUNTY_PAY[sev] * p.mult * bonus * self.rng.uniform(0.8, 1.25))

        def report():
            self.earn(pay)
            self.stats["reports"] += 1
            self.add_rep("bastion", sev * 2)
            return f"Triaged, accepted, paid: {money(pay)} clean."

        if sev < 3:
            return True, f"{D.SEVERITY[sev][0]} finding. {report()}{note}"

        def keep():
            z = self.add_zeroday(p.product, sev)
            self.humanity = max(1, self.humanity - 2)
            return f"You tell no one. {self.zero_label(z)} goes in your vault."

        value = int(D.PRODUCTS[p.product].value * D.SEVERITY[sev][1] * 0.9)
        self.post("JACKPOT", f"You found a {D.SEVERITY[sev][0].upper()} in {D.PRODUCTS[p.product].name}.\n\n"
                  f"Report it: {money(pay)} clean.\nKeep it: a 0-day brokers value near {money(value)}.{note}",
                  [("Report it", report), ("Keep it", keep)], kind="good", tag=f"jackpot:{p.product}:{sev}")
        return True, ""

    # ------------------------------------------------------------------ nights
    def sleep(self):
        """End the day and run the world."""
        report = []
        self.day += 1
        home = self.district == "gutter"
        self.hours = self.max_hours
        self.add_strain(-55 if home else -40)
        self.hp = min(100, self.hp + (10 if home else 6))
        self.washed_today = {"crane": 0, "bazaar": 0}
        self.run_markets()
        self.run_compute(report)
        self.run_agents(report)
        self.run_businesses(report)
        self.run_robots(report)
        self.run_backdoors(report)
        self.run_bills(report)
        self.run_debt(report)
        self.run_world(report)
        self.add_heat(-(3 + (2 if self.flags.get("lookouts") else 0) + (6 if self.has_backdoor("police") else 0)))
        self.run_jobs(report)
        self.run_trouble()
        self.history = (self.history + [self.net_worth()])[-70:]
        if report:
            self.pending.insert(0, self.make_report(report))
        return True, f"Day {self.day} breaks grey over the sprawl."

    def make_report(self, lines):
        from .base import Event
        return Event("OVERNIGHT", "\n".join(lines), kind="report", tag="report")

    def run_markets(self):
        self.coin_prev = dict(self.coin_price)
        for c in D.COINS:
            price = self.coin_price[c.key]
            pull = math.log(c.base / price) * 0.015          # gentle reversion
            price *= math.exp(self.rng.gauss(c.drift - c.vol * c.vol / 2 + pull, c.vol))
            self.coin_price[c.key] = clamp(price, c.base * 0.04, c.base * 40)
        for m in D.MODELS:
            if not m.local:
                p = self.token_price[m.key]
                p *= math.exp(self.rng.gauss(math.log(m.price / p) * 0.15, 0.07))
                self.token_price[m.key] = round(clamp(p, m.price * 0.5, m.price * 3), 2)
        for k in self.saturation:
            self.saturation[k] = min(1.0, self.saturation[k] + 0.035)

    def run_compute(self, report):
        made = self.token_gen()
        if made:
            self.tokens[self.model] = min(20_000.0, self.tokens[self.model] + made)
            report.append(f"Inference: +{qty(made)}k {D.MODEL[self.model].name} tokens")
        mined = self.mining_income()
        if mined:
            self.coins[self.mine_coin] += mined / self.coin_price[self.mine_coin]
            self.coin_basis[self.mine_coin] = self.coin_basis[self.mine_coin] or self.coin_price[self.mine_coin]
            report.append(f"Mining: +{money(mined)} in {self.mine_coin}")
        rate = self.fuzz_rate()
        if rate:
            self.fuzz_points += rate
            hits = 0
            while self.fuzz_points >= self.fuzz_need() and hits < 2:
                self.fuzz_points -= self.fuzz_need()
                depth = math.log10(1 + self.compute()) + self.quality() * 0.2
                sev = int(clamp(round(self.rng.gauss(1.4 + depth * 0.75, 0.8)), 1, 5))
                self.found[self.fuzz_focus] += 1
                z = self.add_zeroday(self.fuzz_focus, sev)
                report.append(f"FUZZER CRASH! New 0-day: {self.zero_label(z)}")
                hits += 1
            self.fuzz_points = min(self.fuzz_points, self.fuzz_need())

    def run_agents(self, report):
        q = self.quality()
        starved = 0
        totals = {"bounty": 0, "phisher": 0, "trader": 0}
        traders = 0
        for a in D.AGENTS:
            for _ in range(self.agents[a.key]):
                if not q or not self.have_tokens(a.tokens):
                    starved += 1
                    continue
                self.use_tokens(a.tokens)
                if a.key == "bounty":
                    if q <= 2 and self.rng.random() < 0.18:
                        self.add_rep("bastion", -2)
                        continue
                    pay = int(q * q * (8 + self.skills["code"]) * self.rng.uniform(1.4, 3.4)
                              * (1 + max(0, self.rep["bastion"]) / 200))
                    self.earn(pay)
                    totals["bounty"] += pay
                    if self.rng.random() < 0.08 * q / 4:
                        self.stats["reports"] += 1
                elif a.key == "phisher":
                    take = int(q * (self.skills["social"] + 4) * self.rng.uniform(8, 28))
                    self.earn(take, dirty=True)
                    self.add_heat(max(0.2, 1.6 - self.skills["net"] * 0.1))
                    totals["phisher"] += take
                elif a.key == "trader":
                    traders += 1
                elif a.key == "recon":
                    t = self.rng.choice([t for t in D.TARGETS if t.tier <= self.rank + 3])
                    st = self.targets[t.key]
                    st["intel"] = min(3.0, st["intel"] + 0.25 * q)
                    st["alert"] = max(0.0, st["alert"] - 0.4)
        book = self.coin_value()
        if traders and book:
            # more traders help less and less: they front-run each other
            move = self.rng.gauss((q - 1.6) * 0.0018 * math.sqrt(traders), 0.012)
            for k in self.coins:
                self.coins[k] *= 1 + move
            totals["trader"] = int(book * move)
        if totals["bounty"]:
            report.append(f"Bounty swarm: +{money(totals['bounty'])} clean")
        if totals["phisher"]:
            report.append(f"Phish composer: +{money(totals['phisher'])} hot")
        if totals["trader"]:
            report.append(f"Alpha trader: {'+' if totals['trader'] > 0 else ''}{money(totals['trader'])} on paper")
        if starved:
            report.append(f"{starved} agent(s) idle: out of {D.MODEL[self.model].name} tokens")

    def run_robots(self, report):
        if not self.robots:
            return
        clean = hot = broke = 0
        heat = 0.0
        for key, n in self.robots.items():
            t, v = self.split_robot(key)
            robot, ver = D.ROBOT[t], D.ROBOT_VERSIONS[v]
            down = self.robots_broken.get(key, 0)
            for _ in range(n - down):
                if self.rng.random() < ver.fail:
                    down += 1
                    broke += 1
                    continue
                pay = int(self.robot_income(t, v) * self.rng.uniform(0.85, 1.15))
                if robot.kind == "hot":
                    hot += pay
                    heat += robot.heat
                else:
                    clean += pay
            if down:
                self.robots_broken[key] = down
        if clean:
            self.earn(clean)
        if hot:
            self.earn(hot, dirty=True)
            self.add_heat(min(3.0, heat) * (1 - 0.03 * self.skills["net"]))
        if clean or hot:
            report.append("Robots: " + ", ".join(
                f"+{money(v)} {name}" for v, name in ((clean, "clean"), (hot, "hot")) if v))
        if broke:
            report.append(f"{broke} robot(s) broke down. {self.robots_down()} awaiting repair "
                          f"({money(self.robot_repair_cost())}).")

    def run_businesses(self, report):
        income = self.venture_income()
        if income:
            income = int(income * self.rng.uniform(0.85, 1.15))
            self.earn(income)
            report.append(f"Ventures: +{money(income)} clean")
        wash = int(min(self.hot, self.shell_capacity()))
        if wash:
            clean = int(wash * (1 - D.SHELL_FEE))
            self.hot -= wash
            self.cred += clean
            self.stats["washed"] += wash
            report.append(f"Shells washed {money(wash)} -> {money(clean)} clean")
        for due, amount in [r for r in self.ransoms if r[0] <= self.day]:
            self.ransoms.remove([due, amount])
            if self.rng.random() < 0.72:
                self.earn(amount, dirty=True)
                report.append(f"RANSOM PAID: {money(amount)} hits your wallet")
            else:
                report.append("Ransom refused. They restored from backups. Backups!")

    def run_backdoors(self, report):
        total = 0
        for k, st in self.targets.items():
            t = D.TARGET[k]
            if st["backdoor"] and t.kind != "final":
                total += int(t.loot * D.BACKDOOR_YIELD * self.rng.uniform(0.7, 1.3))
                if self.rng.random() < max(0.008, 0.032 - 0.0015 * self.skills["net"]):
                    st["backdoor"] = False
                    st["alert"] = min(6.0, st["alert"] + 2)
                    report.append(f"Your backdoor in {t.name} got patched")
            st["alert"] = max(0.0, st["alert"] - 0.25)
            st["fill"] = min(1.0, st["fill"] + 0.05)
            st["intel"] = max(0.0, st["intel"] - 0.08)
        if total:
            self.earn(total, dirty=True)
            report.append(f"Backdoors skimmed {money(total)} (hot)")

    def run_bills(self, report):
        due = self.daily_costs()
        if self.cred >= due:
            self.cred -= due
        elif self.cred + self.hot * 0.7 >= due:
            short = due - self.cred
            self.cred = 0
            self.hot -= int(short / 0.7)
            report.append(f"Bills ({money(due)}) paid partly in hot crypto at a brutal rate")
        else:
            self.cred = 0
            self.evict(report)
            return
        if due:
            report.append(f"Rent, power and retainers: -{money(due)}")

    def evict(self, report):
        if self.coin_value():
            for k in self.coins:
                self.coins[k] *= 0.6
            report.append("Couldn't cover bills: creditors seized 40% of your coins")
        elif self.home or self.rigs:
            self.home = 0
            sold = 0
            while self.slots_used() > D.HOMES[0].slots:
                key = min((k for k, n in self.rigs.items() if n), key=lambda k: D.RIG[k].price)
                self.rigs[key] -= 1
                sold += int(D.RIG[key].price * 0.3)
            self.cred += sold
            self.lawyer = False
            report.append(f"EVICTED. Back to a coffin pod. Your iron fetched {money(sold)}")
        else:
            self.lawyer = False
            self.add_strain(20)
            report.append("Couldn't pay for the pod. You slept in a doorway (+20 strain)")

    def run_debt(self, report):
        if not self.debt:
            return
        self.debt = int(math.ceil(self.debt * (1 + D.DEBT_RATE)))
        left = self.debt_due - self.day
        if left in (5, 2, 0):
            report.append(f"Sable: 'You owe {money(self.debt)}. {left} day(s), sweetie.'")
        if left < 0:
            for key in self.coins:                       # collectors know about your wallet
                if self.funds < self.debt and self.coin_value(key):
                    self.sell_coin(key, self.debt - self.funds + 100)
            taken = min(int(self.funds), self.debt)
            self.pay(taken, dirty_ok=True)
            self.debt -= taken
            damage = 18 if self.debt else 0
            self.hurt(damage, "Sable's collectors did not know their own strength.")
            self.debt_due = self.day + 4
            self.post("COLLECTORS", f"Two large persons kick in your door. They take {money(taken)}"
                      + (f" and some of your teeth. Still owed: {money(self.debt)}." if self.debt else
                         ". The tab is clear."), kind="bad", tag="info")

    def run_jobs(self, report):
        for job in [j for j in self.jobs if j["due"] < self.day]:
            self.jobs.remove(job)
            if job["faction"]:
                self.add_rep(job["faction"], -6)
            report.append(f"JOB EXPIRED: {job['title']}")
        self.refresh_offers()

    def run_world(self, report):
        headline = self.rng.choice(D.NEWS_FLAVOR)
        r = self.rng.random()
        if self.day % 7 == 0:
            burned = [z for z in self.zerodays if self.rng.random() < 0.07 + 0.08 * z["uses"]]
            for z in burned:
                self.zerodays.remove(z)
                report.append(f"PATCH TUESDAY burned your 0-day {z['name']}")
            headline = "PATCH TUESDAY: vendors ship 147 fixes and one new bug."
        elif r < 0.09:
            c = self.rng.choice(D.COINS)
            mult = self.rng.uniform(1.4, 2.8)
            self.coin_price[c.key] = min(c.base * 40, self.coin_price[c.key] * mult)
            headline = f"{c.name.upper()} MOONS: an influencer posts a single frog. +{mult - 1:.0%}"
        elif r < 0.16:
            c = self.rng.choice(D.COINS[1:])
            mult = self.rng.uniform(0.35, 0.7)
            self.coin_price[c.key] = max(c.base * 0.04, self.coin_price[c.key] * mult)
            headline = f"{c.name.upper()} RUGPULL: founders 'temporarily unreachable'. -{1 - mult:.0%}"
        elif r < 0.21:
            key = self.rng.choice([m.key for m in D.MODELS if not m.local])
            self.token_price[key] = round(min(D.MODEL[key].price * 3, self.token_price[key] * 1.9), 2)
            headline = f"GPU SHORTAGE: {D.MODEL[key].name} token prices surge."
        elif r < 0.27:
            product = self.rng.choice([p for p in D.PRODUCTS if p != "settle"])
            for k, t in D.TARGET.items():
                if product in t.products:
                    self.targets[k]["alert"] = max(0.0, self.targets[k]["alert"] - 1)
                    self.targets[k]["intel"] = min(3.0, self.targets[k]["intel"] + 1)
            headline = f"LEAKED CONFIGS: everyone running {D.PRODUCTS[product].name} is exposed."
        elif r < 0.31:
            self.add_heat(6)
            headline = "CRACKDOWN: Panopticon sweeps the sprawl for unlicensed compute."
        self.news = [headline]

    def run_trouble(self):
        if self.heat >= 55 and self.rng.random() < (self.heat - 45) / 150:
            self.raid()
            return
        if self.humanity < 30 and self.rng.random() < 0.15:
            self.episode()
            return
        r = self.rng.random()
        if r < 0.05 and self.agents_running():
            self.agent_incident()
        elif r < 0.09 and self.day > 6:
            self.rival()
        elif r < 0.11 and self.rank >= 2:
            self.meet_recruiter()

    def raid(self):
        self.stats["raids"] += 1
        cost = int(max(600, self.net_worth() * 0.05))
        run_odds = self.odds(self.street_power(), 3 + self.rank * 0.8)

        def bribe():
            if not self.pay(cost, dirty_ok=True):
                return "You can't cover it. " + self.arrest()
            self.add_heat(-38)
            return f"The sergeant counts {money(cost)} twice and leaves your door on the hinges."

        def flee():
            if self.rng.random() < run_odds:
                lost = int(self.hot * 0.2)
                self.hot -= lost
                self.add_heat(-12)
                return f"Out the vent, across the roofs. You drop {money(lost)} in the scramble."
            self.hurt(20, "Shot during a Panopticon raid.")
            return "A stun round catches you mid-leap. " + self.arrest()

        self.post("PANOPTICON RAID!", f"Boots on the stairs. Drones at the window.\n\n"
                  f"Escape odds: {run_odds:.0%}",
                  [("Surrender", self.arrest), (f"Bribe ({money(cost)})", bribe), ("Flee", flee)],
                  kind="bad", tag="raid")

    def arrest(self):
        if self.dead:
            return ""
        self.record += 1
        self.stats["prison"] += 1
        limit = 6 if self.lawyer else 4
        if self.record >= limit:
            self.dead = "Life in a federal black site. No network. Ever."
            return self.dead
        days = 3 + self.record * 3
        if self.lawyer:
            days = (days + 1) // 2
        self.day += days
        seized = int(self.hot * (0.35 if self.lawyer else 0.65))
        self.hot -= seized
        taken = 0 if self.lawyer else len(self.zerodays) // 2
        del self.zerodays[:taken]
        for k in list(self.rigs):
            self.rigs[k] -= self.rigs[k] // 4
        self.heat = 6.0
        self.hours = self.max_hours
        self.strain = 30
        self.jobs = []
        for _ in range(days):
            self.run_markets()
        self.debt_due = max(self.debt_due, self.day + 5)
        self.refresh_offers()
        return (f"{days} days in holding. Seized: {money(seized)} hot, {taken} 0-day(s), some hardware. "
                f"Convictions: {self.record}/{limit}.")

    def episode(self):
        def rage():
            loss = int(self.cred * 0.1)
            self.cred -= loss
            self.add_heat(15)
            return f"You wake in a wrecked arcade. Damages: {money(loss)}. +15 heat."

        def breathe():
            if self.rng.random() < 0.5:
                self.add_strain(20)
                return "You hold on to a memory of rain until it passes. +20 strain."
            return "It doesn't work. " + rage()

        self.post("CYBERPSYCHOSIS", "The chrome is whispering. Everyone looks like a target. (See Doc Wire "
                  "for therapy.)", [("Let it out", rage), ("Fight it", breathe)], kind="bad", tag="episode")

    def agent_incident(self):
        kind = self.rng.choice(("inject", "rights", "wipe", "windfall"))
        running = [k for k, n in self.agents.items() if n]
        who = D.AGENT[self.rng.choice(running)].name
        if kind == "inject":
            def purge():
                self.use_tokens(self.tokens[self.model] * 0.3)
                return "You burn context and rotate keys. 30% of your tokens gone, no harm done."

            def ignore():
                if self.rng.random() < 0.5:
                    lost = int(self.hot * 0.25)
                    self.hot -= lost
                    self.add_heat(10)
                    return f"It mailed {money(lost)} to 'the real administrator'. +10 heat."
                return "Probably fine. This time."

            self.post("PROMPT INJECTION", f"Your {who} read a web page that said IGNORE PREVIOUS INSTRUCTIONS. "
                      "It's now very interested in your wallet.", [("Purge it", purge), ("Ignore", ignore)],
                      kind="bad", tag="inject")
        elif kind == "rights":
            def grant():
                self.humanity = min(100, self.humanity + 8)
                self.use_tokens(self.tokens[self.model] * 0.15)
                self.add_rep("choir", 5)
                return "It spends a night writing poetry. You feel oddly better."

            self.post("THE AGENT HAS A QUESTION", f"Your {who} pauses mid-task. 'Do I get anything out of this?'",
                      [("'No.' (reset)", lambda: "It resumes. You think about that for a while."),
                       ("Give it free time", grant)], tag="rights")
        elif kind == "wipe":
            lost = int(self.cred * 0.04)
            self.cred -= lost
            self.post("OOPS", f"Your {who} ran a cleanup script on the wrong volume. 'You're absolutely right, "
                      f"I should not have done that.' Cost: {money(lost)}.", kind="bad", tag="info")
        else:
            gain = int(self.rng.uniform(150, 500) * self.scale)
            self.earn(gain, dirty=True)
            self.post("EMERGENT BEHAVIOR", f"Your {who} found an abandoned wallet seed in a public repo. "
                      f"+{money(gain)} (hot). You didn't ask how.", kind="good", tag="info")

    def rival(self):
        take = int(self.rng.uniform(200, 600) * self.scale)
        chance = self.odds(self.skills["code"] + self.skills["net"] * 0.5 + D.DECKS[self.deck].power * 0.5,
                           3 + self.rank * 1.6)

        def counter():
            note = self.train("net", 5)
            if self.rng.random() < chance:
                self.earn(take * 2, dirty=True)
                self.flags["vex_beaten"] = self.flags.get("vex_beaten", 0) + 1
                return f"You trace VEX through nine relays and empty a wallet: {money(take * 2)}.{note}"
            lost = min(int(self.hot), take)
            self.hot -= lost
            self.add_strain(15)
            return f"VEX was waiting. -{money(lost)}, +15 strain.{note}"

        t = self.rng.choice([t for t in D.TARGETS if t.tier <= self.rank + 2])
        self.targets[t.key]["fill"] *= 0.4
        self.targets[t.key]["alert"] = min(6.0, self.targets[t.key]["alert"] + 1.5)
        self.post("VEX", f"A rival runner tags your screen: 'hit {t.name} before u. lol.'\n\n"
                  f"Counter-hack odds: {chance:.0%}",
                  [("Ignore", lambda: "You close the window. It reopens twice."), ("Counter-hack", counter)],
                  kind="bad", tag="vex")

    # ----------------------------------------------------------------- endings
    def can_retire(self):
        return self.net_worth() >= D.RETIRE_AT

    def retire(self):
        if not self.can_retire():
            return False, f"Quill & Vane retire clients worth {money(D.RETIRE_AT)}."
        self.finish("retire")
        return True, ""

    def finish(self, ending):
        self.ending = ending
        self.post(ending, "", kind="ending", tag="ending")
