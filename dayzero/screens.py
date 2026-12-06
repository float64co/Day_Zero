"""What every list screen offers. No curses, so the bot and the UI share one rulebook."""

from . import data as D
from . import hack
from .base import money, qty


class Ask:
    """An action that first needs a number from the player."""

    def __init__(self, title, text, maximum, call, is_money=True):
        self.title = title
        self.text = text
        self.maximum = maximum
        self.call = call
        self.is_money = is_money


class Opt:
    def __init__(self, key, label, detail="", enabled=True, run=None, keys=None, tone="",
                 open=None, target=None):
        self.key = key
        self.label = label
        self.detail = detail
        self.enabled = enabled
        self.actions = dict(keys or {})       # key character -> callable or Ask
        if run is not None:
            self.actions["\n"] = run
        self.tone = tone                      # color hint
        self.open = open                      # screen this row leads to
        self.target = target                  # intrusion this row starts

    def perform(self, press="\n", amount=None):
        """Carry the action out without a UI. amount=None means the maximum."""
        action = self.actions[press]
        if isinstance(action, Ask):
            n = action.maximum if amount is None else amount
            return action.call(n)
        return action()


def price(n, g, dirty=True, locked=0):
    if locked > g.rank:
        return f"needs {D.RANKS[locked][0]}", False
    return money(n), (g.funds if dirty else g.cred) >= n


# ------------------------------------------------------------- shared rows
def talk_rows(g, venue):
    out = []
    for key in g.people(venue):
        name = D.NPCS[key][1]
        step = g.npc_step(key)
        ready = bool(step) and g.need_met(step[0]) and not (key == "kestrel" and not g.flags.get("signal"))
        mark = "  (!)" if ready else "" if step else "  (done)"
        detail = "They have something for you." if ready else "Hear them out." if step else "Nothing new."
        out.append(Opt(f"talk:{key}", f"Talk to {name}{mark}", detail, True,
                       run=lambda k=key: g.talk(k), tone="good" if ready else "story"))
    return out


def rig_rows(g, venue):
    out = []
    for r in D.RIGS:
        if venue in r.venues:
            have = g.rigs.get(r.key, 0)
            ok = g.funds >= r.price and g.slots_used() < D.HOMES[g.home].slots
            out.append(Opt(f"rig:{r.key}", f"{r.name:<22}{money(r.price):>9}  {r.cu:>4} compute  x{have}",
                           f"{r.desc} Power {money(r.power)}/day.", ok, run=lambda k=r.key: g.buy_rig(k)))
    return out


def deck_rows(g, venue):
    out = []
    for i, d in enumerate(D.DECKS):
        if d.venue == venue:
            if g.deck >= i:
                label, ok = "OWNED" if g.deck == i else "outclassed", False
            else:
                label, ok = price(d.price, g, True, d.rank)
            out.append(Opt(f"deck:{i}", f"{d.name:<22}{label:<12}  power +{d.power:g}, trace x{d.trace:g}",
                           d.desc, ok, run=lambda i=i: g.buy_deck(i)))
    return out


def item_rows(g, *keys):
    out = []
    for k in keys:
        name, cost, desc = D.ITEMS[k]
        out.append(Opt(f"item:{k}", f"{name:<22}{money(cost):>9}  x{g.items[k]}", desc + "  (M buys 5)",
                       g.funds >= cost, run=lambda k=k: g.buy_item(k),
                       keys={"m": lambda k=k: g.buy_item(k, 5)}))
    return out


def sell_bug_rows(g):
    return [Opt(f"sell:{z['id']}", f"Sell {z['name']:<16}{D.PRODUCTS[z['product']].name:<18}"
                f"{D.SEVERITY[z['sev']][0]:<9}{money(g.zero_value(z)):>9}",
                "Hot money, a little heat. The market saturates if you dump.", True,
                run=lambda i=z["id"]: g.sell_zero(i)) for z in g.zerodays]


def report_rows(g):
    return [Opt(f"report:{z['id']}", f"Report {z['name']:<14}{D.PRODUCTS[z['product']].name:<18}"
                f"{D.SEVERITY[z['sev']][0]:<9}{money(g.report_value(z)):>9}",
                "Responsible disclosure: less money, but clean. Bastion remembers.", True,
                run=lambda i=z["id"]: g.report_zero(i)) for z in g.zerodays]


def data_rows(g, verb):
    out = []
    for d in g.data:
        if verb == "sell":
            out.append(Opt(f"data:{d['id']}", f"Sell {d['name']:<38}{money(d['value']):>9}",
                           "Hot money.", True, run=lambda i=d["id"]: g.sell_data(i)))
        else:
            out.append(Opt(f"leak:{d['id']}", f"Leak {d['name']}",
                           "Free to everyone. Choir rep and a bit of your soul back.", True,
                           run=lambda i=d["id"]: g.leak_data(i)))
    return out


def wash_row(g, venue):
    left = g.wash_max(venue)
    return Opt("wash", f"Launder hot crypto   fee {g.wash_fee(venue):.0%}, up to {money(left)} now",
               f"Daily limit {money(g.wash_limit(venue))}, grows with rank and reputation.", left > 0,
               run=Ask("LAUNDER", "How much hot crypto goes in the tumbler?", left,
                       lambda n: g.launder(venue, n)))


def repay_row(g):
    top = int(min(g.debt, g.funds))
    return Opt("repay", f"Repay Sable          owed {money(g.debt)}" + (f", due day {g.debt_due}" if g.debt else ""),
               f"Interest {D.DEBT_RATE:.1%} a day. Overdue tabs are collected by hand.", top > 0,
               run=Ask("REPAY", "Settle up.", top, g.repay), tone="bad" if g.debt else "")


# ------------------------------------------------------------------ venues
def v_mama(g):
    return [Opt("noodles", f"Bowl of noodles      {'free' if g.flags.get('family') else '¢12'}, 1h",
                "-18 strain, and Mama hears things.", g.hours >= 1, run=g.noodles),
            Opt("heal", f"Patch-up             {money(g.heal_cost('mama')) if g.hp < 100 else 'not needed'}, 1h, up to +35 health",
                "A stapler and a lot of love.", g.hp < 100, run=lambda: g.heal("mama"))]


def v_scrap(g):
    return rig_rows(g, "scrap") + deck_rows(g, "scrap") + item_rows(g, "proxy", "stim")


def v_pixel(g):
    return [repay_row(g),
            Opt("borrow", f"Borrow from Sable    up to {money(g.loan_limit())}",
                "'Money now, kneecaps later.'", g.loan_limit() > 0,
                run=Ask("BORROW", "'How much, sweetie?'", g.loan_limit(), g.borrow)),
            Opt("bribe", f"Have a file lost     {money(g.bribe_cost())} for -30 heat",
                "Sable knows a sergeant.", g.heat >= 1, run=g.bribe)]


def v_wire(g):
    out = [Opt("heal", f"Full repair          {money(g.heal_cost('wire')) if g.hp < 100 else 'not needed'}, 1h", "Good as new. Newer.",
               g.hp < 100, run=lambda: g.heal("wire")),
           Opt("therapy", f"Humanity therapy     {money(g.therapy_cost())} clean, 3h, +18",
               "Talk to a person who is mostly a person.", g.humanity < 100, run=g.therapy)]
    for i in D.IMPLANTS:
        if i.key in g.implants:
            label, ok = "INSTALLED", False
        else:
            label, ok = price(g.implant_price(i.key), g, True, i.rank)
        out.append(Opt(f"implant:{i.key}", f"{i.name:<24}{label:<14} humanity -{i.humanity}", i.desc, ok,
                       run=lambda k=i.key: g.buy_implant(k)))
    return out


def v_casino(g):
    return [Opt("gamble", f"Play pachinko        bet up to {money(g.gamble_limit())}, 1h",
                "Calms the nerves, drains the wallet. Unless you have a backdoor...",
                g.gamble_limit() > 0 and g.hours >= 1,
                run=Ask("PACHINKO", "How many creds on the machine?", g.gamble_limit(), g.gamble))]


def v_crane(g):
    return [wash_row(g, "crane")] + data_rows(g, "sell")


def v_chandler(g):
    out = rig_rows(g, "chandler")
    for i, v in enumerate(D.VEHICLES):
        if v.venue == "chandler":
            ok = g.vehicle < i and g.funds >= v.price
            label = "OWNED" if g.vehicle >= i else money(v.price)
            out.append(Opt(f"vehicle:{i}", f"{v.name:<22}{label:>9}", v.desc, ok,
                           run=lambda i=i: g.buy_vehicle(i)))
    return out + item_rows(g, "medkit")


def v_pit(g):
    return [Opt("fight", f"Step into the pit    2h. Street power {g.street_power()}",
                "Win a purse and street skill. Lose teeth.", g.hours >= 2 and g.hp >= 25, run=g.pit_fight)]


def v_bastion(g):
    return [Opt("programs", "Browse bounty programs ▸", "Also reachable from your cyberdeck.", True,
                open="bounties")] + report_rows(g)


def v_compute(g):
    return rig_rows(g, "compute")


def v_dojo(g):
    out = []
    for k, desc in D.SKILLS.items():
        capped = g.skills[k] >= 9
        cost = "maxed" if capped else money(g.course_cost(k))
        out.append(Opt(f"course:{k}", f"{k.upper():<8}{g.skills[k]:>3}   4h course   {cost}", desc,
                       not capped and g.hours >= 4 and g.cred >= g.course_cost(k),
                       run=lambda k=k: g.course(k)))
    return out


def v_banker(g):
    out = [Opt("lawyer", f"{'Fire' if g.lawyer else 'Retain'} a lawyer        ~{money(g.lawyer_fee())}/day",
               "Shorter sentences, less seized, two extra strikes.", True, run=g.toggle_lawyer),
           Opt("bribe", f"Discreet donation    {money(g.bribe_cost())} for -30 heat", "", g.heat >= 1, run=g.bribe)]
    for biz in D.SHELLS:
        label, ok = price(g.biz_price(biz), g, True, biz.rank)
        owned = g.shells.get(biz.key, 0)
        out.append(Opt(f"biz:{biz.key}", f"{biz.name:<24}{label:<12} washes {money(biz.amount)}/day x{owned}",
                       f"SHELL: launders automatically each night ({D.SHELL_FEE:.0%} fee). {biz.desc} M buys max.",
                       ok and owned < biz.limit, run=lambda k=biz.key: g.buy_biz(k),
                       keys={"m": lambda k=biz.key: buy_max(g, k)}))
    for biz in D.VENTURES:
        label, ok = price(g.biz_price(biz), g, False, biz.rank)
        owned = g.ventures.get(biz.key, 0)
        out.append(Opt(f"biz:{biz.key}", f"{biz.name:<24}{label:<12} earns  {money(biz.amount)}/day x{owned}",
                       f"VENTURE: CLEAN creds only. {biz.desc} M buys max.",
                       ok and owned < biz.limit, run=lambda k=biz.key: g.buy_biz(k),
                       keys={"m": lambda k=biz.key: buy_max(g, k)}))
    out.append(Opt("retire", f"RETIRE to a private island   (net worth {money(D.RETIRE_AT)})",
                   "One of the ways this ends.", g.can_retire(), run=g.retire,
                   tone="good" if g.can_retire() else ""))
    return out


def buy_max(g, key):
    n = 0
    while True:
        ok, text = g.buy_biz(key)
        if not ok:
            return (True, f"Bought {n}.") if n else (ok, text)
        n += 1


def v_nyx(g):
    return item_rows(g, "proxy", "stim")


def v_towergear(g):
    return deck_rows(g, "towergear") + item_rows(g, "proxy", "medkit", "stim")


def v_choir(g):
    return data_rows(g, "leak") + [
        Opt(f"publish:{z['id']}", f"Publish {z['name']} ({D.PRODUCTS[z['product']].name})",
            "Full disclosure. Choir loves it. Everyone else patches in a panic.", True,
            run=lambda i=z["id"]: g.publish_zero(i)) for z in g.zerodays]


def v_bazaar(g):
    out = [wash_row(g, "bazaar"),
           Opt("jailbreak", "Jailbroken ORACLE access   " +
               ("OWNED" if "jailbreak" in g.unlocked else money(D.JAILBREAK_PRICE)),
               "ORACLE-9 that never refuses. Tokens cost extra.",
               "jailbreak" not in g.unlocked and g.funds >= D.JAILBREAK_PRICE, run=g.buy_jailbreak)]
    out += deck_rows(g, "bazaar") + sell_bug_rows(g) + data_rows(g, "sell")
    for k, p in D.PRODUCTS.items():
        if k != "settle" and (p.hardness <= 2 + g.rank * 2):
            ask = g.zero_ask(k, 3)
            out.append(Opt(f"buy0:{k}", f"Buy 0-day: {p.name:<18} High    {money(ask):>9}",
                           "Pre-owned. The broker swears it's exclusive.", g.funds >= ask,
                           run=lambda k=k: g.buy_zero(k, 3)))
    return out


def v_concourse(g):
    return rig_rows(g, "concourse") + item_rows(g, "medkit", "proxy") + [
        Opt("retire", f"One-way ticket: RETIRE      (net worth {money(D.RETIRE_AT)})", "Leave it all behind, rich.",
            g.can_retire(), run=g.retire, tone="good" if g.can_retire() else "")]


def venue(g, key):
    name, blurb = D.VENUES[key]
    rows = talk_rows(g, key) + globals()[f"v_{key}"](g)
    intro = [blurb]
    if key in ("crane", "bazaar"):
        intro.append(f"Hot crypto {money(g.hot)}. Washed today {money(g.washed_today[key])}.")
    if key in ("scrap", "chandler", "compute", "concourse"):
        intro.append(f"Rig slots {g.slots_used()}/{D.HOMES[g.home].slots}. Total compute {qty(g.compute())}.")
    if not rows:
        rows = [Opt("nothing", "(nothing for you here right now)", "", False)]
    return name.upper(), intro, rows, ""


# ------------------------------------------------------------------- deck
def safehouse(g):
    out = []
    for i, h in enumerate(D.HOMES):
        if i == g.home:
            label, ok = "HOME", False
        elif i < g.home:
            label, ok = "-", False
        else:
            label, ok = price(h.deposit, g, False, h.rank)
        out.append(Opt(f"home:{i}", f"{h.name:<22}{label:<22}{h.slots:>3} slots  {money(h.rent)}/day", h.desc, ok,
                       run=lambda i=i: g.buy_home(i)))
    for k, n in g.rigs.items():
        if n:
            out.append(Opt(f"sellrig:{k}", f"Sell a {D.RIG[k].name} (x{n})  for {money(D.RIG[k].price * 0.55)}",
                           "", True, run=lambda k=k: g.sell_rig(k)))
    intro = [f"Rig slots {g.slots_used()}/{D.HOMES[g.home].slots}.  Nightly bills {money(g.daily_costs())} "
             f"(power {money(g.power_bill())})."]
    return "SAFEHOUSE", intro, out, ""


def compute(g):
    out = []
    for ch, label in D.CHANNELS.items():
        pips = "■" * g.alloc[ch] + "·" * (4 - g.alloc[ch])
        yields = {"infer": f"+{qty(g.token_gen())}k tok/night", "fuzz": f"{g.fuzz_rate():.0f} pts/night",
                  "mine": f"~{money(g.mining_income())}/night", "crack": f"{g.cu('crack'):.0f} compute"}[ch]

        def up(c=ch):
            g.alloc[c] = (g.alloc[c] + 1) % 5
            return True, ""

        def down(c=ch):
            g.alloc[c] = (g.alloc[c] - 1) % 5
            return True, ""

        out.append(Opt(f"alloc:{ch}", f"{label:<42}{pips}  {yields}", "Enter raises the weight, X lowers it.",
                       True, run=up, keys={"x": down}))
    for k, p in D.PRODUCTS.items():
        if k == "settle":
            continue

        def focus(k=k):
            if g.fuzz_focus != k:
                g.fuzz_focus, g.fuzz_points = k, g.fuzz_points * 0.25
            return True, f"Fuzzer now chewing on {D.PRODUCTS[k].name}."

        mark = "▶" if g.fuzz_focus == k else " "
        eta = f"{g.fuzz_need(k) / g.fuzz_rate():.0f} nights" if g.fuzz_rate() else "-"
        out.append(Opt(f"focus:{k}", f"{mark} Fuzz target: {p.name:<20} bug value ~{money(p.value):<9}{eta}",
                       "Switching targets throws away most progress.", True, run=focus))
    for c in D.COINS:
        def mine(k=c.key):
            g.mine_coin = k
            return True, f"Mining {k}."

        mark = "▶" if g.mine_coin == c.key else " "
        out.append(Opt(f"coin:{c.key}", f"{mark} Mine {c.name}", c.desc, True, run=mine))
    pct = min(99, int(100 * g.fuzz_points / g.fuzz_need()))
    intro = [f"Total compute {qty(g.compute())} (HARD skill adds 5%/level).  "
             f"Fuzzing {D.PRODUCTS[g.fuzz_focus].name}: {pct}%"]
    return "COMPUTE", intro, out, "Enter raise/select  X lower  Esc/Bksp back"


def models(g):
    out = []
    for m in D.MODELS:
        mark = "▶" if g.model == m.key else " "
        if m.key not in g.unlocked:
            how = {"jailbreak": "buy at the Black Bazaar", "leviathan": "steal Prometheus Lab's weights",
                   "kestrel": "someone has to trust you"}[m.unlock]
            label = "???" if m.key == "kestrel" else m.name
            out.append(Opt(f"use:{m.key}", f"  {label:<24}LOCKED: {how}", m.desc, False,
                           run=lambda k=m.key: g.set_model(k)))
            continue
        ok, why = g.model_ready(m.key)
        source = f"local, needs {m.need} CU" if m.local else f"API {g.token_price[m.key]:.2f}¢/k"
        out.append(Opt(f"use:{m.key}", f"{mark} {m.name:<24}q{m.q:<4g}{source:<20}{qty(g.tokens[m.key]):>7}k",
                       m.desc + ("" if m.local else "  B buys tokens."), ok or not m.local,
                       run=lambda k=m.key: g.set_model(k),
                       keys={} if m.local else {"b": Ask(
                           f"BUY {m.name.upper()} TOKENS", f"{g.token_price[m.key]:.2f}¢ per thousand. "
                           f"How many thousands? Max {qty(g.max_tokens(m.key))}.", g.max_tokens(m.key),
                           lambda n, k=m.key: g.buy_tokens(k, n), is_money=False)}))
    intro = [f"Active: {D.MODEL[g.model].name}. Swarm burns {g.agent_drain()}k tokens a night.",
             "Local models make their own tokens from the Inference share of your compute."]
    return "LANGUAGE MODELS", intro, out, "Enter activate  B buy tokens  Esc/Bksp back"


def agents(g):
    out = [Opt(f"agent:{a.key}", f"{a.name:<24}x{g.agents[a.key]:<4}{a.tokens:>3}k tokens each/night", a.desc, True,
               run=lambda k=a.key: g.set_agent(k, 1), keys={"x": lambda k=a.key: g.set_agent(k, -1)})
           for a in D.AGENTS]
    have = g.tokens[g.model]
    nights = f"{have / g.agent_drain():.1f}" if g.agent_drain() else "∞"
    intro = [f"Slots {g.agents_running()}/{g.agent_slots()} (more with rank).  Model quality "
             f"{g.quality():g}.  Token runway: {nights} nights."]
    return "AGENT SWARM", intro, out, "Enter spawn one  X kill one  Esc/Bksp back"


def robots(g):
    out = []
    for r in D.ROBOTS:
        have = sum(n for k, n in g.robots.items() if k.startswith(r.key + ":"))
        down = sum(n for k, n in g.robots_broken.items() if k.startswith(r.key + ":"))
        tail = f"x{have}" + (f" ({down} down)" if down else "")
        out.append(Opt(f"robot:{r.key}", f"{r.name:<22}{r.kind:<6}from {money(r.price):>8}  {tail}",
                       f"{r.desc} Needs rank {D.RANKS[r.rank][0]}.", True, open=f"robot:{r.key}"))
    cost = g.robot_repair_cost()
    out.append(Opt("repair", f"Repair broken robots  x{g.robots_down()}  {money(cost)}",
                   "Downed robots earn nothing until fixed.", bool(g.robots_broken) and g.funds >= cost,
                   run=g.repair_robots))
    nightly = sum(g.robot_income(*g.split_robot(k)) * (n - g.robots_broken.get(k, 0)) for k, n in g.robots.items())
    intro = [f"Bays {g.robots_owned()}/{g.robot_slots()} (more with rank).  Working: "
             f"{g.robots_owned() - g.robots_down()}.  Expect about {money(nightly)} a night, less breakdowns.",
             "Hot robots pay hot crypto and add heat. Buy here or hijack them from corporate networks."]
    return "ROBOT FLEET", intro, out, "Enter open  Esc/Bksp back"


def robot_models(g, rkey):
    r = D.ROBOT[rkey]
    out = []
    for v, ver in enumerate(D.ROBOT_VERSIONS):
        key = f"{rkey}:{v}"
        label, ok = price(g.robot_price(rkey, v), g, True, g.robot_rank(rkey, v))
        ok = ok and g.robots_owned() < g.robot_slots()
        out.append(Opt(f"model:{key}", f"{ver.name:<7}{label:>10}  fails {ver.fail:>5.1%}  "
                       f"earns {money(g.robot_income(rkey, v)):>7}/night  own {g.robots.get(key, 0)}",
                       f"{r.kind.title()} money. Sells for {money(g.robot_price(rkey, v) * D.ROBOT_RESALE)}.  X sell one.",
                       ok, run=lambda r=rkey, v=v: g.buy_robot(r, v),
                       keys={"x": lambda r=rkey, v=v: g.sell_robot(r, v)}))
    intro = [f"{r.name}: {r.desc}", f"Bays {g.robots_owned()}/{g.robot_slots()}. A breakdown costs "
             f"{D.ROBOT_REPAIR:.0%} of the price to fix."]
    return r.name.upper(), intro, out, "Enter buy  X sell one  Esc/Bksp back"


def crypto(g):
    out = []
    for c in D.COINS:
        p, prev = g.coin_price[c.key], g.coin_prev[c.key]
        change = p / prev - 1
        shown = f"{p:,.4f}" if p < 10 else f"{p:,.0f}"
        out.append(Opt(
            f"coin:{c.key}", f"{c.key:<6}{shown:>10} {change:>+7.1%}   held {money(g.coin_value(c.key)):>9}",
            f"{c.name}: {c.desc}  B buy  S sell", True,
            run=Ask(f"BUY {c.key}", "Spend how many clean creds?", g.cred, lambda n, k=c.key: g.buy_coin(k, n)),
            keys={"b": Ask(f"BUY {c.key}", "Spend how many clean creds?", g.cred,
                           lambda n, k=c.key: g.buy_coin(k, n)),
                  "s": Ask(f"SELL {c.key}", "Sell how much (in creds)?", g.coin_value(c.key),
                           lambda n, k=c.key: g.sell_coin(k, n))},
            tone="good" if change > 0.05 else "bad" if change < -0.05 else ""))
    intro = [f"Clean {money(g.cred)}   Portfolio {money(g.coin_value())}   Exchange fee {D.EXCHANGE_FEE:.0%}",
             "KYC'd exchange: buy with clean creds. Mined coin lands here."]
    return "COIN EXCHANGE", intro, out, "Enter/B buy  S sell  Esc/Bksp back"


def bounties(g):
    out = []
    for p in D.PROGRAMS:
        ai = g.have_tokens(g.hunt_tokens(p.key))
        odds = g.hunt_odds(p.key, ai)
        out.append(Opt(
            f"hunt:{p.key}", f"{p.name:<26}High pays {money(D.BOUNTY_PAY[3] * p.mult):>8}  odds {odds:>4.0%}"
            f"{' +AI ' + str(g.hunt_tokens(p.key)) + 'k' if ai else ''}",
            f"{p.desc} ({D.PRODUCTS[p.product].name})  M = hunt by hand, no tokens.", g.hours >= D.HUNT_HOURS,
            run=lambda k=p.key, ai=ai: g.hunt(k, ai), keys={"m": lambda k=p.key: g.hunt(k, False)}))
    out += report_rows(g)
    intro = [f"Each hunt takes {D.HUNT_HOURS}h.  Valid reports: {g.stats['reports']}   "
             f"Bastion rep: {g.rep['bastion']:+}"]
    return "BUG BOUNTIES", intro, out, "Enter hunt  M hunt by hand  Esc/Bksp back"


def jobs(g):
    out = []
    for j in g.jobs:
        where = D.DISTRICT[j["district"]].short if j["district"] else "ANY"
        out.append(Opt(f"job:{j['id']}", f"● {j['title'][:47]:<47} {money(j['pay']):>8} d{j['due']} {where}",
                       job_detail(g, j) + " X drops.", True, run=lambda i=j["id"]: g.work_job(i),
                       keys={"x": lambda i=j["id"]: g.drop_job(i)}, tone="good" if job_ready(g, j) else "story"))
    for j in g.offers:
        where = D.DISTRICT[j["district"]].short if j["district"] else "ANY"
        out.append(Opt(f"offer:{j['id']}", f"  {j['title'][:47]:<47} {money(j['pay']):>8} {j['days']}d {where}",
                       job_detail(g, j), len(g.jobs) < D.MAX_ACTIVE_JOBS, run=lambda i=j["id"]: g.accept_job(i)))
    intro = [f"● accepted ({len(g.jobs)}/{D.MAX_ACTIVE_JOBS}), Enter to work/deliver.  Others are open postings."]
    return "JOB BOARD", intro, out, "Enter accept/work  X drop  Esc/Bksp back"


def job_ready(g, j):
    if j["type"] == "gig":
        return j["district"] == g.district and g.hours >= j["hours"]
    if j["type"] == "buyer":
        return any(z["product"] == j["product"] and z["sev"] >= j["sev"] for z in g.zerodays)
    return False


def job_detail(g, j):
    if j["type"] == "gig":
        return f"GIG {j['hours']}h, {j['skill'].upper()}, odds {g.gig_odds(j):.0%}, clean pay. {j['desc']}"
    if j["type"] == "courier":
        return "COURIER: just arrive there in time. Hot pay."
    if j["type"] == "contract":
        t = D.TARGET[j["target"]]
        return f"CONTRACT: breach (tier {t.tier}), pick '{j['payload']}'. {j['desc']}"
    return f"ORDER: deliver a matching 0-day from your vault. {j['desc']}"


def stars(n):
    return "▮" * n + "▯" * (6 - n)


def scan(g):
    out = []
    for t in D.TARGETS:
        if t.district != g.district:
            continue
        st = g.targets[t.key]
        why = hack.blocked(g, t.key)
        odds = hack.estimate(g, t.key)
        flags = ("⌂" if st["backdoor"] else " ") + ("!" if st["alert"] >= 2 else " ")
        loot = "?????" if t.kind == "final" else "~" + money(t.loot * st["fill"])
        layers = "-".join(t.nodes)
        out.append(Opt(f"t:{t.key}", f"{t.name:<28}{stars(t.tier)} {layers:<12}{loot:>9} {odds:>4.0%} {flags}",
                       why or f"{t.desc[:52]} [{', '.join(D.PRODUCTS[p].name for p in t.products)}]",
                       not why, target=t.key,
                       tone="bad" if odds < 0.25 else "good" if odds > 0.7 else ""))
    intro = [f"TARGET                      TIER   LAYERS          LOOT  ODDS   ({D.HACK_HOURS}h per run)",
             "F firewall A auth H human S server I black-ice V vault   ⌂ backdoor ! alert"]
    if not out:
        out = [Opt("nothing", "(nothing worth scanning here)", "", False)]
    return "LOCAL NETWORKS", intro, out, ""


def deck(g):
    bugs = f"{len(g.zerodays)} 0-day(s), {len(g.data)} dump(s)"
    entries = (
        ("compute", f"Compute            {qty(g.compute())} units: mine, fuzz, infer, crack",
         "Decide what your iron does overnight."),
        ("models", f"Language models    {D.MODEL[g.model].name}", "Switch brains, buy API tokens."),
        ("agents", f"Agent swarm        {g.agents_running()}/{g.agent_slots()} running",
         "LLM agents that work while you sleep."),
        ("bounties", f"Bug bounties       hunt from anywhere, {D.HUNT_HOURS}h", "Legal money. Mostly."),
        ("robots", f"Robot fleet        {g.robots_owned() - g.robots_down()}/{g.robots_owned()} working",
         "Humanoid robots that earn clean or hot money overnight."),
        ("crypto", f"Coin exchange      portfolio {money(g.coin_value())}", "Speculate, or cash out mined coin."),
        ("safehouse", f"Safehouse          {D.HOMES[g.home].name}", "Move somewhere with more rig slots."),
        ("vault", f"Vault              {bugs}", "Your bugs, dumps and pending ransoms."),
    )
    out = [Opt(key, label, detail, True, open=key) for key, label, detail in entries]
    out.append(Opt("use:medkit", f"Use a trauma kit   x{g.items['medkit']}", "+45 health.", g.items["medkit"] > 0,
                   run=lambda: g.use_item("medkit")))
    out.append(Opt("use:stim", f"Pop a stim         x{g.items['stim']}", "+4 hours, +25 strain.",
                   g.items["stim"] > 0, run=lambda: g.use_item("stim")))
    intro = [f"Deck: {D.DECKS[g.deck].name}.  Burner relays x{g.items['proxy']}.  "
             f"Nightly bills {money(g.daily_costs())}."]
    return "CYBERDECK", intro, out, ""


LISTS = {"deck": deck, "safehouse": safehouse, "compute": compute, "models": models, "agents": agents,
         "robots": robots, "crypto": crypto, "bounties": bounties, "jobs": jobs, "scan": scan}
DECK_SCREENS = ("compute", "models", "agents", "robots", "safehouse", "crypto", "bounties")


def listing(g, screen):
    """(title, intro lines, options, key help) for any list screen."""
    if screen.startswith("v:"):
        return venue(g, screen[2:])
    if screen.startswith("robot:"):
        return robot_models(g, screen[6:])
    return LISTS[screen](g)
