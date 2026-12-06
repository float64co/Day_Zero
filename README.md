# DAY ZERO

![DAY ZERO title menu](screenshot.png)

An open-world, menu-driven cyberpunk hacking game for the terminal, descended
from BARON. Start in a coffin pod with ¢150, a cracked handheld and a debt.
Entirely fictional.

```sh
./day_zero.py                # from this directory (or: python3 -m dayzero)
./day_zero.py --skip-intro
```

Needs Python 3.10+ (standard library only), a UTF-8 terminal of at least 80x24,
and looks best with 256 colors.

## Playing

Each day has **16 hours**. Travel, intrusions, bounty hunts, gigs and exploring
cost hours. Shopping and managing your cyberdeck are free. Sleeping runs the
world overnight.

| You want to | Do this |
|-------------|---------|
| Get your first creds | Take a gig from the job board, pop your neighbor's WiFi, hunt a bounty |
| Hit bigger targets | Better deck, better model, CODE/NET skill, recon, 0-days |
| Find 0-days | Fuzz with your rigs, hunt bounties, explore |
| Spend a 0-day | Burn it in a run, sell it (hot), report it (clean), publish it (rep) |
| Make money in your sleep | Backdoors, mining, an agent swarm, humanoid robots, ventures |
| Clean hot crypto | Crane 9, the Black Bazaar, or shell companies in the Spire |
| Rob a bank properly | Own a telco first: you'll be reading their SMS codes |
| Finish the story | Get good until something in the Undercity notices |

Money comes in two kinds. Crime pays **hot** crypto, which black markets accept.
Rent, API tokens, coins and ventures need **clean** creds.

At an intrusion each layer shows your odds per method. Get to the vault before
the trace hits 100%, then pick one payload: drain, exfiltrate, ransom or
backdoor. Black ICE hurts. Cheap models hallucinate. The expensive API one
sometimes refuses.

People marked `(!)` have something for you. There are three ways to hit DAY ZERO
and one way to retire first. You can keep playing afterwards.

### Robots

Cyberdeck > Robot fleet. Seven kinds of humanoid robot, each in four versions
(Mk I to Mk IV). They work nights and pay **clean** (Busker, Night Clerk, Fixer
Droid, Concierge Companion) or **hot** (Courier Mule, Debt Enforcer,
Infiltrator) money. Hot robots add a little heat.

Every robot has a **failure rate**: each night it may break down, earning
nothing until you pay about 6% of its price to repair it. Mk I breaks 30% of
nights; Mk IV, 3.5%. Better versions cost more and need a higher rank. Bays
are limited by rank. You can also **hijack** a robot as the payload of an
intrusion into a corporate, bank, telco or syndicate network. Tougher targets
hold better models.

### Keys

Arrows (or `j`/`k`), `Enter`, `Esc` or `Backspace` to back out. At headquarters
press the bracketed letter or number. On the map use the arrows or `1`-`8`.
Some lists add `B` (buy tokens), `S` (sell coin), `X` (drop, kill, lower) and
`M` (buy max, hunt by hand); the footer and detail line say which. Amount prompts
accept `250`, `2k`, `1.5m`, `50%` or blank for max.

The game autosaves each night and on quit to `~/.day_zero_save.json` (override
with `DAYZERO_SAVE`). Death deletes the save.

## Code

| File | Contents |
|------|----------|
| `dayzero/data.py` | City, targets, gear, models, people: tune balance here |
| `dayzero/engine.py` | Money, hardware, models, 0-days, saves |
| `dayzero/world.py` | Travel, exploring, jobs, people, nights, trouble |
| `dayzero/hack.py` | The intrusion minigame |
| `dayzero/screens.py` | What each list menu offers (no curses) |
| `dayzero/ui.py` | Curses screens |
| `dayzero/art.py` | Intro animation, vignettes and cinematics |
| `dayzero/term.py` | Curses helpers |
| `dayzero/bot.py` | Computer player's decisions |
| `dayzero/pilot.py` | Lets the computer player work the menus |

```sh
python3 -m unittest      # includes a bot that has to finish the story
python3 -m tests.balance 20
```
