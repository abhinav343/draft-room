"""The 20-step tournament draft, with Fearless locks.

"first" is the side that drafts first. That is usually blue, but some 2026
events let red draft first, so the side that starts is an input.
"""

_PATTERN = "FbSbFbSbFbSbFpSpSpFpFpSpSbFbSbFbSpFpFpSp"
ORDER = [{"n": i + 1, "who": "first" if _PATTERN[2 * i] == "F" else "second",
          "type": "ban" if _PATTERN[2 * i + 1] == "b" else "pick"} for i in range(20)]


class IllegalAction(ValueError):
    pass


class Draft:
    def __init__(self, first_side="blue", locked=(), champions=None):
        if first_side not in ("blue", "red"):
            raise ValueError("first_side must be blue or red")
        self.first = first_side
        self.second = "red" if first_side == "blue" else "blue"
        self.locked = set(locked)          # picked in earlier games of the series (Fearless)
        self.champions = set(champions) if champions else None
        self.actions = []                  # [{n, side, type, champ}]

    def next_step(self):
        if len(self.actions) >= len(ORDER):
            return None
        o = ORDER[len(self.actions)]
        return {"n": o["n"], "side": self.first if o["who"] == "first" else self.second, "type": o["type"]}

    def used(self):
        return {a["champ"] for a in self.actions}

    def available(self):
        if self.champions is None:
            raise ValueError("no champion list given")
        return self.champions - self.used() - self.locked

    def check(self, champ):
        """Reason the champion cannot be drafted now, or None."""
        if self.next_step() is None:
            return "the draft is over"
        if not champ:
            return "no champion given"
        if self.champions is not None and champ not in self.champions:
            return f"unknown champion: {champ}"
        if champ in self.used():
            return f"{champ} is already banned or picked in this draft"
        if champ in self.locked:
            return f"{champ} was picked earlier in this series (Fearless)"
        return None

    def apply(self, champ):
        reason = self.check(champ)
        if reason:
            raise IllegalAction(reason)
        step = self.next_step()
        self.actions.append({"n": step["n"], "side": step["side"], "type": step["type"], "champ": champ})

    def picks(self, side):
        return [a["champ"] for a in self.actions if a["side"] == side and a["type"] == "pick"]

    def bans(self, side):
        return [a["champ"] for a in self.actions if a["side"] == side and a["type"] == "ban"]
