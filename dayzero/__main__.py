import argparse
import curses
import locale
import os
import sys

from .ui import main


def run():
    parser = argparse.ArgumentParser(prog="day_zero", description="Open-world cyberpunk hacking.",
                                     allow_abbrev=False)
    parser.add_argument("--skip-intro", action="store_true", help="go straight to the title menu")
    parser.add_argument("--xyzzy", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not sys.stdout.isatty():
        sys.exit("day_zero needs an interactive terminal.")
    locale.setlocale(locale.LC_ALL, "")
    os.environ.setdefault("ESCDELAY", "25")
    curses.wrapper(main, args.skip_intro, args.xyzzy)


if __name__ == "__main__":
    run()
