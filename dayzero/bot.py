"""A computer runner's brain.

`plan()` yields one action at a time and expects it to have been carried out
before it is resumed. Tests apply actions straight to the engine with `apply()`;
autoplay (pilot.py) carries them out by pressing keys.

Actions:
    ("travel", district)   ("sleep",)   ("explore",)   ("hack", target)
    ("act", screen, row key, key to press, amount or None for max)
"""

from . import data as D
from . import hack, screens

FUZZ_BY_RANK = ("opengate", "opengate", "nimbus", "nimbus", "nimbus", "synapse", "synapse", "meridian",
                "meridian")


def act(screen, key, press="\n", amount=None):
    return ("act", screen, key, press, amount)


# ------------------------------------------------------------------ decisions
def choose(g, tag, count):
    """Which option to take when a popup asks."""
    if count < 2:
        return 0
    if tag == "confirm":
        return 1
    if tag == "mugger":
        return 1 if g.street_power() >= 3 + g.rank else 2 if g.hp > 45 else 0
    if tag == "drone":
        return 0 if g.funds > 20 * max(60, g.scale * 40) else 1
    if tag in ("runner", "credstick", "rights", "episode", "vex"):
        return 1
    if tag == "raid":
        cost = int(max(600, g.net_worth() * 0.05))
        return 1 if g.funds >= cost else 2 if g.street_power() >= 3 + g.rank else 0
    if tag.startswith("jackpot"):
        _, product, sev = tag.split(":")
        keep = int(sev) >= 3 and g.rank >= 2 and sum(z["product"] == product for z in g.zerodays) < 2
        return 1 if keep else 0
    return 0


def hack_move(g, run):
    options = {o[0]: o for o in run.options()}
    step = hack.step_trace(g, run.key)
    if options["proxy"][3] and run.trace >= 58:
        return "proxy"
    best = None
    for key in (*hack.METHODS, "zero"):
        _, _, p, ok, _ = options[key]
        if ok and p is not None:
            cost = hack.TRACE_MULT[key] * (1 + (1 / p - 1) * 2.3)
            if key == "zero" and run.t.tier < 4:
                cost *= 2.2                       # save good bugs for hard targets
            if best is None or cost < best[0]:
                best = (cost, key, p)
    if best is None:
        return "out"
    _, key, p = best
    if run.node == "I" and g.hp <= run.t.tier * 8 and p < 0.9:
        return "out"
    if p < 0.72 and options["scan"][3] and run.intel < 4 and run.trace + step * 1.5 < 60:
        return "scan"
    if run.trace + step * hack.TRACE_MULT[key] * 2.3 >= 100 and p < 0.75:
        return "proxy" if options["proxy"][3] else "out"
    return key


def payload_choice(g, run):
    keys = [p[0] for p in run.payloads() if p[2]]
    if run.t.kind == "final":
        return "zero"
    if run.t.kind in ("telco", "bank") and "backdoor" in keys and not g.has_backdoor(run.t.kind):
        return "backdoor"
    for job in run.contracts():
        if job["payload"] in keys:
            return job["payload"]
    if "wipe" in keys and (g.heat > 35 or g.record >= 2):
        return "wipe"
    if "hijack" in keys and run.t.tier >= 3 and g.heat <= 35:
        return "hijack"
    room = len(g.backdoors()) < g.backdoor_slots()
    if "backdoor" in keys and run.t.tier >= 2 and (room or run.t.loot > D.TARGET[g.weakest_backdoor()].loot * 1.5):
        return "backdoor"
    return "exfil" if g.heat > 20 else "steal"


# ----------------------------------------------------------------- the plan
def can_reach(g, district, extra=0):
    if district == g.district:
        return g.hours >= extra
    return g.can_enter(district)[0] and g.hours >= g.travel_hours(district) + extra


def go(g, district, extra=0):
    """Travel if needed. Returns True when standing there with `extra` hours left."""
    if g.district != district:
        if not can_reach(g, district, extra):
            return False
        yield ("travel", district)
    return g.district == district and g.hours >= extra and not g.dead


def venue_district(venue):
    return next(d.key for d in D.DISTRICTS if venue in d.venues)


def wanted_model(g):
    for key in ("kestrel", "leviathan"):
        if g.model_ready(key)[0]:
            return key
    if "jailbreak" in g.unlocked and g.cred > 60_000:
        return "jailbreak"
    if g.model_ready("mistwell")[0]:
        return "mistwell"
    if g.cred > 400 and g.rank >= 1:
        return "babble"
    return "pith"


def reserve(g):
    return g.daily_costs() * 4 + 60


def keepers(g):
    """Bugs worth holding on to: the two best per product."""
    keep, per = set(), {}
    for z in sorted(g.zerodays, key=lambda z: -z["sev"]):
        if per.get(z["product"], 0) < 2 and len(keep) < 9:
            per[z["product"]] = per.get(z["product"], 0) + 1
            keep.add(z["id"])
    return keep


def desk_work(g):
    """Everything that costs no hours and can be done from anywhere."""
    if g.hp < 60 and g.items["medkit"]:
        yield act("deck", "use:medkit")
    for key in list(g.coins):
        if g.coin_value(key) >= max(100, g.daily_costs()):
            yield act("crypto", f"coin:{key}", "s")
    kept = keepers(g)
    for z in [z for z in g.zerodays if z["id"] not in kept]:
        yield act("bounties", f"report:{z['id']}")
    model = wanted_model(g)
    if model != g.model:
        yield act("models", f"use:{model}")
    m = D.MODEL[g.model]
    if not m.local:
        want = max(120, g.agent_drain() * 2)
        if g.tokens[m.key] < want / 2:
            n = int(min(want, max(0, g.cred - reserve(g)) * 0.3 / g.token_price[m.key]))
            if n >= 10:
                yield act("models", f"use:{m.key}", "b", n)
    if g.compute():
        targets = {"infer": 2 if D.MODEL[g.model].local else 0, "fuzz": 2, "mine": 2, "crack": 0}
        if g.chapter >= 4:
            targets["fuzz"] = 3
        for ch, weight in targets.items():
            while g.alloc[ch] != weight:
                yield act("compute", f"alloc:{ch}", "\n" if g.alloc[ch] < weight else "x")
        focus = FUZZ_BY_RANK[g.rank]
        if g.fuzz_focus != focus:
            yield act("compute", f"focus:{focus}")
    yield from staff_swarm(g)


def staff_swarm(g):
    q = g.quality()
    supply = g.token_gen() * 0.75 if D.MODEL[g.model].local else (g.cred / 40 if q >= 4 else 0)
    want = {a.key: 0 for a in D.AGENTS}
    slots = g.agent_slots()
    for key in ("bounty", "research", "bounty", "trader", "bounty", "recon", "bounty", "bounty", "research",
                "bounty", "bounty"):
        cost = D.AGENT[key].tokens
        if q >= 2 and slots and supply >= cost and (key != "trader" or g.coin_value() > 1000):
            want[key] += 1
            slots -= 1
            supply -= cost
    for key in want:
        while g.agents[key] > want[key]:
            yield act("agents", f"agent:{key}", "x")
    for key in want:
        while g.agents[key] < want[key] and g.agents_running() < g.agent_slots():
            yield act("agents", f"agent:{key}")


def robot_net(g, t, v):
    """Expected nightly profit of one robot, after breakdowns and repairs."""
    fail = D.ROBOT_VERSIONS[v].fail
    income = g.robot_income(t, v) * (1 - fail) * (0.85 if D.ROBOT[t].kind == "hot" else 1.0)
    return income - fail * D.ROBOT_REPAIR * g.robot_price(t, v)


def manage_robots(g):
    """Fix what is broken, then buy the best robot the budget allows (swapping out a weak one)."""
    cost = g.robot_repair_cost()
    if g.robots_broken and cost <= max(0, g.funds - reserve(g)):
        yield act("robots", "repair")
    budget = max(0, g.funds - reserve(g)) * 0.12
    options = [(robot_net(g, r.key, v), r.key, v) for r in D.ROBOTS for v in range(len(D.ROBOT_VERSIONS))
               if g.robot_rank(r.key, v) <= g.rank and g.robot_price(r.key, v) <= budget]
    if not options:
        return
    net, t, v = max(options)
    if g.robots_owned() >= g.robot_slots():
        owned = [(robot_net(g, *g.split_robot(k)), k) for k in g.robots]
        worst, key = min(owned)
        if net < worst * 1.5:
            return
        wt, wv = g.split_robot(key)
        yield act(f"robot:{wt}", f"model:{key}", "x")
    yield act(f"robot:{t}", f"model:{t}:{v}")


def look_after_yourself(g):
    if g.debt and g.funds >= g.debt + 60:
        if (yield from go(g, "neon")):
            yield act("v:pixel", "repay")
    if g.hp < 55 and g.funds >= g.heal_cost("wire") and (yield from go(g, "neon", 1)):
        yield act("v:wire", "heal")
    if g.humanity < 45 and g.cred >= g.therapy_cost() and (yield from go(g, "neon", 3)):
        yield act("v:wire", "therapy")
    if g.heat >= 42 and g.funds >= g.bribe_cost() * 1.5 and (yield from go(g, "neon")):
        while g.heat >= 25 and g.funds >= g.bribe_cost() * 1.5:
            yield act("v:pixel", "bribe")


def move_money(g):
    if g.data:
        here = "bazaar" if g.district == "under" else "crane"
        if (yield from go(g, venue_district(here))):
            for d in list(g.data):
                yield act(f"v:{here}", f"data:{d['id']}")
    # wash when clean money is the bottleneck
    if g.hot > max(400, g.cred * 0.8) and g.hot > g.shell_capacity() * 2:
        venue = "crane" if g.district == "docks" else "bazaar"
        if g.wash_max(venue) > 100 and (yield from go(g, venue_district(venue))):
            yield act(f"v:{venue}", "wash")
            other = "crane" if venue == "bazaar" else "bazaar"
            if g.hot > g.cred * 2 and g.wash_max(other) > g.wash_limit(other) // 2 and g.hours >= 8:
                if (yield from go(g, venue_district(other))):
                    yield act(f"v:{other}", "wash")


def wishlist(g):
    """(price, dirty money ok, venue or None, screen, row key, press) in priority order."""
    wants = []
    if g.deck + 1 < len(D.DECKS):
        d = D.DECKS[g.deck + 1]
        if d.rank <= g.rank:
            wants.append((d.price, True, d.venue, f"v:{d.venue}", f"deck:{g.deck + 1}", "\n"))
    if g.items["proxy"] < 3:
        price = D.ITEMS["proxy"][1] * 5
        wants.append((price, True, "nyx", "v:nyx", "item:proxy", "m"))
    for key in ("coproc", "synapse", "cortex", "swarm", "armor"):
        imp = D.IMPLANT[key]
        if key not in g.implants and imp.rank <= g.rank and g.humanity > imp.humanity + 40 and g.hp > 40:
            wants.append((g.implant_price(key) * 2, True, "wire", "v:wire", f"implant:{key}", "\n"))
    if g.items["medkit"] < 2 and g.rank >= 1:
        wants.append((D.ITEMS["medkit"][1] * 5, True, "chandler", "v:chandler", "item:medkit", "\n"))
    if g.vehicle < 2:
        v = D.VEHICLES[g.vehicle + 1]
        wants.append((v.price * 3, True, "chandler", "v:chandler", f"vehicle:{g.vehicle + 1}", "\n"))
    if g.rank >= 2 and "jailbreak" not in g.unlocked and not g.model_ready("leviathan")[0]:
        wants.append((D.JAILBREAK_PRICE * 4, True, "bazaar", "v:bazaar", "jailbreak", "\n"))
    return wants


def shop(g):
    for price, dirty, venue, screen, key, press in wishlist(g):
        have = (g.funds if dirty else g.cred) - reserve(g)
        if have >= price and can_reach(g, venue_district(venue)):
            if (yield from go(g, venue_district(venue))):
                # re-check: the trip may have cost us
                if (g.funds if dirty else g.cred) >= price:
                    yield act(screen, key, press)
                return


def build_rigs(g):
    home = D.HOMES[g.home]
    if g.slots_used() >= home.slots and g.home + 1 < len(D.HOMES):
        nxt = D.HOMES[g.home + 1]
        if nxt.rank <= g.rank and g.cred >= nxt.deposit * 1.6 + nxt.rent * 10:
            yield act("safehouse", f"home:{g.home + 1}")
    budget = (g.funds - reserve(g)) * 0.6
    best = next((r for r in reversed(D.RIGS) if r.price <= budget), None)
    if not best or (best.key == "scrapgpu" and g.slots_used()):
        return
    if g.slots_used() >= D.HOMES[g.home].slots:
        owned = [D.RIG[k] for k, n in g.rigs.items() if n]
        weakest = min(owned, key=lambda r: r.cu)
        if weakest.cu * 3 >= best.cu:
            return
        yield act("safehouse", f"sellrig:{weakest.key}")
    venue = "compute" if "compute" in best.venues else best.venues[0]
    if g.district in ("docks", "gutter") and any(v in best.venues for v in D.DISTRICT[g.district].venues):
        venue = next(v for v in D.DISTRICT[g.district].venues if v in best.venues)
    if (yield from go(g, venue_district(venue))):
        while (g.slots_used() < D.HOMES[g.home].slots and g.funds - reserve(g) >= best.price
               and best.price >= budget * 0.05):
            yield act(f"v:{venue}", f"rig:{best.key}")


def invest(g):
    """Sink spare money into shells and ventures."""
    if g.rank < 1:
        return
    spare = g.cred * 0.55 - reserve(g)
    ventures = [b for b in D.VENTURES if b.rank <= g.rank and g.ventures.get(b.key, 0) < b.limit
                and g.biz_price(b) <= spare]
    flow = g.backdoor_income()
    shells = [b for b in D.SHELLS if b.rank <= g.rank and g.shells.get(b.key, 0) < b.limit
              and g.biz_price(b) <= (g.funds - reserve(g)) * 0.4
              and (g.shell_capacity() < flow * 1.5 or g.hot > g.shell_capacity() * 6)]
    if (ventures or shells) and (yield from go(g, "spire")):
        if shells:
            b = shells[-1]
            if g.funds >= g.biz_price(b):
                yield act("v:banker", f"biz:{b.key}")
        for b in reversed(D.VENTURES):
            if b.rank <= g.rank and g.ventures.get(b.key, 0) < b.limit and g.biz_price(b) <= g.cred * 0.55:
                yield act("v:banker", f"biz:{b.key}")
                break


def ready_npcs(g):
    for venue in D.VENUES:
        for key in g.people(venue):
            step = g.npc_step(key)
            if step and g.need_met(step[0]) and not (key == "kestrel" and not g.flags.get("signal")):
                if step[0][0] == "pay" and g.funds < step[0][1] * 3:
                    continue
                yield venue, key


def chat(g):
    for venue, key in list(ready_npcs(g)):
        if (yield from go(g, venue_district(venue))):
            step = g.npc_step(key)
            if step and g.need_met(step[0]):
                yield act(f"v:{venue}", f"talk:{key}")


def story_targets(g):
    """Targets the plot wants breached right now."""
    if g.chapter == 2 and not g.has_backdoor("telco"):
        return ["vox", "omnitel"]
    if g.chapter == 3 and not g.targets["meridian"]["hacked"]:
        return ["meridian"]
    if g.chapter == 4 and not g.targets["prometheus"]["hacked"]:
        return ["prometheus"]
    if g.chapter >= 5 and not g.ending:
        want = []
        if not g.has_backdoor("telco"):
            want += ["vox", "omnitel"]
        if not g.has_backdoor("bank"):
            want += ["creditu", "meridian"]
        return want + ["ledger"]
    return []


def odds_after_travel(g, key):
    return hack.estimate(g, key)


def best_hack(g):
    """The most attractive target reachable today, or None."""
    if g.hp < 50:
        return None
    plot = story_targets(g)
    best = None
    for t in D.TARGETS:
        if not can_reach(g, t.district, D.HACK_HOURS):
            continue
        saved, g.district, hours = g.district, t.district, g.hours
        g.hours = max(g.hours, D.HACK_HOURS)
        why = hack.blocked(g, t.key)
        g.district, g.hours = saved, hours
        if why:
            continue
        odds = hack.estimate(g, t.key)
        if t.key == "ledger":
            if odds > 0.5 and g.hp > 75:
                return t.key
            continue
        needed = t.key in plot
        if g.heat >= (55 if needed else 40) or odds < (0.4 if needed else 0.55):
            continue
        st = g.targets[t.key]
        value = t.loot * st["fill"] * odds ** 2
        if not st["backdoor"]:
            value *= 1.4
        value += sum(j["pay"] for j in g.jobs if j["type"] == "contract" and j["target"] == t.key) * odds ** 2
        value += t.tier * 60 * g.scale ** 0.5 * (odds if g.rank < 5 else 0)
        value = max(value, 0)
        if needed:
            value = value * 3 + g.net_worth() * 0.2
        if t.district != g.district:
            value *= 0.85
        if value > max(60, g.scale * 25) and (best is None or value > best[0]):
            best = (value, t.key)
    return best and best[1]


def best_program(g):
    scored = []
    for p in D.PROGRAMS:
        ai = g.have_tokens(g.hunt_tokens(p.key))
        scored.append((g.hunt_odds(p.key, ai) * p.mult, p.key, ai))
    return max(scored)


def take_postings(g):
    for j in list(g.offers):
        if len(g.jobs) >= D.MAX_ACTIVE_JOBS - 2:
            return
        if j["type"] == "contract" and hack.estimate(g, j["target"]) > 0.65 and g.rank >= 1:
            yield act("jobs", f"offer:{j['id']}")
        elif j["type"] == "buyer" and screens.job_ready(g, j):
            yield act("jobs", f"offer:{j['id']}")


def do_a_gig(g):
    """Returns True if it spent time on one."""
    mine = [j for j in g.jobs if j["type"] == "gig" and can_reach(g, j["district"], j["hours"])]
    if not mine:
        offers = [j for j in g.offers if j["type"] == "gig" and g.gig_odds(j) >= 0.5
                  and can_reach(g, j["district"], j["hours"])]
        if not offers or len(g.jobs) >= D.MAX_ACTIVE_JOBS:
            return False
        pick = max(offers, key=lambda j: j["pay"] * g.gig_odds(j))
        yield act("jobs", f"offer:{pick['id']}")
        mine = [pick]
    job = mine[0]
    if not (yield from go(g, job["district"], job["hours"])):
        return False
    if any(j["id"] == job["id"] for j in g.jobs):
        yield act("jobs", f"job:{job['id']}")
    return True


def finale_supplies(g):
    if g.chapter < 5 or g.rank < 4 or g.ending:
        return
    short = 3 - sum(z["sev"] >= 3 for z in g.zerodays)
    ask = g.zero_ask("meridian", 3)
    if short > 0 and g.funds > ask * short * 1.1 and (yield from go(g, "under")):
        for _ in range(short):
            if g.funds >= ask:
                yield act("v:bazaar", "buy0:meridian")


def work(g):
    """Fill the day's remaining hours."""
    for _ in range(12):
        if g.dead or g.ending or g.strain > 78:
            return
        for j in list(g.jobs):
            if j["type"] == "buyer" and j in g.jobs and screens.job_ready(g, j):
                yield act("jobs", f"job:{j['id']}")
        yield from take_postings(g)
        yield from chat(g)
        target = best_hack(g)
        if target:
            if (yield from go(g, D.TARGET[target].district, D.HACK_HOURS)) and not hack.blocked(g, target):
                yield ("hack", target)
            continue
        if g.hp < 40:
            return
        if g.rank < 3 or g.heat >= 40:
            score, program, ai = best_program(g)
            if g.rank < 2 and (yield from do_a_gig(g)):
                continue
            if g.hours >= D.HUNT_HOURS:
                yield act("bounties", f"hunt:{program}", "\n" if ai else "m")
                continue
        # train up when there's money for it
        weak = min(("code", "net", "social"), key=lambda k: g.skills[k])
        if g.skills[weak] < 9 and g.cred > g.course_cost(weak) * 4 and can_reach(g, "heights", 4):
            if (yield from go(g, "heights", 4)):
                yield act("v:dojo", f"course:{weak}")
                continue
        if g.hours >= D.HUNT_HOURS:
            _, program, ai = best_program(g)
            yield act("bounties", f"hunt:{program}", "\n" if ai else "m")
            continue
        if g.hours >= D.EXPLORE_HOURS and g.hp > 60:
            yield ("explore",)
            continue
        return


def plan(g):
    while not g.dead and not g.ending:
        for chore in (desk_work, look_after_yourself, chat, move_money, shop, build_rigs, invest,
                      finale_supplies, work, manage_robots, desk_work):
            if g.dead or g.ending:
                return
            yield from chore(g)
        if g.district != "gutter" and can_reach(g, "gutter"):
            yield ("travel", "gutter")
        if not (g.dead or g.ending):
            yield ("sleep",)


# ------------------------------------------------------------- headless play
def resolve(g):
    """Answer every pending event the way the bot would."""
    g.update_rank()
    queue = g.take_events()
    while queue and not g.dead:
        e = queue.pop(0)
        if e.kind not in ("million", "ending"):
            e.choices[choose(g, e.tag, len(e.choices))][1]()
            g.update_rank()
            queue += g.take_events()


def apply(g, action):
    """Carry an action out directly on the engine. Returns (ok, text)."""
    verb = action[0]
    if verb == "travel":
        result = g.travel(action[1])
    elif verb == "sleep":
        result = g.sleep()
    elif verb == "explore":
        result = g.explore()
    elif verb == "hack":
        run = hack.Intrusion(g, action[1])
        while not run.over and not run.breached:
            ok, text = run.act(hack_move(g, run))
            if not ok:
                return ok, text
        result = run.take(payload_choice(g, run)) if run.breached and not run.over else (True, run.log[-1])
    else:
        _, screen, key, press, amount = action
        opt = next((o for o in screens.listing(g, screen)[2] if o.key == key), None)
        if opt is None:
            return False, f"no row {key!r} on {screen}"
        result = opt.perform(press, amount)
    resolve(g)
    return result


def autoplay(g, max_days=1500, on_day=None):
    """Play headlessly until an ending, death or the day limit. Returns refused actions."""
    refused = []
    for action in plan(g):
        if g.day > max_days:
            break
        ok, text = apply(g, action)
        if not ok:
            refused.append((g.day, action, text))
            if len(refused) > 200:
                break
        if action[0] == "sleep" and on_day:
            on_day(g)
    return refused
