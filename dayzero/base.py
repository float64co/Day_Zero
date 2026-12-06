"""Small things every rules module needs."""


def money(n):
    """Compact money: ¢950, ¢12.3K, ¢4.56B."""
    sign = "-" if n < 0 else ""
    n = abs(int(n))
    if n < 10_000:
        return f"{sign}¢{n:,}"
    for size, suffix in ((10**15, "Q"), (10**12, "T"), (10**9, "B"), (10**6, "M"), (10**3, "K")):
        if n >= size * 0.999995:        # promote early so we never print "1000.0K"
            v = n / size
            return f"{sign}¢{v:.{2 if v < 10 else 1}f}{suffix}"
    return f"{sign}¢{n:,}"


def qty(n):
    return f"{int(n):,}" if n < 1_000_000 else money(n)[1:]


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


class Event:
    """Something that needs the player's attention.

    choices is a list of (label, callback); each callback returns result text.
    tag identifies the kind of decision, for the computer player.
    """

    def __init__(self, title, text, choices=None, kind="info", tag=""):
        self.title = title
        self.text = text
        self.choices = choices or [("Continue", lambda: "")]
        self.kind = kind
        self.tag = tag
