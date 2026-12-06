"""Balance check: python3 -m tests.balance [seeds]"""

import sys

from dayzero import bot
from dayzero.base import money
from dayzero.engine import Game


def main(seeds=10):
    for seed in range(seeds):
        g = Game("Bot", seed=seed)
        reached = {}

        def note(g):
            reached.setdefault(f"ch{g.chapter}", g.day)

        refused = bot.autoplay(g, max_days=400, on_day=note)
        print(f"seed {seed:3}: day {g.day:4} {g.rank_name:16} {money(g.net_worth()):>8} "
              f"ending={g.ending} runs={g.stats['hacks']} refused={len(refused)} "
              f"story={reached} {g.dead or ''}")


if __name__ == "__main__":
    main(*map(int, sys.argv[1:2]))
