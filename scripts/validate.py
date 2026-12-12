"""Reproduce the numbers in the README and docs/methodology.md.

    python scripts/validate.py [--data PATH] [--json results/validation.json]

Prints (and optionally saves) aggregate results only: no match data.
"""
import argparse
import json
import math
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from draftroom.load import load_games  # noqa: E402
from draftroom.rating import Elo, WinModel, logit, sigmoid  # noqa: E402
from draftroom.scout import usable  # noqa: E402


def log_loss(ps, ys):
    return -sum(math.log(p) if y else math.log(1 - p) for p, y in zip(ps, ys)) / len(ys)


def score(name, ps, ys):
    return {"model": name, "n": len(ys), "accuracy": sum((p > 0.5) == y for p, y in zip(ps, ys)) / len(ys),
            "log_loss": log_loss(ps, ys)}


def champ_effects(train, base_p, k):
    """Champion effects measured against a constant base (no team strength): the 'draft only' model."""
    stats = defaultdict(lambda: [0, 0.0])
    for g in train:
        for side, p in (("blue", base_p), ("red", 1 - base_p)):
            won = g["winner_side"] == side
            for pl in g["teams"][side]["players"]:
                stats[pl["champ"]][0] += 1
                stats[pl["champ"]][1] += won - p
    return {c: 4 * r / (n + k) for c, (n, r) in stats.items()}


def draft_delta(g, eff):
    return (sum(eff.get(p["champ"], 0) for p in g["teams"]["blue"]["players"])
            - sum(eff.get(p["champ"], 0) for p in g["teams"]["red"]["players"]))


def prediction_table(games, split=0.7, ks=(30, 100, 300)):
    games = usable(games)
    cut = int(len(games) * split)
    train, test = games[:cut], games[cut:]
    ys = [g["winner_side"] == "blue" for g in test]
    base_p = sum(g["winner_side"] == "blue" for g in train) / len(train)
    # Pre-game probabilities only ever use earlier games; the blue-side bonus comes from training games only.
    elo = Elo(blue_logit=Elo().fit(train).blue_logit).fit(games)
    rows = [score("Blue side always (train rate)", [base_p] * len(test), ys),
            score("Team strength (Elo)", [elo.pregame(g) for g in test], ys)]
    for k in ks:
        eff = champ_effects(train, base_p, k)
        rows.append(score(f"Picks only (k={k})", [sigmoid(logit(base_p) + draft_delta(g, eff)) for g in test], ys))
    for k in ks:
        m = WinModel(k=k, elo=Elo(blue_logit=elo.blue_logit)).fit(train)
        eff = {c: m.effect(c)["effect"] for c in m.stats}
        rows.append(score(f"Elo + picks (k={k})", [sigmoid(logit(elo.pregame(g)) + draft_delta(g, eff)) for g in test], ys))
    return {"train_games": len(train), "test_games": len(test),
            "test_from": test[0]["date"], "test_to": test[-1]["date"], "rows": rows}


def role_stats(games, min_games=10):
    votes = defaultdict(Counter)
    for g in usable(games):
        for side in ("blue", "red"):
            for pl in g["teams"][side]["players"]:
                votes[pl["id"]][pl["role"]] += 1
    shares = [c.most_common(1)[0][1] / sum(c.values()) for c in votes.values() if sum(c.values()) >= min_games]
    return {"players_with_10_plus_games": len(shares), "median_share_in_main_role": statistics.median(shares),
            "players_below_90_percent": sum(s < 0.9 for s in shares)}


def dataset_stats(games):
    ok = usable(games)
    by_series = defaultdict(list)
    for g in ok:
        by_series[g["series"]].append(g)
    repeats = 0
    for gs in by_series.values():
        seen = set()
        for g in sorted(gs, key=lambda g: g["game_no"]):
            picks = {a["champ"] for a in g["actions"] if a["type"] == "pick"}
            repeats += bool(picks & seen)
            seen |= picks
    red_first = Counter((g["date"] or "")[:4] for g in ok if g["first_drafter"] == "red")
    return {"games": len(games), "complete_valid_games": len(ok), "series": len(by_series),
            "games_repeating_a_series_pick": repeats, "red_first_drafts_by_year": dict(red_first),
            "blue_win_rate": sum(g["winner_side"] == "blue" for g in ok) / len(ok)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=None)
    ap.add_argument("--json", default=None, help="also write the results to this JSON file")
    args = ap.parse_args()
    games = load_games(args.data)
    out = {"dataset": dataset_stats(games), "roles": role_stats(games), "prediction": prediction_table(games)}

    d = out["dataset"]
    print(f"Games: {d['games']} ({d['complete_valid_games']} complete and valid, {d['series']} series)")
    print(f"Games repeating a pick from earlier in their series: {d['games_repeating_a_series_pick']} (Fearless everywhere)")
    print(f"Red side drafting first: {d['red_first_drafts_by_year']}; blue side wins {d['blue_win_rate']:.1%}")
    r = out["roles"]
    print(f"Roles: {r['players_with_10_plus_games']} players with 10+ games; median share in main role "
          f"{r['median_share_in_main_role']:.0%}; {r['players_below_90_percent']} below 90%")
    p = out["prediction"]
    print(f"\nWho wins? Trained on the first {p['train_games']} games, tested on the next {p['test_games']} "
          f"({p['test_from'][:10]} to {p['test_to'][:10]})")
    print(f"{'Model':34s} {'Accuracy':>8s} {'Log loss':>9s}")
    for row in p["rows"]:
        print(f"{row['model']:34s} {row['accuracy']:8.1%} {row['log_loss']:9.4f}")
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
