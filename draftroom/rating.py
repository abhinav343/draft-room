"""Team strength and an honest win chance.

Team strength is a chronological Elo rating. On top of it each champion gets a
small effect: the average amount by which teams playing it beat what Elo
expected, shrunk towards zero by ``k`` imaginary games of no effect, with a
standard error. Validation (scripts/validate.py) shows the draft adds little to
team strength, so the effects are deliberately conservative.
"""
import math

from .scout import usable

START = 1500.0


def logit(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def sigmoid(x):
    return 1 / (1 + math.exp(-x))


class Elo:
    def __init__(self, k=24.0, side_prior=50, blue_logit=None):
        self.k = k
        self.side_prior = side_prior  # pseudo-games at 50% for the blue-side rate
        self.fixed_blue = blue_logit  # give it to keep the side bonus out of the games being fitted
        self.ratings = {}
        self.blue_logit = 0.0 if blue_logit is None else blue_logit
        self._pregame = {}

    def rating(self, team_id):
        return self.ratings.get(team_id, START)

    def prob(self, blue_id, red_id):
        diff = (self.rating(blue_id) - self.rating(red_id)) / 400 * math.log(10)
        return sigmoid(diff + self.blue_logit)

    def fit(self, games):
        games = usable(games)
        if self.fixed_blue is None:
            blue_wins = sum(g["winner_side"] == "blue" for g in games)
            self.blue_logit = logit((blue_wins + self.side_prior / 2) / (len(games) + self.side_prior))
        for g in games:
            b, r = g["teams"]["blue"]["id"], g["teams"]["red"]["id"]
            p = self.prob(b, r)
            self._pregame[g["game_id"]] = p
            s = 1.0 if g["winner_side"] == "blue" else 0.0
            self.ratings[b] = self.rating(b) + self.k * (s - p)
            self.ratings[r] = self.rating(r) - self.k * (s - p)
        return self

    def pregame(self, game):
        """Blue win probability from ratings before this game (fit must have seen it)."""
        return self._pregame[game["game_id"]]


class WinModel:
    def __init__(self, k=100.0, elo=None):  # k chosen on a time split, see scripts/validate.py
        self.k = k
        self.elo = elo or Elo()
        self.stats = {}  # champ -> [n, sum of residuals]

    def fit(self, games):
        games = usable(games)
        self.elo.fit(games)
        for g in games:
            p_blue = self.elo.pregame(g)
            for side, p in (("blue", p_blue), ("red", 1 - p_blue)):
                won = 1.0 if g["winner_side"] == side else 0.0
                for pl in g["teams"][side]["players"]:
                    st = self.stats.setdefault(pl["champ"], [0, 0.0])
                    st[0] += 1
                    st[1] += won - p
        return self

    def effect(self, champ):
        """Log-odds effect of having this champion, shrunk, with its standard error."""
        n, resid = self.stats.get(champ, (0, 0.0))
        # A residual of r in probability is about 4r in log-odds near 50%; per-game sd is about 0.5.
        return {"champ": champ, "n": n, "effect": 4 * resid / (n + self.k),
                "se": 2 * math.sqrt(n) / (n + self.k) if n else 0.0}

    def predict(self, blue_id, red_id, blue_champs, red_champs):
        base = self.elo.prob(blue_id, red_id)
        effects = [(self.effect(c), 1) for c in blue_champs] + [(self.effect(c), -1) for c in red_champs]
        delta = sum(e["effect"] * sgn for e, sgn in effects)
        se = math.sqrt(sum(e["se"] ** 2 for e, _ in effects))
        x = logit(base)
        p = sigmoid(x + delta) if effects else base
        return {"p": p, "base": base, "draft_delta": p - base if effects else 0,
                "lo": sigmoid(x + delta - 1.645 * se), "hi": sigmoid(x + delta + 1.645 * se)}
