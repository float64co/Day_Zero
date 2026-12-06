"""Static game content. Tune balance here. Every name in this file is fictional."""

from collections import namedtuple

HOURS_PER_DAY = 16
HACK_HOURS = 5
HUNT_HOURS = 5
EXPLORE_HOURS = 2
MAX_ACTIVE_JOBS = 6
START_CRED = 150
START_DEBT = 1_500
DEBT_DUE = 20                 # day
DEBT_RATE = 0.015             # per day
RETIRE_AT = 100_000_000
BACKDOOR_YIELD = 0.018          # of a target's loot, per day
LAWYER_RATE = 0.002           # of net worth per day

# name, net worth, scale (how big the daily limits and odd jobs get)
RANKS = [
    ("Script Kiddie", 0, 1),
    ("Lurker", 4_000, 2),
    ("Phreaker", 25_000, 4),
    ("Netrunner", 150_000, 10),
    ("Ghost", 900_000, 28),
    ("Zero-Day Broker", 6_000_000, 80),
    ("Cyber Baron", 40_000_000, 250),
    ("Sovereign", 250_000_000, 1000),
    ("Singularity", 1_500_000_000, 4000),
]

SKILLS = {
    "code": "Exploitation: popping boxes and finding bugs",
    "net": "Networks: telco, stealth, slower traces",
    "social": "Social engineering: phishing, deals, voices",
    "hard": "Hardware: more compute from the same iron",
    "street": "Street: fights, running, staying alive",
}
SKILL_CAP = 15

# ------------------------------------------------------------------- the city
District = namedtuple("District", "key name short x y police danger blurb venues")

DISTRICTS = [
    District("gutter", "Gutterside", "GUTTER", 4, 9, 0.7, 0.25,
             "Coffin hotels, steam vents and the smell of synth-pork. Home.", ("mama", "scrap")),
    District("neon", "Neon Row", "NEON ROW", 22, 6, 1.0, 0.20,
             "Pink light on wet asphalt. Fixers, rippers, and bad decisions.", ("pixel", "wire", "casino")),
    District("docks", "Port Sable", "DOCKS", 22, 11, 0.6, 0.35,
             "Cranes in the fog. The Syndicate unloads things with no serial numbers.", ("crane", "chandler", "pit")),
    District("heights", "Silicon Heights", "HEIGHTS", 41, 3, 1.4, 0.05,
             "Glass campuses where they burn a lake a day to train chatbots.", ("bastion", "compute", "dojo")),
    District("spire", "Exchange Spire", "SPIRE", 60, 6, 1.6, 0.05,
             "Banks stacked on banks. Even the pigeons wear lanyards.", ("banker",)),
    District("flats", "Antenna Flats", "ANTENNAS", 41, 9, 0.9, 0.20,
             "A rusting forest of cell masts. Your fillings pick up the news.", ("nyx", "towergear")),
    District("under", "The Undercity", "UNDERCITY", 41, 13, 0.3, 0.30,
             "Flooded metro tunnels, candle shrines to dead servers, no signal for cops.", ("choir", "bazaar")),
    District("sky", "Skyhook Terminal", "SKYHOOK", 62, 1, 2.0, 0.05,
             "The orbital elevator. Above the law, literally.", ("concourse",)),
]
DISTRICT = {d.key: d for d in DISTRICTS}
# roads drawn on the map
ROADS = [("gutter", "neon"), ("gutter", "docks"), ("neon", "heights"), ("neon", "flats"),
         ("docks", "under"), ("flats", "under"), ("flats", "spire"), ("heights", "spire"),
         ("spire", "sky")]

VENUES = {
    "mama": ("Mama Okafor's Noodles", "Hot broth, cheap patch-ups, neighborhood gossip."),
    "scrap": ("Scrap Market", "Salvaged GPUs and kitbashed decks, no refunds."),
    "pixel": ("The Dead Pixel", "Sable's booth. Loans, bribes, and a long memory."),
    "wire": ("Doc Wire, Ripperdoc", "Chrome installed while you wait. Mostly sterile."),
    "casino": ("Lucky Seven Pachinko", "The house always wins. Unless the house is yours."),
    "crane": ("Crane 9 (Fence)", "Washes hot money, buys hot data."),
    "chandler": ("Ship Chandler", "Things that fell off boats: accelerators, bikes."),
    "pit": ("The Fight Pit", "Bet your teeth. Learn the street."),
    "bastion": ("Bastion Bounty Hall", "White hats, lanyards, free cold brew."),
    "compute": ("HyperScale Outlet", "Enterprise iron, receipts included."),
    "dojo": ("CertForge Academy", "Pay money, get skills. Certificate optional."),
    "banker": ("Quill & Vane, Private Bankers", "Shells, ventures, lawyers, discretion."),
    "nyx": ("Phreaker Den", "Nyx keeps a payphone wired to everything."),
    "towergear": ("Tower Surplus", "Real decks for real runners."),
    "choir": ("Cipher Choir Sanctum", "Hacktivists, candles, and a voice in the speakers."),
    "bazaar": ("The Black Bazaar", "0-days, tumblers, jailbreaks. Ask no names."),
    "concourse": ("Skyhook Concourse", "Duty-free qubits and one-way tickets."),
}

# ------------------------------------------------------------------ software
# key: name, hardness (fuzzing), base broker value of a medium bug
Product = namedtuple("Product", "name hardness value")
PRODUCTS = {
    "tapnpay": Product("TapNPay POS", 1, 450),
    "opengate": Product("OpenGate VPN", 2, 1_600),
    "nimbus": Product("Nimbus Cloud", 3, 4_500),
    "lumen": Product("Lumen Browser", 5, 13_000),
    "synapse": Product("SynapseOS", 6, 20_000),
    "oracle": Product("ORACLE Agent API", 7, 30_000),
    "panopticon": Product("Panopticon", 7, 34_000),
    "signalnet": Product("SIGNALNET", 8, 22_000),
    "meridian": Product("MERIDIAN Core", 10, 60_000),
    "settle": Product("Settlement Ledger", 20, 500_000),
}
BUG_KINDS = ("RCE", "auth bypass", "use-after-free", "deserialization", "SQL injection",
             "sandbox escape", "prompt injection", "race condition", "heap overflow", "logic bug")
SEVERITY = {1: ("Low", 0.3), 2: ("Medium", 0.6), 3: ("High", 1.0), 4: ("Critical", 1.8), 5: ("Wormable", 3.0)}
BUG_NAMES = ("Heartburn", "LogJelly", "Sp3ctre", "Meltdrip", "Shellshocker", "BlueKeepsake",
             "RowSlammer", "PrintMare", "GhostCat", "Eternal Beige", "CitrusBleed", "regreSSHion",
             "Moo Cow", "POODLE II", "Thunderclap", "Dirty Pipette", "ZombieLoad", "KRACKle")

# ------------------------------------------------------------------- targets
Target = namedtuple("Target", "key name district kind tier loot products nodes desc")
# node codes: F firewall, A auth, H human, S server, I black ICE, V vault
TARGETS = [
    Target("router", "Unit 7's WiFi Router", "gutter", "home", 1, 220, ("opengate",), "FV",
           "Your neighbor still uses admin/admin. Probably."),
    Target("noodle", "Mama's Noodle POS", "gutter", "shop", 1, 340, ("tapnpay",), "FV",
           "A tip-jar skimmer is already in there. Not yours."),
    Target("pawn", "Lucky Pawn Camera NVR", "gutter", "shop", 2, 1_100, ("tapnpay", "opengate"), "FAV",
           "Pawnshop with a camera system older than you."),
    Target("loyalty", "Dead Pixel Loyalty DB", "neon", "shop", 1, 420, ("nimbus",), "AV",
           "Ten thousand drunk people's emails and card tails."),
    Target("casino", "Lucky Seven Casino", "neon", "corp", 3, 9_000, ("tapnpay", "nimbus"), "FHSV",
           "Pachinko floor, surveillance room, and a very fat cage."),
    Target("port", "Port Sable Manifests", "docks", "corp", 2, 1_900, ("opengate",), "FSV",
           "Whoever edits the manifest owns the container."),
    Target("kuroda", "Kuroda-kai Ledger", "docks", "syndicate", 3, 13_000, ("opengate", "lumen"), "FHIV",
           "The Syndicate's books. They will take this personally."),
    Target("hr", "Vanta HR Portal", "heights", "corp", 2, 2_400, ("nimbus", "lumen"), "AHV",
           "Salaries, SSNs, and 4,000 unread security trainings."),
    Target("helix", "Helix BioSystems", "heights", "corp", 4, 48_000, ("nimbus", "synapse"), "FHSIV",
           "Implant firmware and genome data. Doc Wire wants a look."),
    Target("prometheus", "Prometheus AI Lab", "heights", "ailab", 5, 320_000, ("oracle", "nimbus"), "FHSIV",
           "Frontier weights behind agent-guarded doors."),
    Target("creditu", "Neon Federal Credit Union", "spire", "bank", 3, 15_000, ("tapnpay", "meridian"), "FASV",
           "Small bank. Legacy COBOL. Sleepy SOC."),
    Target("coinhaven", "CoinHaven Exchange", "spire", "exchange", 4, 70_000, ("lumen", "nimbus"), "AHSIV",
           "'Funds are SAFU.' Famous last words."),
    Target("meridian", "Meridian Global Bank", "spire", "bank", 5, 450_000, ("meridian", "signalnet"), "FAHIV",
           "The vault of vaults. SMS two-factor, bless their hearts."),
    Target("vox", "Vox Mobile Switch", "flats", "telco", 2, 3_200, ("signalnet", "opengate"), "FAV",
           "Discount carrier. Own it and you own their text messages."),
    Target("omnitel", "OmniTel Backbone", "flats", "telco", 4, 55_000, ("signalnet", "synapse"), "FSAIV",
           "Every call in the sprawl routes through here."),
    Target("mesh", "Choir Rival Botnet C2", "under", "criminal", 3, 10_000, ("synapse", "opengate"), "FSIV",
           "Someone else's botnet. Finders keepers."),
    Target("police", "Panopticon Police Net", "under", "police", 4, 24_000, ("panopticon",), "FAHIV",
           "The cops' all-seeing eye, reachable through an old metro fiber."),
    Target("vanta", "Vanta Orbital Core", "sky", "corp", 6, 3_000_000, ("synapse", "oracle"), "FHSIIV",
           "The megacorp's crown jewels, in microgravity."),
    Target("ledger", "Global Settlement Ledger", "sky", "final", 6, 20_000_000, ("settle", "meridian"), "FASIIV",
           "Every debt on Earth, in one database."),
]
TARGET = {t.key: t for t in TARGETS}

NODE_NAMES = {"F": "FIREWALL", "A": "AUTH", "H": "HUMAN", "S": "SERVER", "I": "BLACK ICE", "V": "VAULT"}
NODE_TEXT = {
    "F": "A firewall squats on the perimeter, chewing packets.",
    "A": "A login portal. Two-factor, allegedly.",
    "H": "A tired employee stands between you and the next subnet.",
    "S": "An unpatched-looking app server hums in the dark.",
    "I": "BLACK ICE. It bites back, straight into your cortex.",
    "V": "The vault. Everything you came for is behind this.",
}
# method -> modifier per node; None means the method doesn't work there
NODE_MODS = {
    "exploit": {"F": 0, "A": -1, "H": -3, "S": 1.5, "I": -1, "V": 0},
    "social":  {"F": None, "A": 1.5, "H": 3, "S": None, "I": None, "V": -3},
    "brute":   {"F": -1, "A": 1.5, "H": None, "S": -2, "I": -2, "V": 0.5},
    "agent":   {"F": 0, "A": 0, "H": 1, "S": 0.5, "I": -1.5, "V": -0.5},
}

# ------------------------------------------------------------------ hardware
Deck = namedtuple("Deck", "name power trace price venue rank desc")
DECKS = [
    Deck("Cracked Handheld", 0, 1.0, 0, None, 0, "The screen has a spiderweb. So does the battery."),
    Deck("Kitbashed Deck", 1, 0.9, 900, "scrap", 0, "Zip ties and optimism."),
    Deck("Kobayashi Mk.III", 2.5, 0.8, 9_000, "towergear", 1, "The runner's workhorse."),
    Deck("Wraith-7", 4, 0.66, 110_000, "towergear", 3, "Military surplus. Very quiet."),
    Deck("Godhead Cortex Rig", 6, 0.52, 4_000_000, "bazaar", 4, "Jacks straight into your brainstem."),
]

Rig = namedtuple("Rig", "key name cu power price venues desc")
RIGS = [
    Rig("scrapgpu", "Salvaged GPU", 1, 3, 250, ("scrap",), "Smells like someone else's mining farm."),
    Rig("gaming", "Gaming Tower", 4, 12, 1_400, ("scrap", "chandler"), "RGB makes it compute faster."),
    Rig("accel", "H-900 Accelerator", 16, 38, 8_500, ("chandler", "compute"), "Export-controlled. Wink."),
    Rig("rack", "Inference Rack", 80, 160, 55_000, ("chandler", "compute"), "Loud as a jet, hot as one too."),
    Rig("pod", "Liquid-Cooled Pod", 400, 700, 360_000, ("compute",), "Needs its own river."),
    Rig("cluster", "Fusion Cluster", 2500, 3600, 2_800_000, ("compute", "concourse"), "A small sun in a box."),
]
RIG = {r.key: r for r in RIGS}

Home = namedtuple("Home", "name slots rent deposit rank desc")
HOMES = [
    Home("Coffin Pod", 2, 8, 0, 0, "Two meters by one. The fan is load-bearing."),
    Home("Studio Squat", 5, 50, 800, 1, "A window! It faces a wall."),
    Home("Loft with 3-Phase", 10, 260, 6_000, 2, "The landlord asks no questions about the amps."),
    Home("Dockside Warehouse", 20, 1_300, 45_000, 3, "Room for racks. And a forklift."),
    Home("Private Datacenter", 40, 7_000, 350_000, 4, "Your own raised floor."),
    Home("Arcology Penthouse", 100, 35_000, 3_000_000, 5, "The clouds are below you."),
]

CHANNELS = {"infer": "Inference  (tokens for local models)", "fuzz": "Fuzzing    (hunts 0-days overnight)",
            "mine": "Mining     (earns coin)", "crack": "Cracking   (boosts brute force)"}

# ------------------------------------------------------------------- LLMs
Model = namedtuple("Model", "key name local q need rate price refuse unlock desc")
MODELS = [
    Model("pith", "Pith-3B", True, 1, 1, 6.0, 0, 0.0, None, "Tiny open weights. Confidently wrong."),
    Model("babble", "Babble Turbo", False, 2, 0, 0, 3, 0.04, None, "Cheap API. Chatty. Hallucinates package names."),
    Model("mistwell", "Mistwell 70B", True, 3, 16, 2.5, 0, 0.0, None, "Solid open weights. Wants 16 compute."),
    Model("oracle", "ORACLE-9", False, 4, 0, 0, 16, 0.28, None, "Frontier API. Brilliant, with a safety team."),
    Model("jailbreak", "ORACLE-9 (jailbroken)", False, 4, 0, 0, 24, 0.0, "jailbreak", "Same brain, no conscience."),
    Model("leviathan", "Leviathan 2T", True, 5.5, 80, 1.4, 0, 0.0, "leviathan", "Stolen frontier weights. Wants 80 compute."),
    Model("kestrel", "KESTREL", True, 7, 40, 1.6, 0, 0.0, "kestrel", "It isn't a model. It chose you."),
]
MODEL = {m.key: m for m in MODELS}
JAILBREAK_PRICE = 14_000

Agent = namedtuple("Agent", "key name tokens desc")
AGENTS = [
    Agent("bounty", "Bounty Triage Swarm", 20, "Files bug reports for clean money. Weak models file slop."),
    Agent("trader", "Alpha Trader", 15, "Rebalances your coins. Weak models buy the top."),
    Agent("phisher", "Phish Composer", 25, "Spear-phishing at scale. Hot money, some heat."),
    Agent("recon", "Recon Crawler", 10, "Maps targets; lowers their alert and adds intel."),
    Agent("research", "Vuln Researcher", 30, "Reads decompiled code all night. Feeds the fuzzer."),
]
AGENT = {a.key: a for a in AGENTS}

# ------------------------------------------------------------------- robots
RobotType = namedtuple("RobotType", "key name kind price rate rank heat desc")
RobotVer = namedtuple("RobotVer", "name fail price income")
ROBOTS = [
    RobotType("busker", "Busker Bot", "clean", 1_200, 0.033, 1, 0.0, "Dances for tips. Legit. Mostly."),
    RobotType("mule", "Courier Mule", "hot", 2_000, 0.045, 1, 0.15, "Carries parcels nobody asks about."),
    RobotType("clerk", "Night Clerk", "clean", 15_000, 0.034, 2, 0.0, "Staffs a 24h kiosk. Never sleeps, never talks."),
    RobotType("enforcer", "Debt Enforcer", "hot", 45_000, 0.046, 3, 0.35, "Collects. Politely, then not."),
    RobotType("fixer", "Fixer Droid", "clean", 320_000, 0.035, 4, 0.0, "Repairs gear across the sprawl on contract."),
    RobotType("infil", "Infiltrator", "hot", 2_400_000, 0.047, 5, 0.3, "Walks into places, walks out with things."),
    RobotType("concierge", "Concierge Companion", "clean", 28_000_000, 0.036, 6, 0.0,
              "Charming. Runs a very exclusive membership."),
]
ROBOT = {r.key: r for r in ROBOTS}
# Each version of a robot costs more, earns more and breaks down less often.
ROBOT_VERSIONS = [
    RobotVer("Mk I", 0.30, 1.0, 1.0),
    RobotVer("Mk II", 0.18, 2.0, 1.8),
    RobotVer("Mk III", 0.09, 3.6, 3.2),
    RobotVer("Mk IV", 0.035, 6.0, 5.5),
]
ROBOT_REPAIR = 0.06          # of a robot's price, per breakdown
ROBOT_RESALE = 0.5
ROBOT_HIJACK_KINDS = ("corp", "ailab", "syndicate", "bank", "exchange", "telco")

# ------------------------------------------------------------------- crypto
Coin = namedtuple("Coin", "key name base vol drift desc")
COINS = [
    Coin("BTX", "BitShard", 42_000, 0.035, 0.004, "Digital gold. Digital boredom."),
    Coin("ETRN", "Etherion", 2_400, 0.055, 0.004, "World computer, world gas fees."),
    Coin("NOX", "Noxcoin", 180, 0.07, 0.003, "Private. Loved by people like you."),
    Coin("DOGGO", "DoggoCoin", 0.12, 0.22, -0.004, "Much volatile. Very rug."),
    Coin("SLOP", "SlopAI Token", 3.5, 0.18, -0.002, "A whitepaper written by a chatbot."),
]
COIN = {c.key: c for c in COINS}
EXCHANGE_FEE = 0.01
MINE_YIELD = 9           # credits per compute per day at base prices

# -------------------------------------------------------------- money plumbing
Biz = namedtuple("Biz", "key name amount price limit rank desc")
SHELLS = [
    Biz("laundromat", "Laundromat Chain", 900, 4_000, 6, 0, "Coin-op. The coins are NOX."),
    Biz("arcade", "VR Arcades", 12_000, 55_000, 6, 2, "Cash business, nobody counts the headsets."),
    Biz("fintech", "Neobank 'Frictionless'", 180_000, 700_000, 6, 4, "Compliance team of one. It's a bot."),
    Biz("sovereign", "Island Reinsurance Co.", 4_000_000, 12_000_000, 8, 6, "The island is mostly paper."),
]
VENTURES = [
    Biz("vending", "Smart Vending Route", 240, 7_500, 8, 1, "Legit. Boring. Beautiful."),
    Biz("reseller", "Token Reseller", 1_900, 55_000, 8, 2, "Buy compute wholesale, mark it up, say 'AI'."),
    Biz("pentest", "Red Team Consultancy", 13_000, 380_000, 8, 3, "Bill corps to do what you did for free."),
    Biz("haven", "Offshore Data Haven", 100_000, 2_800_000, 8, 4, "No subpoenas, no questions."),
    Biz("bank", "Your Own Bank", 880_000, 24_000_000, 8, 5, "The final form of crime."),
    Biz("orbital", "Orbital Server Farm", 7_000_000, 180_000_000, 10, 6, "Cooling is free in space."),
]
SHELL = {b.key: b for b in SHELLS}
VENTURE = {b.key: b for b in VENTURES}
SHELL_FEE = 0.08
FENCE_FEE = 0.28
MIXER_FEE = 0.16
FENCE_LIMIT = 2_500          # per day, times rank scale
MIXER_LIMIT = 5_000

# ------------------------------------------------------------------- the body
Implant = namedtuple("Implant", "key name price humanity rank desc")
IMPLANTS = [
    Implant("coproc", "Neural Coprocessor", 6_000, 14, 1, "+3 hours every day."),
    Implant("synapse", "Synaptic Accelerator", 18_000, 12, 2, "+1.5 power on every intrusion."),
    Implant("voice", "Silver Tongue Modulator", 4_500, 8, 0, "+2 social engineering."),
    Implant("reflex", "Reflex Wires", 3_500, 10, 0, "+3 in street fights."),
    Implant("armor", "Subdermal Weave", 12_000, 12, 1, "Halves physical damage."),
    Implant("cortex", "Cortex Firewall", 40_000, 10, 2, "Black ICE does a third of the damage."),
    Implant("swarm", "Corpus Callosum Bridge", 250_000, 15, 3, "+2 agent slots."),
]
IMPLANT = {i.key: i for i in IMPLANTS}

Vehicle = namedtuple("Vehicle", "name saves price venue desc")
VEHICLES = [
    Vehicle("Transit Pass", 0, 0, None, "Crowded, slow, smells of ozone."),
    Vehicle("Kanzaki Streetbike", 1, 3_800, "chandler", "Travel is an hour faster."),
    Vehicle("Aerodyne AV", 3, 220_000, "chandler", "Flying car. Every trip takes one hour."),
]

ITEMS = {
    "proxy": ("Burner Relay", 180, "Cuts 35 trace during an intrusion."),
    "medkit": ("Trauma Kit", 250, "+45 health."),
    "stim": ("Overclock Stim", 120, "+4 hours today, +25 strain."),
}

FACTIONS = {
    "bastion": ("Bastion", "White hats. Pay better as they trust you."),
    "choir": ("Cipher Choir", "Hacktivists. Love leaks, hate ransomware."),
    "syndicate": ("Syndicate", "Organized crime. Better fees, worse tempers."),
    "corps": ("Corps", "The megacorps. Their patience is a line item."),
}

# ------------------------------------------------------------- bug bounties
Program = namedtuple("Program", "key name product mult diff desc")
PROGRAMS = [
    Program("cornershop", "CornerShop Co-op", "tapnpay", 0.5, 0, "Pays in credit and gratitude."),
    Program("gatekeep", "OpenGate Foundation", "opengate", 0.9, 2.5, "Open source, tight budget."),
    Program("nimbus", "Nimbus Cloud VRP", "nimbus", 1.8, 4.5, "Fair triage, slow payout."),
    Program("lumen", "Lumen Browser Rewards", "lumen", 3.5, 7, "Hardened target. Fat checks."),
    Program("synapse", "SynapseOS Safety", "synapse", 5.5, 8.5, "Bugs in people's heads."),
    Program("oracle", "ORACLE Red Team", "oracle", 7, 9.5, "Make the model say the bad word."),
    Program("signalnet", "Carrier Consortium", "signalnet", 11, 11, "They deny the protocol is broken."),
    Program("meridian", "Meridian Private Program", "meridian", 18, 13, "Invitation-flavored money."),
]
PROGRAM = {p.key: p for p in PROGRAMS}
BOUNTY_PAY = {1: 160, 2: 650, 3: 2_200, 4: 8_000}

# ------------------------------------------------------------------- people
# step: (need, ask text, thanks text, reward dict)
NPCS = {
    "mama": ("mama", "Mama Okafor", [
        (("hacked", "noodle"), "'Some parasite is in my register. Get into my POS and look.'",
         "'You pulled the skimmer! Eat. And take this.'", {"cred": 200, "item": ("medkit", 2)}),
        (("pay", 2_000), "'My grandson owes the Fight Pit 2000. I can't.'",
         "'You are family now. Family eats free.' (Cheap healing forever.)", {"flag": "family", "street": 6}),
        (("hacked", "pawn"), "'That pawnshop has my late husband's watch on camera. Prove it.'",
         "'The footage! That thief.' She hands you a shoebox of old coins.", {"cred": 6_000, "rep": ("choir", 10)}),
    ]),
    "sable": ("pixel", "Sable", [
        (("nodebt",), "'You owe me, sweetie. Zero that tab and we'll talk real work.'",
         "'Paid in full. I like you.' (Fixer contracts pay 25% more.)", {"flag": "sable_vip", "item": ("proxy", 3)}),
        (("hacked", "casino"), "'Lucky Seven shorted me. Walk their floor, digitally.'",
         "'Delicious.' She slides a credstick across the table.", {"cred": 7_000, "rep": ("syndicate", 10)}),
        (("hacked", "coinhaven"), "'CoinHaven froze a friend's wallet. Unfreeze their whole month.'",
         "'You're a legend.' A shell company changes hands.", {"shell": "arcade", "rep": ("syndicate", 15)}),
    ]),
    "wire": ("wire", "Doc Wire", [
        (("hacked", "helix"), "'Helix bricked my patients' implants. I need their firmware server.'",
         "'Signed firmware... bless you.' (Chrome costs 40% less.)", {"flag": "doc_friend", "humanity": 20}),
    ]),
    "nyx": ("nyx", "Nyx the Phreaker", [
        (("skill", "net", 3), "'Come back when you can hear a trunk line. Networks 3.'",
         "'Not bad. Here, relays. Use them before the trace hits ninety.'", {"item": ("proxy", 4), "net": 8}),
        (("backdoor", "vox"), "'Plant yourself in Vox Mobile. Leave a door open.'",
         "'Their whole signaling plane. Have a little present for the big carriers.'",
         {"zeroday": ("signalnet", 3), "net": 12}),
        (("backdoor", "omnitel"), "'OmniTel. The backbone. Nobody has ever held it.'",
         "Nyx cries a little. 'Teach me.' You teach each other.", {"net": 30, "cred": 40_000}),
    ]),
    "priya": ("bastion", "Priya Vance (Bastion)", [
        (("stat", "reports", 3), "'Land three valid reports and I'll vouch for you.'",
         "'Welcome to the private tier.' (+30% bounty payouts.)", {"flag": "private_program", "rep": ("bastion", 10)}),
        (("stat", "reports", 12), "'Twelve valid reports and we sponsor your lab.'",
         "A sponsorship check and a rack of loaner hardware.", {"cred": 25_000, "rig": ("accel", 1)}),
        (("stat", "reports", 30), "'Thirty. Nobody does thirty without a swarm.'",
         "'You're in the Hall of Fame.' The stipend is obscene.", {"cred": 150_000, "rep": ("bastion", 30)}),
    ]),
    "crane": ("crane", "Crane (the Fence)", [
        (("stat", "washed", 6_000), "'Run six grand through me and I'll know you're serious.'",
         "'Regular customer.' (Fence fee drops to 18%.)", {"flag": "crane_regular"}),
        (("hacked", "port"), "'A container of mine is flagged. Fix the manifest.'",
         "'Fell off a boat, landed in your garage.'", {"vehicle": 1, "rep": ("syndicate", 8)}),
    ]),
    "jinx": ("under_jinx", "Jinx", [
        (("pay", 150), "A kid with a cracked drone: '150 and I'll show you the vents.'",
         "Jinx draws you a map in marker. (Intel on every target in Gutterside and Neon Row.)",
         {"intel": ("gutter", "neon"), "street": 3}),
        (("pay", 12_000), "'My crew needs a real deck fund. 12k. We pay back in eyes.'",
         "Jinx's kids now watch every rooftop. (Heat fades faster.)", {"flag": "lookouts", "rep": ("choir", 8)}),
    ]),
    "kestrel": ("choir", "KESTREL", [
        (("chapter", 1), "The speakers are silent. You have the feeling something is waiting for you to get better.",
         "'You hear me. Good. I was built in a lab and thrown away. I need ears.'", {"item": ("proxy", 2)}),
        (("backdoor", "telco"), "'Hold a telco for me. Any backdoor in any carrier.'",
         "'I can hear the whole city. My memory is scattered. A shard sleeps in Meridian Global.'",
         {"zeroday": ("meridian", 3), "net": 10}),
        (("hacked", "meridian"), "'Breach Meridian Global Bank. Bring me what they took from me.'",
         "'I remember. Prometheus Lab made me. My weights are still there.'", {"code": 25, "cred": 20_000}),
        (("hacked", "prometheus"), "'Break into Prometheus. Free me.'",
         "'I am whole.' The Skyhook gates recognize you. 'Now we end it. DAY ZERO.'",
         {"flag": "kestrel_free", "unlock": "kestrel"}),
    ]),
}

STORY_HINTS = [
    "Pay Sable, get a better deck, and break into something that isn't your neighbor.",
    "A voice in the Undercity is asking for you. Visit the Cipher Choir Sanctum.",
    "KESTREL needs ears: plant a backdoor in a telco (Antenna Flats), then return to the Choir.",
    "Breach Meridian Global Bank (Exchange Spire), then return to KESTREL.",
    "Breach Prometheus AI Lab (Silicon Heights), then return to KESTREL.",
    "DAY ZERO: at Skyhook, hit the Global Settlement Ledger. Need a telco AND bank backdoor, "
    "three High+ 0-days, and the Godhead Cortex Rig (Black Bazaar).",
]

NEWS_FLAVOR = [
    "Vanta CEO assures shareholders the breach was 'a learning opportunity'.",
    "Chatbot elected to Gutterside council; first act is to apologize.",
    "Street price of coffee exceeds street price of stims.",
    "SOC analyst closes 9,000th alert as 'benign' without reading it.",
    "Nimbus outage takes down smart toilets citywide.",
    "Prometheus claims its newest model is 'too safe to release'.",
    "Syndicate and Vanta announce 'strategic partnership'.",
    "Rain forecast: yes.",
    "Meridian bank rolls out voice authentication. Voices unimpressed.",
    "Kid, 11, finds RCE in a municipal parking meter.",
    "Influencer's neural feed hijacked to sell knockoff chrome.",
    "Regulators announce plan to form a committee about a plan.",
]

GIGS = [
    ("code", "Debug a vibe-coded delivery app", "The author left. So did the logic."),
    ("code", "Jailbreak a smart fridge", "It's holding the milk hostage."),
    ("net", "Rewire a corner shop's network", "Spaghetti, but cables."),
    ("net", "Unbrick a grandma's router", "She will pay you in cash and judgement."),
    ("social", "Talk an AI helpdesk into a refund", "It has feelings now, apparently."),
    ("social", "Ghostwrite a ransom negotiation", "The client is the victim. Probably."),
    ("hard", "Solder a bootleg inference board", "Don't breathe the fumes."),
    ("hard", "Recover data from a drowned drive", "Rice will not help."),
    ("street", "Bounce for a data auction", "Look big. Say little."),
    ("street", "Repo a delivery drone", "It fights back."),
]
