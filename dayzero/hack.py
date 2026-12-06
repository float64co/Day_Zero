"""The intrusion minigame: fight through a target's layers before the trace completes."""

import math

from . import data as D
from .base import clamp, money

METHODS = ("exploit", "social", "brute", "agent")
TRACE_MULT = {"exploit": 1.0, "social": 0.8, "brute": 1.6, "agent": 1.0, "zero": 0.35}


def blocked(g, key):
    """Why this target can't be attacked right now, or ''."""
    t = D.TARGET[key]
    if t.district != g.district:
        return f"Get to {D.DISTRICT[t.district].name} first."
    if t.kind == "final":
        if g.chapter < 5:
            return "It doesn't even acknowledge you exist. (Finish KESTREL's story.)"
        missing = []
        if not g.has_backdoor("telco"):
            missing.append("a telco backdoor")
        if not g.has_backdoor("bank"):
            missing.append("a bank backdoor")
        if sum(z["sev"] >= 3 for z in g.zerodays) < 3:
            missing.append("three High+ 0-days")
        if g.deck < 4:
            missing.append("the Godhead Cortex Rig")
        if missing:
            return "KESTREL: 'Not yet. We need " + ", ".join(missing) + ".'"
        if g.ending:
            return "It is done."
    if g.hp < 15:
        return "You'd flatline in your first handshake. Heal up."
    if g.hours < D.HACK_HOURS:
        return f"A run takes {D.HACK_HOURS}h. Sleep first."
    return ""


def difficulty(g, key):
    return 3.2 * D.TARGET[key].tier - 1.9 + g.targets[key]["alert"]


def power(g, key, method, node, intel):
    t = D.TARGET[key]
    deck = D.DECKS[g.deck].power
    s = g.skills
    if method == "exploit":
        base = (max(s["code"], s["net"]) if t.kind == "telco" else s["code"]) + deck
    elif method == "social":
        base = s["social"] + deck * 0.4 + (2 if "voice" in g.implants else 0)
    elif method == "brute":
        base = math.log2(1 + g.compute() * (0.5 + 2 * g.share("crack"))) + deck * 0.5
    else:
        base = g.quality() * 1.55 + s["code"] * 0.3 + deck * 0.5
    if "synapse" in g.implants:
        base += 1.5
    base += min(4.0, intel) * 0.75
    if node == "A" and t.kind in ("bank", "exchange", "final") and g.has_backdoor("telco"):
        base += 2.5                                    # we read their SMS codes
    return base - max(0, g.strain - 50) / 12


def method_chance(g, key, method, node, intel):
    mod = D.NODE_MODS[method][node]
    if mod is None:
        return None
    return clamp(0.55 + 0.09 * (power(g, key, method, node, intel) + mod - difficulty(g, key)), 0.04, 0.95)


def usable_zero(g, key):
    """The cheapest bug that works well on this target, if any."""
    t = D.TARGET[key]
    fits = [z for z in g.zerodays if z["product"] in t.products]
    if not fits:
        return None
    strong = [z for z in fits if z["sev"] >= t.tier - 2]
    return min(strong, key=g.zero_value) if strong else max(fits, key=lambda z: z["sev"])


def zero_chance(g, key, z):
    return min(0.98, 0.88 + 0.02 * z["sev"]) if z["sev"] >= D.TARGET[key].tier - 2 else 0.65


def token_cost(key):
    return 3 * D.TARGET[key].tier ** 2 + 2


def step_trace(g, key):
    tier = D.TARGET[key].tier
    return (8 + tier * 1.5) * D.DECKS[g.deck].trace * (1 - 0.025 * (g.skills["net"] - 1))


def estimate(g, key):
    """Chance of reaching the vault playing each layer's best method.

    Tracks the whole distribution of trace: every layer takes a geometric number
    of tries, and a run survives only while the total stays under the limit
    (plus what the burner relays can claw back).
    """
    t = D.TARGET[key]
    intel = g.targets[key]["intel"]
    step = step_trace(g, key)
    limit = 100 + 35 * min(2, g.items["proxy"])
    zero = usable_zero(g, key)
    zeros = sum(z["product"] in t.products for z in g.zerodays)
    odds = {0: 1.0}                      # trace so far -> probability
    for node in t.nodes:
        best = None
        for method in METHODS:
            if method == "agent" and not g.have_tokens(token_cost(key)):
                continue
            p = method_chance(g, key, method, node, intel)
            if p is not None:
                cost = TRACE_MULT[method] * (1 + (1 / p - 1) * 2.3)
                if best is None or cost < best[0]:
                    best = (cost, p, TRACE_MULT[method])
        if zeros and zero:
            p = zero_chance(g, key, zero)
            cost = TRACE_MULT["zero"] * (1 + (1 / p - 1) * 2.3)
            if best is None or cost < best[0] * 0.6:
                best, zeros = (cost, p, TRACE_MULT["zero"]), zeros - 1
        if best is None:
            return 0.0
        _, p, mult = best
        tries = int(g.hp / (t.tier * 5)) if node == "I" else 40      # black ICE kills
        after = {}
        for trace, chance in odds.items():
            weight, total = p, trace + step * mult
            for _ in range(max(1, tries)):
                if total >= limit or weight < 1e-4:
                    break
                bucket = int(round(total))
                after[bucket] = after.get(bucket, 0.0) + chance * weight
                weight *= 1 - p
                total += step * mult * 2.3
        odds = after
    return min(1.0, sum(odds.values()))


class Intrusion:
    def __init__(self, g, key):
        why = blocked(g, key)
        if why:
            raise ValueError(why)
        self.g = g
        self.key = key
        self.t = D.TARGET[key]
        self.state = g.targets[key]
        self.nodes = self.t.nodes
        self.i = 0
        self.trace = 0.0
        self.intel = self.state["intel"]
        self.scans = 0
        self.log = []
        self.over = False
        self.breached = False
        self.takes = 1
        g.spend_hours(D.HACK_HOURS)
        g.add_strain(9)
        self.say(f"Handshake with {self.t.name}. {D.NODE_TEXT[self.nodes[0]]}")

    @property
    def node(self):
        return self.nodes[min(self.i, len(self.nodes) - 1)]

    def say(self, text):
        self.log.append(text)

    def options(self):
        """(key, label, chance or None, enabled, detail) for the current layer."""
        g, node = self.g, self.node
        out = []
        labels = {"exploit": "Hand-craft an exploit", "social": "Social-engineer your way",
                  "brute": "Brute force with your rigs", "agent": "Deploy an LLM agent"}
        details = {"exploit": "Uses CODE (NET vs telcos). Balanced trace.",
                   "social": "Uses SOCIAL. Quiet. Only works where there are people or logins.",
                   "brute": "Uses compute (Cracking share helps). Very loud.",
                   "agent": f"{D.MODEL[g.model].name}: costs {token_cost(self.key)}k tokens "
                            f"(you have {int(g.tokens[g.model])}k)."}
        for m in METHODS:
            p = method_chance(g, self.key, m, node, self.intel)
            ok = p is not None
            detail = details[m] if ok else "Doesn't work on this layer."
            if m == "agent" and ok and not g.have_tokens(token_cost(self.key)):
                ok, p = False, None
                detail = "Not enough tokens, or your model can't run. " + details[m]
            out.append((m, labels[m], p, ok, detail))
        z = usable_zero(g, self.key)
        out.append(("zero", f"Burn 0-day: {z['name']}" if z else "Burn a 0-day",
                    zero_chance(g, self.key, z) if z else None, bool(z),
                    g.zero_label(z) + ". Nearly silent; may get burned." if z else
                    "Needs a bug in: " + ", ".join(D.PRODUCTS[p].name for p in self.t.products)))
        out.append(("scan", "Recon this layer", None, self.scans < 2,
                    "Raises your odds for the rest of the run. A little trace."))
        out.append(("proxy", f"Burner relay (x{g.items['proxy']})", None, g.items["proxy"] > 0 and self.trace > 0,
                    "Cuts 35 trace."))
        out.append(("out", "JACK OUT", None, True, "Abort now, before they find your door."))
        return out

    def act(self, key):
        """Perform one move. Returns (ok, text)."""
        if self.over or self.breached:
            return False, "The run is over."
        option = next((o for o in self.options() if o[0] == key), None)
        if option is None or not option[3]:
            return False, option[4] if option else "No."
        g = self.g
        step = step_trace(g, self.key)
        tier = self.t.tier
        if key == "out":
            self.over = True
            self.say("You yank the cable.")
        elif key == "proxy":
            g.items["proxy"] -= 1
            self.trace = max(0.0, self.trace - 35)
            self.say("Your route folds back through a laundromat in another hemisphere.")
        elif key == "scan":
            self.scans += 1
            self.intel = min(4.0, self.intel + 1.3)
            self.trace += step * 0.4
            note = g.train("net", 1)
            self.say(f"Recon: you map the layer. Odds improve.{note}")
        else:
            self.attack(key, step, tier)
        if not self.over and not self.breached:
            if g.dead:
                self.over = True
            elif self.trace >= 100:
                self.caught()
        return True, self.log[-1]

    def attack(self, key, step, tier):
        g, node = self.g, self.node
        zero = None
        if key == "zero":
            zero = usable_zero(g, self.key)
            chance = zero_chance(g, self.key, zero)
        else:
            chance = method_chance(g, self.key, key, node, self.intel)
        if key == "agent":
            m = D.MODEL[g.model]
            if g.rng.random() < m.refuse:
                g.use_tokens(token_cost(self.key) / 2)
                self.trace += step * 0.4
                g.add_heat(1.5)
                self.say(f"{m.name}: 'I can't help with that.' Your request has been flagged.")
                return
            g.use_tokens(token_cost(self.key))
        win = g.rng.random() < chance
        self.trace += step * TRACE_MULT[key] * (1 if win else 2.3)
        if zero:
            zero["uses"] += 1
            if g.rng.random() < 0.1 * zero["uses"] + (0.1 if not win else 0):
                g.zerodays.remove(zero)
                self.say(f"Someone caught {zero['name']} in a packet capture. It's burned.")
        skill = {"exploit": "net" if self.t.kind == "telco" else "code", "social": "social",
                 "brute": "hard", "agent": "code", "zero": "code"}[key]
        if win:
            note = g.train(skill, 1 + tier // 2 if key not in ("agent", "zero") else 1)
            self.i += 1
            self.scans = 0
            what = {"exploit": "Your payload lands", "social": "They hold the door for you",
                    "brute": "The hash cracks", "agent": "The agent finds a way through",
                    "zero": "The 0-day cuts like a hot wire"}[key]
            if self.i >= len(self.nodes):
                self.breached = True
                self.say(f"{what}. THE VAULT IS OPEN.{note}")
                self.reward_breach()
            else:
                self.say(f"{what}. Next: {D.NODE_NAMES[self.node]}.{note}")
            return
        g.train(skill, 1)
        text = {"exploit": "Segfault. Their logs light up", "social": "'Who did you say you were?'",
                "brute": "Rate limited. Alarms", "agent": "The agent loops, apologizing",
                "zero": "The exploit misfires"}[key]
        if key == "agent" and g.quality() <= 2 and g.rng.random() < 0.4:
            self.trace += step
            text = "The agent hallucinates a command and trips a tripwire"
        if node == "I":
            damage = int(tier * g.rng.uniform(3, 7))
            if "cortex" in g.implants:
                damage //= 3
            g.hp = max(0, g.hp - damage)
            g.add_strain(6)
            text += f". BLACK ICE sears your cortex (-{damage} health)"
            if g.hp <= 0:
                g.dead = f"Flatlined by black ICE inside {self.t.name}."
        self.say(text + ".")

    def reward_breach(self):
        g = self.g
        g.stats["hacks"] += 1
        self.state["hacked"] += 1
        g.train("net", self.t.tier)
        if self.t.tier >= 2:
            g.story_signal()

    def caught(self):
        g, tier = self.g, self.t.tier
        self.over = True
        g.stats["caught"] += 1
        g.add_heat((5 + tier * 4) * (1 - 0.025 * g.skills["net"]))
        self.state["alert"] = min(6.0, self.state["alert"] + 2.5)
        self.state["intel"] = 0.0
        g.hurt(tier * 3, f"{self.t.name} traced you and sent people.")
        self.say("TRACE COMPLETE. Connection severed. They know your handle.")

    # ----------------------------------------------------------------- payload
    def fill(self):
        return self.state["fill"]

    def backdoor_note(self):
        g = self.g
        used, slots = len(g.backdoors()), g.backdoor_slots()
        note = f"Passive income until patched. Implants {used}/{slots} (NET raises the cap)."
        if used >= slots:
            note = f"Cap {slots} reached: abandons your door in {D.TARGET[g.weakest_backdoor((self.t.kind,))].name}."
        return note

    def contracts(self, payload=None):
        return [j for j in self.g.jobs if j["type"] == "contract" and j["target"] == self.key
                and payload in (None, j["payload"])]

    def payloads(self):
        """(key, label, enabled, detail) once the vault is open."""
        g, t = self.g, self.t
        if t.kind == "final":
            return [("zero", "ZERO: delete every debt on Earth", True, "The sprawl wakes up owing nothing."),
                    ("crown", "CROWN: quietly become its owner", True, "A trillion creds and a very cold throne."),
                    ("ascend", "ASCEND: go in with KESTREL", True, "Leave the meat behind.")]
        loot = t.loot * self.fill()
        tag = {k: "  [CONTRACT]" for k in ("exfil", "backdoor", "sabotage") if self.contracts(k)}
        out = [
            ("steal", f"Drain the accounts   ~{money(loot)} hot", True, "Quick money. Moderate heat."),
            ("exfil", f"Exfiltrate the data  ~{money(loot * 1.25)}{tag.get('exfil', '')}", True,
             "Take the dump. Sell it at Crane 9 or the Bazaar, or leak it at the Choir."),
            ("ransom", f"Deploy ransomware    ~{money(loot * 2.3)} if paid", True,
             "Huge, if they pay in 2 days. Very hot. The Choir will hate you."),
        ]
        perk = {"telco": " +SMS 2FA bypass", "bank": " +free laundering", "police": " +heat fades fast"}.get(t.kind, "")
        out.append(("backdoor", f"Plant a backdoor     ~{money(t.loot * D.BACKDOOR_YIELD)}/day{perk}{tag.get('backdoor', '')}",
                    not self.state["backdoor"] or bool(self.contracts("backdoor")), self.backdoor_note()))
        if t.kind in D.ROBOT_HIJACK_KINDS:
            free = g.robot_slots() - g.robots_owned()
            out.append(("hijack", "Hijack a humanoid robot", free > 0,
                        f"Free robot, quality scales with the target. Bays {g.robots_owned()}/{g.robot_slots()}."))
        if self.contracts("sabotage"):
            out.append(("sabotage", "Sabotage the systems  [CONTRACT]", True, "Break it the way the client likes."))
        if t.kind == "police":
            out.append(("wipe", "Scrub your own file", True, "Heat to zero and one conviction vanishes."))
        return out

    def take(self, key):
        """Apply the chosen payload and leave."""
        if not self.breached or self.over:
            return False, "You haven't opened the vault."
        if key not in [p[0] for p in self.payloads() if p[2]]:
            return False, "Not an option."
        g, t, st = self.g, self.t, self.state
        self.over = True
        if t.kind == "final":
            return True, self.climax(key)
        heat = t.tier * 1.9 * (1 - 0.03 * g.skills["net"])
        loot = t.loot * st["fill"]
        done = [self.g.complete_job(j) for j in self.contracts(key)]
        if key == "steal":
            gain = int(loot * g.rng.uniform(0.8, 1.2))
            g.earn(gain, dirty=True)
            g.stats["stolen"] += gain
            st["fill"] *= 0.08
            heat *= 1.3
            text = f"You siphon {money(gain)} into a hot wallet."
        elif key == "exfil":
            value = int(loot * 1.25 * g.rng.uniform(0.8, 1.2))
            if value > 0:
                g.data.append({"id": g.new_id(), "name": f"{t.name} dump", "target": t.key, "value": value})
            st["fill"] *= 0.15
            text = f"Compressed and gone: a dump worth {money(value)}."
        elif key == "ransom":
            amount = int(loot * 2.3 * g.rng.uniform(0.8, 1.2))
            g.ransoms.append([g.day + 2, amount])
            st["fill"] = 0.0
            heat *= 3
            g.add_rep("choir", -5 - t.tier)
            g.add_rep("corps", -4 - t.tier)
            g.add_rep("syndicate", t.tier)
            g.lose_humanity(t.tier)
            st["alert"] = min(6.0, st["alert"] + 1.5)
            text = f"Their screens turn red. Ransom: {money(amount)}. Humanity -{t.tier}."
        elif key == "backdoor":
            if not st["backdoor"] and len(g.backdoors()) >= g.backdoor_slots():
                g.targets[g.weakest_backdoor((t.kind,))]["backdoor"] = False
            st["backdoor"] = True
            heat *= 0.6
            text = "A little door, just for you. It phones home nightly."
        elif key == "hijack":
            got = g.hijack_robot(t.tier)
            st["fill"] *= 0.3
            heat *= 0.8
            text = f"A {got} walks out the loading dock with your fleet tag."
        elif key == "wipe":
            g.heat = 0.0
            g.record = max(0, g.record - 1)
            heat = 0
            text = "Case files: 404. You were never here."
        else:
            heat *= 1.4
            text = "You brick it with real artistry."
        g.add_heat(heat)
        st["alert"] = min(6.0, st["alert"] + 1.8)
        st["intel"] = max(0.0, st["intel"] - 1.5)
        if t.kind == "syndicate":
            g.add_rep("syndicate", -12)
        elif t.kind in ("corp", "ailab", "bank", "telco", "exchange"):
            g.add_rep("corps", -t.tier)
        text = " ".join([text, *done])
        self.say(text)
        return True, text

    def climax(self, choice):
        g = self.g
        if choice == "crown":
            g.earn(1_000_000_000_000)
        elif choice == "zero":
            g.debt = 0
            g.add_rep("choir", 100)
            g.add_rep("corps", -100)
            g.humanity = 100
            g.heat = 0.0
        g.finish(choice)
        self.say("The Ledger opens like an eye.")
        return "DAY ZERO."
