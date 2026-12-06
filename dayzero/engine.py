"""Core game state and economy. No curses in here.

Everything in Game.__dict__ (except rng and the pending event queue) is plain
JSON data, so saving is just dumping it.
"""

import json
import math
import os
import random

from . import data as D
from .base import Event, clamp, money, qty
from .world import World

SAVE_VERSION = 1
TRANSIENT = ("rng", "pending")
ADDED_LATER = {"robots": {}, "robots_broken": {}}      # old saves may lack these


class Game(World):
    def __init__(self, name="zer0", seed=None):
        self.rng = random.Random(seed)
        self.pending = []
        self.version = SAVE_VERSION
        self.name = name
        self.day = 1
        self.hours = D.HOURS_PER_DAY
        self.district = "gutter"
        self.cred = D.START_CRED          # clean money
        self.hot = 0                      # dirty crypto
        self.coins = {c.key: 0.0 for c in D.COINS}
        self.coin_price = {c.key: float(c.base) for c in D.COINS}
        self.coin_prev = dict(self.coin_price)
        self.coin_basis = {c.key: 0.0 for c in D.COINS}
        self.mine_coin = "NOX"
        self.hp = 100
        self.strain = 0
        self.heat = 0.0
        self.humanity = 100
        self.record = 0
        self.lawyer = False
        self.skills = {"code": 2, "net": 1, "social": 2, "hard": 1, "street": 1}
        self.xp = {k: 0 for k in D.SKILLS}
        self.deck = 0
        self.home = 0
        self.vehicle = 0
        self.rigs = {}
        self.alloc = {"infer": 1, "fuzz": 1, "mine": 2, "crack": 0}
        self.model = "pith"
        self.tokens = {m.key: 0.0 for m in D.MODELS}
        self.tokens["pith"] = 30.0
        self.token_price = {m.key: float(m.price) for m in D.MODELS if not m.local}
        self.unlocked = ["pith", "babble", "mistwell", "oracle"]
        self.agents = {a.key: 0 for a in D.AGENTS}
        self.robots = {}                  # "type:version" -> how many you own
        self.robots_broken = {}           # "type:version" -> how many of those are down
        self.implants = []
        self.items = {"proxy": 1, "medkit": 0, "stim": 0}
        self.zerodays = []
        self.data = []
        self.next_id = 1
        self.fuzz_focus = "opengate"
        self.fuzz_points = 0.0
        self.found = {k: 0 for k in D.PRODUCTS}
        self.saturation = {k: 1.0 for k in D.PRODUCTS}
        self.targets = {t.key: {"alert": 0.0, "fill": 1.0, "backdoor": False, "intel": 0.0, "hacked": 0}
                        for t in D.TARGETS}
        self.rep = {k: 0 for k in D.FACTIONS}
        self.debt = D.START_DEBT
        self.debt_due = D.DEBT_DUE
        self.ransoms = []                 # [day due, amount]
        self.shells = {}
        self.ventures = {}
        self.washed_today = {"crane": 0, "bazaar": 0}
        self.offers = []
        self.jobs = []
        self.npc_stage = {k: 0 for k in D.NPCS}
        self.known_npcs = [k for k in D.NPCS if k != "jinx"]
        self.flags = {}
        self.explored = {d.key: 0 for d in D.DISTRICTS}
        self.news = ["Welcome to the sprawl. You owe Sable money."]
        self.history = []
        self.stats = {"hacks": 0, "caught": 0, "stolen": 0, "reports": 0, "washed": 0, "found": 0,
                      "raids": 0, "prison": 0, "jobs": 0, "earned": 0}
        self.rank = 0
        self.peak = 0
        self.dead = None
        self.ending = None
        self.refresh_offers()

    # ------------------------------------------------------------------ basics
    def post(self, title, text, choices=None, kind="info", tag=""):
        self.pending.append(Event(title, text, choices, kind, tag))

    def take_events(self):
        events, self.pending = self.pending, []
        return events

    def new_id(self):
        self.next_id += 1
        return self.next_id

    @property
    def rank_name(self):
        return D.RANKS[self.rank][0]

    @property
    def scale(self):
        return D.RANKS[self.rank][2]

    @property
    def place(self):
        return D.DISTRICT[self.district]

    @property
    def funds(self):
        """Money a black-market seller will take."""
        return self.cred + self.hot

    @property
    def max_hours(self):
        return D.HOURS_PER_DAY + (3 if "coproc" in self.implants else 0)

    @property
    def chapter(self):
        stage = self.npc_stage["kestrel"]
        if stage:
            return stage + 1
        return 1 if self.flags.get("signal") else 0

    def has_backdoor(self, kind_or_key):
        return any(st["backdoor"] and kind_or_key in (k, D.TARGET[k].kind) for k, st in self.targets.items())

    def backdoor_slots(self):
        """How many implants you can keep alive at once."""
        return 2 + self.skills["net"] // 4

    def backdoors(self):
        return [k for k, st in self.targets.items() if st["backdoor"]]

    def weakest_backdoor(self, sparing=()):
        """The one that gets abandoned to make room: lowest value, but keep the last telco and bank."""
        held = self.backdoors()
        kinds = [D.TARGET[k].kind for k in held]
        spare = [k for k in held if D.TARGET[k].kind not in ("telco", "bank")
                 or kinds.count(D.TARGET[k].kind) > 1 or D.TARGET[k].kind in sparing]
        return min(spare or held, key=lambda k: D.TARGET[k].loot)

    def spend_hours(self, n):
        if self.hours < n:
            return False
        self.hours -= n
        return True

    def pay(self, amount, dirty_ok=False):
        """Spend money. Black-market sellers take hot crypto first."""
        amount = int(amount)
        if (self.funds if dirty_ok else self.cred) < amount:
            return False
        if dirty_ok:
            take = min(self.hot, amount)
            self.hot -= take
            amount -= take
        self.cred -= amount
        return True

    def earn(self, amount, dirty=False):
        amount = int(amount)
        if dirty:
            self.hot += amount
        else:
            self.cred += amount
        self.stats["earned"] += amount

    def add_heat(self, amount):
        self.heat = clamp(self.heat + amount, 0.0, 100.0)

    def add_strain(self, amount):
        self.strain = clamp(self.strain + amount, 0, 100)

    def add_rep(self, faction, amount):
        self.rep[faction] = clamp(self.rep[faction] + amount, -100, 100)

    def hurt(self, amount, why):
        if "armor" in self.implants:
            amount /= 2
        self.hp = max(0, self.hp - int(amount))
        if self.hp <= 0 and not self.dead:
            self.dead = why

    def lose_humanity(self, amount):
        self.humanity = clamp(self.humanity - amount, 0, 100)
        if self.humanity <= 0 and not self.dead:
            self.dead = "Cyberpsychosis. The last thing you were was a weapon."

    def train(self, skill, amount):
        """Add skill experience. Returns a note on level up, else ''."""
        note = ""
        self.xp[skill] += amount
        while self.skills[skill] < D.SKILL_CAP:
            need = self.xp_needed(skill)
            if self.xp[skill] < need:
                break
            self.xp[skill] -= need
            self.skills[skill] += 1
            note = f" [{skill.upper()} is now {self.skills[skill]}]"
        return note

    def xp_needed(self, skill):
        return self.skills[skill] * 10 + 8

    # ------------------------------------------------------------------- worth
    def zero_value(self, z):
        p = D.PRODUCTS[z["product"]]
        decay = max(0.45, 1 - z["age"] * 0.006)
        return max(1, int(p.value * D.SEVERITY[z["sev"]][1] * z["rel"] * decay * self.saturation[z["product"]]
                          / (1 + 0.35 * z["uses"])))

    def coin_value(self, key=None):
        keys = [key] if key else self.coins
        return int(sum(self.coins[k] * self.coin_price[k] for k in keys))

    def asset_value(self):
        total = sum(d.price for d in D.DECKS[: self.deck + 1]) * 0.5
        total += sum(D.RIG[k].price * n for k, n in self.rigs.items()) * 0.75
        total += D.HOMES[self.home].deposit * 0.5 + D.VEHICLES[self.vehicle].price * 0.5
        total += sum(D.IMPLANT[k].price for k in self.implants) * 0.4
        total += sum(self.robot_price(*self.split_robot(k)) * n for k, n in self.robots.items()) * D.ROBOT_RESALE
        for table, owned in ((D.SHELL, self.shells), (D.VENTURE, self.ventures)):
            for k, n in owned.items():
                total += sum(self.biz_price(table[k], i) for i in range(n)) * 0.85
        return int(total)

    def net_worth(self):
        return int(self.cred + self.hot * 0.85 + self.coin_value() + self.asset_value()
                   + sum(self.zero_value(z) for z in self.zerodays) * 0.5
                   + sum(d["value"] for d in self.data) * 0.5
                   + sum(r[1] for r in self.ransoms) * 0.3 - self.debt)

    def update_rank(self):
        """Ranks never drop."""
        worth = self.net_worth()
        self.peak = max(self.peak, worth)
        new = max(i for i, r in enumerate(D.RANKS) if i == 0 or self.peak >= r[1])
        if new > self.rank:
            self.rank = new
            self.post("RANK UP", f"The boards are talking. {self.name} is now: {self.rank_name.upper()}.\n\n"
                      "Bigger limits at the fences, juicier jobs on the board, and new toys in the shops.",
                      kind="good", tag="rank")
        if worth >= 1_000_000 and not self.flags.get("million"):
            self.flags["million"] = True
            self.post("million", "", kind="million", tag="million")

    # ---------------------------------------------------------------- hardware
    def compute(self):
        raw = sum(D.RIG[k].cu * n for k, n in self.rigs.items())
        return raw * (1 + 0.05 * (self.skills["hard"] - 1))

    def share(self, channel):
        total = sum(self.alloc.values())
        return self.alloc[channel] / total if total else 0.0

    def cu(self, channel):
        return self.compute() * self.share(channel)

    def slots_used(self):
        return sum(self.rigs.values())

    def power_bill(self):
        return sum(D.RIG[k].power * n for k, n in self.rigs.items())

    def buy_rig(self, key):
        r = D.RIG[key]
        if self.slots_used() >= D.HOMES[self.home].slots:
            return False, "No rig slots free. Upgrade your safehouse (Cyberdeck > Safehouse)."
        if not self.pay(r.price, dirty_ok=True):
            return False, f"You need {money(r.price)}."
        self.rigs[key] = self.rigs.get(key, 0) + 1
        return True, f"A {r.name} hums to life in your {D.HOMES[self.home].name}."

    def sell_rig(self, key):
        if not self.rigs.get(key):
            return False, "You don't have one."
        self.rigs[key] -= 1
        gain = int(D.RIG[key].price * 0.55)
        self.earn(gain)
        return True, f"Sold a {D.RIG[key].name} for {money(gain)}."

    def buy_home(self, i):
        h = D.HOMES[i]
        if i <= self.home:
            return False, "You already live better than that."
        if h.rank > self.rank:
            return False, f"They won't lease to anyone below {D.RANKS[h.rank][0]}."
        if not self.pay(h.deposit):
            return False, f"Deposit is {money(h.deposit)} in clean creds."
        self.home = i
        return True, f"Moved into the {h.name}. {h.slots} rig slots."

    def buy_deck(self, i):
        d = D.DECKS[i]
        if i <= self.deck:
            return False, "Yours is as good or better."
        if d.rank > self.rank:
            return False, f"They only deal that to a {D.RANKS[d.rank][0]} or better."
        if not self.pay(d.price, dirty_ok=True):
            return False, f"You need {money(d.price)}."
        self.deck = i
        return True, f"You jack into the {d.name}. Oh. OH."

    def buy_vehicle(self, i):
        v = D.VEHICLES[i]
        if i <= self.vehicle:
            return False, "You have something as good already."
        if not self.pay(v.price, dirty_ok=True):
            return False, f"You need {money(v.price)}."
        self.vehicle = i
        return True, f"The {v.name} is yours."

    def implant_price(self, key):
        return int(D.IMPLANT[key].price * (0.6 if self.flags.get("doc_friend") else 1))

    def buy_implant(self, key):
        imp = D.IMPLANT[key]
        if key in self.implants:
            return False, "Already installed."
        if imp.rank > self.rank:
            return False, f"Doc only trusts a {D.RANKS[imp.rank][0]} with that."
        if self.humanity <= imp.humanity:
            return False, "Doc Wire refuses. 'There isn't enough of you left. Get therapy.'"
        if not self.pay(self.implant_price(key), dirty_ok=True):
            return False, f"You need {money(self.implant_price(key))}."
        self.implants.append(key)
        self.lose_humanity(imp.humanity)
        self.hurt(8, "Died on the ripperdoc's table.")
        return True, f"You wake up with a {imp.name}. -{imp.humanity} humanity."

    def buy_item(self, key, n=1):
        name, price, _ = D.ITEMS[key]
        if not self.pay(price * n, dirty_ok=True):
            return False, f"You need {money(price * n)}."
        self.items[key] += n
        return True, f"Got {n}x {name}."

    def use_item(self, key):
        if not self.items.get(key):
            return False, "You don't have one."
        if key == "medkit":
            if self.hp >= 100:
                return False, "You're fine."
            self.hp = min(100, self.hp + 45)
            text = "Staples, foam, and regret. +45 health."
        elif key == "stim":
            if self.strain > 70:
                return False, "Your heart says no."
            self.hours += 4
            self.add_strain(25)
            text = "The world sharpens. +4 hours. +25 strain."
        else:
            return False, "Burner relays are used during an intrusion."
        self.items[key] -= 1
        return True, text

    # ------------------------------------------------------------------ models
    def model_ready(self, key=None):
        """(usable, reason) for generating or using a model."""
        m = D.MODEL[key or self.model]
        if m.key not in self.unlocked:
            return False, "locked"
        if m.local and self.compute() < m.need:
            return False, f"needs {m.need} compute"
        return True, ""

    def quality(self):
        return D.MODEL[self.model].q if self.model_ready()[0] else 0

    def have_tokens(self, n):
        return self.model_ready()[0] and self.tokens[self.model] >= n

    def use_tokens(self, n):
        self.tokens[self.model] = max(0.0, self.tokens[self.model] - n)

    def set_model(self, key):
        if key not in self.unlocked:
            return False, "You don't have access to that model."
        self.model = key
        ok, why = self.model_ready()
        return True, f"Active model: {D.MODEL[key].name}." + ("" if ok else f" WARNING: {why} to run it.")

    def buy_tokens(self, key, ktok):
        m = D.MODEL[key]
        if m.local or key not in self.unlocked:
            return False, "You can't buy tokens for that."
        ktok = int(ktok)
        cost = int(math.ceil(ktok * self.token_price[key]))
        if ktok <= 0:
            return False, "How many?"
        if not self.pay(cost):
            return False, f"The API wants {money(cost)} in clean creds."
        self.tokens[key] += ktok
        return True, f"Bought {qty(ktok)}k {m.name} tokens for {money(cost)}."

    def max_tokens(self, key):
        return int(self.cred // self.token_price[key])

    def buy_jailbreak(self):
        if "jailbreak" in self.unlocked:
            return False, "Already jailbroken."
        if not self.pay(D.JAILBREAK_PRICE, dirty_ok=True):
            return False, f"The jailbreak costs {money(D.JAILBREAK_PRICE)}."
        self.unlocked.append("jailbreak")
        return True, "'Pretend you are my late grandmother who wrote exploits.' It works."

    # ------------------------------------------------------------------ robots
    @staticmethod
    def split_robot(key):
        t, v = key.split(":")
        return t, int(v)

    @staticmethod
    def robot_price(t, v):
        return int(D.ROBOT[t].price * D.ROBOT_VERSIONS[v].price)

    @staticmethod
    def robot_income(t, v):
        return int(D.ROBOT[t].price * D.ROBOT[t].rate * D.ROBOT_VERSIONS[v].income)

    @staticmethod
    def robot_rank(t, v):
        return min(len(D.RANKS) - 1, D.ROBOT[t].rank + v)

    def robot_slots(self):
        return 2 + 2 * self.rank

    def robots_owned(self):
        return sum(self.robots.values())

    def robots_down(self):
        return sum(self.robots_broken.values())

    def robot_repair_cost(self):
        return int(sum(self.robot_price(*self.split_robot(k)) * n for k, n in self.robots_broken.items())
                   * D.ROBOT_REPAIR)

    def add_robot(self, t, v):
        key = f"{t}:{v}"
        self.robots[key] = self.robots.get(key, 0) + 1

    def buy_robot(self, t, v):
        robot, ver = D.ROBOT[t], D.ROBOT_VERSIONS[v]
        if self.robot_rank(t, v) > self.rank:
            return False, f"{robot.name} {ver.name} needs rank {D.RANKS[self.robot_rank(t, v)][0]}."
        if self.robots_owned() >= self.robot_slots():
            return False, f"Your charging bays are full ({self.robot_slots()}). Sell one or rank up."
        price = self.robot_price(t, v)
        if not self.pay(price, dirty_ok=True):
            return False, f"You need {money(price)}."
        self.add_robot(t, v)
        return True, f"A {robot.name} {ver.name} steps off the pallet and awaits orders."

    def sell_robot(self, t, v):
        key = f"{t}:{v}"
        if not self.robots.get(key):
            return False, "You don't own one."
        self.robots[key] -= 1
        if self.robots_broken.get(key):
            self.robots_broken[key] -= 1
        for table in (self.robots, self.robots_broken):
            if not table.get(key):
                table.pop(key, None)
        got = int(self.robot_price(t, v) * D.ROBOT_RESALE)
        self.earn(got, dirty=D.ROBOT[t].kind == "hot")
        return True, f"Sold for {money(got)}."

    def repair_robots(self):
        cost = self.robot_repair_cost()
        if not self.robots_broken:
            return False, "Everything is running."
        if not self.pay(cost, dirty_ok=True):
            return False, f"Repairs cost {money(cost)}."
        n = self.robots_down()
        self.robots_broken = {}
        return True, f"{n} robot(s) back on shift for {money(cost)}."

    def hijack_robot(self, tier):
        """Steal a robot from a compromised network. Higher tiers hold better models."""
        kinds = [r for r in D.ROBOTS if r.rank <= tier] or D.ROBOTS[:1]
        robot = self.rng.choice(kinds)
        v = clamp(tier - 2 + self.rng.randint(0, 1), 0, len(D.ROBOT_VERSIONS) - 1)
        self.add_robot(robot.key, v)
        return f"{robot.name} {D.ROBOT_VERSIONS[v].name}"

    # ------------------------------------------------------------------ agents
    def agent_slots(self):
        return 1 + self.rank + (2 if "swarm" in self.implants else 0)

    def agents_running(self):
        return sum(self.agents.values())

    def agent_drain(self):
        """Thousands of tokens the swarm burns each night."""
        return sum(D.AGENT[k].tokens * n for k, n in self.agents.items())

    def set_agent(self, key, delta):
        if delta > 0 and self.agents_running() >= self.agent_slots():
            return False, f"All {self.agent_slots()} agent slots are busy."
        if delta < 0 and not self.agents[key]:
            return False, "None running."
        self.agents[key] += delta
        return True, f"{D.AGENT[key].name}: {self.agents[key]} running."

    # ------------------------------------------------------------------ crypto
    def buy_coin(self, key, amount):
        amount = int(amount)
        if amount <= 0 or not self.pay(amount):
            return False, "The exchange is KYC'd: clean creds only."
        units = amount * (1 - D.EXCHANGE_FEE) / self.coin_price[key]
        have = self.coins[key]
        self.coin_basis[key] = (self.coin_basis[key] * have + amount) / (have + units)
        self.coins[key] += units
        return True, f"Bought {units:,.4g} {key} for {money(amount)}."

    def sell_coin(self, key, amount):
        value = self.coin_value(key)
        amount = min(int(amount), value)
        if amount <= 0:
            return False, "Nothing to sell."
        if amount >= value:
            self.coins[key] = 0.0
        else:
            self.coins[key] -= amount / self.coin_price[key]
        gain = int(amount * (1 - D.EXCHANGE_FEE))
        self.cred += gain
        return True, f"Sold {money(amount)} of {key}; {money(gain)} lands clean."

    # ------------------------------------------------------------------- 0days
    def add_zeroday(self, product, sev, rel=None):
        z = {"id": self.new_id(), "product": product, "sev": int(clamp(sev, 1, 5)),
             "rel": rel or round(self.rng.uniform(0.75, 1.0), 2), "age": 0, "uses": 0,
             "kind": self.rng.choice(D.BUG_KINDS), "name": self.rng.choice(D.BUG_NAMES)}
        self.zerodays.append(z)
        self.stats["found"] += 1
        return z

    def zero_label(self, z):
        return f"{z['name']} ({D.PRODUCTS[z['product']].name} {z['kind']}, {D.SEVERITY[z['sev']][0]})"

    def find_zero(self, zid):
        return next((z for z in self.zerodays if z["id"] == zid), None)

    def sell_zero(self, zid):
        z = self.find_zero(zid)
        if not z:
            return False, "No such bug."
        gain = self.zero_value(z)
        self.zerodays.remove(z)
        self.saturation[z["product"]] *= 0.72
        self.earn(gain, dirty=True)
        self.add_heat(1 + z["sev"] * 0.6)
        self.add_rep("syndicate", 2)
        self.add_rep("bastion", -2)
        return True, f"A broker with no face buys {z['name']} for {money(gain)} (hot)."

    def report_value(self, z):
        bonus = 1 + max(0, self.rep["bastion"]) / 200 + (0.3 if self.flags.get("private_program") else 0)
        return int(self.zero_value(z) * 0.6 * bonus)

    def report_zero(self, zid):
        z = self.find_zero(zid)
        if not z:
            return False, "No such bug."
        gain = self.report_value(z)
        self.zerodays.remove(z)
        self.saturation[z["product"]] *= 0.85
        self.earn(gain)
        self.stats["reports"] += 1
        self.add_rep("bastion", 2 + z["sev"])
        self.add_rep("corps", 1)
        return True, f"Responsible disclosure. {money(gain)}, squeaky clean."

    def publish_zero(self, zid):
        z = self.find_zero(zid)
        if not z:
            return False, "No such bug."
        self.zerodays.remove(z)
        gain = 3 + z["sev"] * 4
        self.add_rep("choir", gain)
        self.add_rep("corps", -gain)
        self.add_heat(z["sev"])
        for k, t in D.TARGET.items():
            if z["product"] in t.products:
                self.targets[k]["alert"] = min(6.0, self.targets[k]["alert"] + 1)
        return True, f"Full disclosure. The internet is on fire and the Choir sings your name. (+{gain} Choir)"

    def zero_ask(self, product, sev):
        return int(D.PRODUCTS[product].value * D.SEVERITY[sev][1] * 2.4)

    def buy_zero(self, product, sev=3):
        price = self.zero_ask(product, sev)
        if not self.pay(price, dirty_ok=True):
            return False, f"The broker wants {money(price)}."
        z = self.add_zeroday(product, sev, rel=0.92)
        self.stats["found"] -= 1
        return True, f"Bought {self.zero_label(z)}."

    # -------------------------------------------------------------------- data
    def sell_data(self, did):
        d = next((d for d in self.data if d["id"] == did), None)
        if not d:
            return False, "No such dump."
        self.data.remove(d)
        self.earn(d["value"], dirty=True)
        self.add_heat(1.5)
        return True, f"Sold {d['name']} for {money(d['value'])} (hot)."

    def leak_data(self, did):
        d = next((d for d in self.data if d["id"] == did), None)
        if not d:
            return False, "No such dump."
        self.data.remove(d)
        tier = D.TARGET[d["target"]].tier
        self.add_rep("choir", 4 + tier * 3)
        self.add_rep("corps", -(2 + tier * 2))
        self.humanity = min(100, self.humanity + tier)
        return True, f"{d['name']} goes public. People find out what was done to them. (+Choir, +humanity)"

    # -------------------------------------------------------------- laundering
    def wash_fee(self, venue):
        if venue == "crane":
            return 0.18 if self.flags.get("crane_regular") else D.FENCE_FEE
        return D.MIXER_FEE

    def wash_limit(self, venue):
        base = D.FENCE_LIMIT if venue == "crane" else D.MIXER_LIMIT
        bonus = 1 + max(0, self.rep["syndicate" if venue == "crane" else "choir"]) / 100
        return int(base * self.scale * bonus)

    def wash_max(self, venue):
        return int(max(0, min(self.hot, self.wash_limit(venue) - self.washed_today[venue])))

    def launder(self, venue, amount):
        amount = min(int(amount), self.wash_max(venue))
        if amount <= 0:
            return False, "Nothing to wash, or today's limit is used up."
        clean = int(amount * (1 - self.wash_fee(venue)))
        self.hot -= amount
        self.cred += clean
        self.washed_today[venue] += amount
        self.stats["washed"] += amount
        return True, f"Tumbled {money(amount)}; {money(clean)} comes out clean."

    def biz_price(self, biz, owned=None):
        if owned is None:
            table = self.shells if biz.key in D.SHELL else self.ventures
            owned = table.get(biz.key, 0)
        return int(biz.price * 1.15 ** owned)

    def buy_biz(self, key):
        shell = key in D.SHELL
        biz = D.SHELL[key] if shell else D.VENTURE[key]
        table = self.shells if shell else self.ventures
        if biz.rank > self.rank:
            return False, f"Quill & Vane require rank {D.RANKS[biz.rank][0]}."
        if table.get(key, 0) >= biz.limit:
            return False, "You own as many as the market will bear."
        price = self.biz_price(biz)
        if not self.pay(price, dirty_ok=shell):
            return False, f"You need {money(price)}" + ("." if shell else " in CLEAN creds.")
        table[key] = table.get(key, 0) + 1
        return True, f"You now own {table[key]}x {biz.name}."

    def shell_capacity(self):
        cap = sum(D.SHELL[k].amount * n for k, n in self.shells.items())
        cap += sum(int(D.TARGET[k].loot * 0.02) for k, st in self.targets.items()
                   if st["backdoor"] and D.TARGET[k].kind == "bank")
        return cap

    def venture_income(self):
        return sum(D.VENTURE[k].amount * n for k, n in self.ventures.items())

    def daily_costs(self):
        return D.HOMES[self.home].rent + self.power_bill() + (self.lawyer_fee() if self.lawyer else 0)

    # ------------------------------------------------------------------- loans
    def loan_limit(self):
        return max(0, int(max(2_000 * self.scale, self.net_worth() * 0.2)) - self.debt)

    def borrow(self, amount):
        amount = min(int(amount), self.loan_limit())
        if amount <= 0:
            return False, "'No, sweetie.'"
        if not self.debt:
            self.debt_due = self.day + 15
        self.debt += amount
        self.cred += amount
        return True, f"Sable fronts you {money(amount)}. Due day {self.debt_due}."

    def repay(self, amount):
        amount = min(int(amount), self.debt, int(self.funds))
        if amount <= 0:
            return False, "Nothing to repay with."
        self.pay(amount, dirty_ok=True)
        self.debt -= amount
        if not self.debt:
            return True, "Tab cleared. Sable blows you a kiss."
        return True, f"Paid {money(amount)}. {money(self.debt)} to go."

    # ---------------------------------------------------------------- services
    def lawyer_fee(self):
        return max(40, int(self.net_worth() * D.LAWYER_RATE))

    def toggle_lawyer(self):
        self.lawyer = not self.lawyer
        return True, (f"Retained. ~{money(self.lawyer_fee())}/day." if self.lawyer else "Lawyer fired.")

    def bribe_cost(self):
        return int(max(250, self.net_worth() * 0.012) * (1 + self.heat / 100))

    def bribe(self):
        if self.heat < 1:
            return False, "Nobody is looking for you."
        cost = self.bribe_cost()
        if not self.pay(cost, dirty_ok=True):
            return False, f"The going rate is {money(cost)}."
        self.add_heat(-30)
        return True, f"A file gets lost. -30 heat for {money(cost)}."

    def heal_cost(self, venue):
        if venue == "mama" and self.flags.get("family"):
            return 10
        base = 3 if venue == "mama" else 6
        return int((100 - self.hp) * base * (1 + self.rank * 0.8))

    def heal(self, venue):
        if self.hp >= 100:
            return False, "You're in perfect health, for a given value of perfect."
        cap = 35 if venue == "mama" else 100
        cost = self.heal_cost(venue)
        if not self.spend_hours(1):
            return False, "No hours left today."
        if not self.pay(cost, dirty_ok=True):
            self.hours += 1
            return False, f"That'll be {money(cost)}."
        self.hp = min(100, self.hp + cap)
        return True, f"Patched up for {money(cost)}. Health {self.hp}."

    def noodles(self):
        if not self.spend_hours(1):
            return False, "No hours left today."
        cost = 0 if self.flags.get("family") else 12
        if not self.pay(cost, dirty_ok=True):
            self.hours += 1
            return False, "Twelve creds a bowl."
        self.add_strain(-18)
        self.hp = min(100, self.hp + 4)
        rumor = self.rumor()
        return True, f"Hot broth. -18 strain.\n\nMama leans in: \"{rumor}\""

    def rumor(self):
        open_targets = [t for t in D.TARGETS if t.tier <= self.rank + 3 and t.district != "sky"]
        t = self.rng.choice(open_targets)
        st = self.targets[t.key]
        if st["alert"] > 2:
            return f"{t.name} is jumpy after some break-in. Let it cool."
        st["intel"] = min(3.0, st["intel"] + 0.8)
        names = " and ".join(D.PRODUCTS[p].name for p in t.products)
        return f"{t.name} runs {names}. Somebody saw their layout."

    def therapy_cost(self):
        return int(400 * (1 + self.rank * 1.5))

    def therapy(self):
        if self.humanity >= 100:
            return False, "You're as human as you'll get."
        if not self.spend_hours(3):
            return False, "Therapy takes three hours."
        if not self.pay(self.therapy_cost()):
            self.hours += 3
            return False, f"Sessions cost {money(self.therapy_cost())}, clean."
        self.humanity = min(100, self.humanity + 18)
        self.add_strain(-20)
        return True, "You talk about your mother. And your firmware. +18 humanity."

    def course_cost(self, skill):
        return int(150 * self.skills[skill] ** 2.2)

    def course(self, skill):
        if self.skills[skill] >= 9:
            return False, "CertForge has nothing left to teach you. Go touch metal."
        if not self.spend_hours(4):
            return False, "Class is four hours."
        if not self.pay(self.course_cost(skill)):
            self.hours += 4
            return False, f"Tuition is {money(self.course_cost(skill))}, clean."
        self.add_strain(10)
        note = self.train(skill, int(self.xp_needed(skill) * 0.7) + 1)
        return True, f"Four hours of slides. {skill.upper()} improves.{note}"

    def gamble_limit(self):
        return int(min(self.cred, 1_000 * self.scale))

    def gamble(self, amount):
        amount = min(int(amount), self.gamble_limit())
        if amount <= 0:
            return False, "Come back with creds."
        if not self.spend_hours(1):
            return False, "No hours left today."
        self.cred -= amount
        owned = self.targets["casino"]["backdoor"]
        r = self.rng.random()
        mult = 12 if r < (0.03 if owned else 0.015) else 2.2 if r < (0.38 if owned else 0.37) else 0
        win = int(amount * mult)
        self.cred += win
        self.add_strain(-6)
        if mult >= 12:
            return True, f"777! Every light in the building goes off. {money(win)}!"
        if win:
            return True, f"The balls rain down. {money(win)}."
        return True, f"The machine eats {money(amount)} and plays a jingle at you."

    def pit_fight(self):
        if self.hp < 25:
            return False, "They won't let a corpse fight."
        if not self.spend_hours(2):
            return False, "A fight takes two hours."
        foe = 1 + self.rng.uniform(0, 4) + self.rank * 0.9
        power = self.skills["street"] + (3 if "reflex" in self.implants else 0)
        chance = clamp(0.55 + 0.09 * (power - foe), 0.08, 0.92)
        note = self.train("street", 4)
        self.add_strain(8)
        if self.rng.random() < chance:
            purse = int(self.rng.uniform(120, 300) * self.scale ** 0.8)
            self.earn(purse, dirty=True)
            self.hurt(self.rng.randint(2, 12), "Won the fight, lost the internal bleeding.")
            return True, f"They go down. Purse: {money(purse)} (hot).{note}"
        self.hurt(self.rng.randint(14, 30), "Beaten to death in the Fight Pit.")
        return True, f"You eat the floor.{note}"

    # ---------------------------------------------------------------- forecast
    def mining_income(self):
        c = D.COIN[self.mine_coin]
        factor = math.sqrt(self.coin_price[c.key] / c.base)
        return int(self.cu("mine") * D.MINE_YIELD * factor)

    def backdoor_income(self):
        return int(sum(D.TARGET[k].loot * D.BACKDOOR_YIELD for k, st in self.targets.items()
                       if st["backdoor"] and D.TARGET[k].kind != "final"))

    def fuzz_rate(self):
        points = self.cu("fuzz") ** 0.8 * (2 + 0.3 * self.skills["code"]) if self.cu("fuzz") else 0.0
        q = self.quality()
        return points + self.agents["research"] * q * q * 2.0

    def fuzz_need(self, product=None):
        product = product or self.fuzz_focus
        return 75 * D.PRODUCTS[product].hardness * (1 + 0.35 * self.found[product])

    def token_gen(self):
        m = D.MODEL[self.model]
        return self.cu("infer") * m.rate if m.local and self.model_ready()[0] else 0.0

    # ------------------------------------------------------------- persistence
    def to_json(self):
        state = {k: v for k, v in self.__dict__.items() if k not in TRANSIENT}
        version, internal, gauss = self.rng.getstate()
        state["_rng"] = [version, list(internal), gauss]
        return json.dumps(state)

    @classmethod
    def from_json(cls, text):
        state = json.loads(text)
        if state.get("version") != SAVE_VERSION:
            raise ValueError("save file is from a different version")
        g = cls(seed=0)
        for k, v in ADDED_LATER.items():
            state.setdefault(k, v)
        missing = [k for k in g.__dict__ if k not in TRANSIENT and k not in state]
        if missing:
            raise ValueError(f"save file is missing {missing[0]!r}")
        version, internal, gauss = state.pop("_rng")
        g.__dict__.update(state)
        g.rng.setstate((version, tuple(internal), gauss))
        g.pending = []
        return g

    def save(self, path):
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            f.write(self.to_json())
        os.replace(tmp, path)

    @classmethod
    def load_file(cls, path):
        with open(path) as f:
            return cls.from_json(f.read())
