"""Series "what if": plan the picks of a Fearless series and see what is left for each game.

A champion picked by either team is gone for every later game, so a pick has two
costs: our players lose it, and so do theirs. This follows a plan game by game and
reports both. It counts champions only; it does not predict who wins.
"""
from .suggest import MIN_POOL_GAMES, _comfort

COMFORT_GAMES = 3  # the same line the Fearless plan uses for "champions with 3+ games"


def clean_picks(us_report, them_report, picks, games_in_series, champions=None):
    """Keep the legal picks, earliest game first. Returns (picks per game, notes on what was cleared)."""
    names = {p["id"]: p["name"] for r in (us_report, them_report) for p in r["players"]}
    out, notes, used = [], [], {}
    for g in range(games_in_series):
        asked = picks[g] if g < len(picks) else {}
        kept = {}
        for pid in names:  # players in report order, so the result does not depend on the request's order
            champ = asked.get(pid)
            if not champ:
                continue
            if champions is not None and champ not in champions:
                notes.append(f"{champ} is not in the data, so it was cleared from game {g + 1}.")
            elif champ in used:
                game, who = used[champ]
                when = "in the same game" if game == g + 1 else f"in game {game}"
                notes.append(f"{who} already has {champ} {when}, so it was cleared for {names[pid]} in game {g + 1}.")
            else:
                kept[pid] = champ
                used[champ] = (g + 1, names[pid])
        out.append(kept)
    return out, notes


def fill_plan(us_report, them_report, picks):
    """Fill our empty slots: each player's most comfortable champions, the most contested ones first."""
    n_them = them_report["games"]["n"] or 1
    contested = {c["champ"]: c["n"] / n_them for c in them_report.get("contested", [])}
    out = [dict(g) for g in picks]
    used = {c for g in out for c in g.values()}
    for p in us_report["players"]:
        open_games = [g for g in out if p["id"] not in g]
        rows = [r for r in p["pool"] if r["n"] >= MIN_POOL_GAMES and r["champ"] not in used]
        rows.sort(key=lambda r: (-_comfort(p, r)[0], r["champ"]))
        chosen = [r["champ"] for r in rows[:len(open_games)]]
        chosen.sort(key=lambda c: -contested.get(c, 0.0))
        for g, champ in zip(open_games, chosen):
            g[p["id"]] = champ
            used.add(champ)
    return out


def _players(report, gone):
    rows = []
    for p in report["players"]:
        left = [r for r in p["pool"] if r["n"] >= MIN_POOL_GAMES and r["champ"] not in gone]
        rows.append({"id": p["id"], "name": p["name"], "role": p["role"], "left": left,
                     "comfort": sum(r["n"] >= COMFORT_GAMES for r in left)})
    return rows


def what_if(us_report, them_report, picks):
    """Follow cleaned picks through the series."""
    reports = {"us": us_report, "them": them_report}
    gone, games = [], []
    for i, chosen in enumerate(picks):
        game = {"game_no": i + 1, "gone": list(gone), "picks": chosen}
        for key, report in reports.items():
            game[key] = _players(report, set(gone))
        used = []
        for key, report in reports.items():
            for p in report["players"]:
                champ = chosen.get(p["id"])
                if not champ:
                    continue
                also = [{"team": k, "name": q["name"], "n": r["n"]}
                        for k, rep in reports.items() for q in rep["players"] if q["id"] != p["id"]
                        for r in q["pool"] if r["champ"] == champ and r["n"] >= MIN_POOL_GAMES]
                used.append({"champ": champ, "team": key, "name": p["name"], "also": also})
        game["used"] = used
        gone += [u["champ"] for u in used]
        games.append(game)
    return games
