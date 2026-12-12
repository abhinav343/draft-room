"""Scouting numbers for one team, every count with its sample size."""
from collections import Counter, defaultdict

PHASE1_BANS = range(1, 7)     # draft actions 1-6
PHASE1_PICKS = range(7, 13)   # draft actions 7-12
PHASE2_BANS = range(13, 17)   # draft actions 13-16


def usable(games, since=None):
    """Complete, valid games, optionally from ``since`` (ISO date) on."""
    return [g for g in games if g.get("complete") and g.get("valid", True)
            and (since is None or (g.get("date") or "") >= since)]


def side_of(game, team_id):
    for side in ("blue", "red"):
        if game["teams"][side]["id"] == team_id:
            return side
    return None


def _ranked(counter, n_games, wins=None):
    rows = []
    for champ, n in counter.most_common():
        row = {"champ": champ, "n": n, "rate": n / n_games if n_games else 0.0}
        if wins is not None:
            row["wins"] = wins[champ]
        rows.append(row)
    return rows


def usual_roles(games):
    votes = defaultdict(Counter)
    for g in games:
        for side in ("blue", "red"):
            for pl in g["teams"][side]["players"]:
                if pl.get("role"):
                    votes[pl["id"]][pl["role"]] += 1
    return {pid: c.most_common(1)[0][0] for pid, c in votes.items()}


def player_pool(games, player_id):
    """Champion -> {n, wins} for one player over the given games (any team)."""
    pool = defaultdict(lambda: {"n": 0, "wins": 0})
    for g in games:
        for side in ("blue", "red"):
            for pl in g["teams"][side]["players"]:
                if pl["id"] == player_id:
                    pool[pl["champ"]]["n"] += 1
                    pool[pl["champ"]]["wins"] += g["winner_side"] == side
    return sorted(({"champ": c, **v} for c, v in pool.items()), key=lambda r: (-r["n"], -r["wins"], r["champ"]))


def team_report(games, team_id, since=None):
    games = usable(games, since)
    mine = [(g, side_of(g, team_id)) for g in games]
    mine = [(g, s) for g, s in mine if s]
    n = len(mine)

    bans1, bans2, picks, pick_wins, contested = Counter(), Counter(), Counter(), Counter(), Counter()
    first_phase, slots = Counter(), defaultdict(list)
    sides = {"blue": {"n": 0, "wins": 0}, "red": {"n": 0, "wins": 0}}
    first_draft = {"n": 0, "wins": 0}
    by_game_no = defaultdict(lambda: {"n": 0, "picks": Counter()})
    wins = 0
    for g, s in mine:
        won = g["winner_side"] == s
        wins += won
        sides[s]["n"] += 1
        sides[s]["wins"] += won
        if g.get("first_drafter") == s:
            first_draft["n"] += 1
            first_draft["wins"] += won
        slot = 0
        contested.update({a["champ"] for a in g["actions"] if a["side"] == s})
        for a in g["actions"]:
            if a["side"] != s:
                continue
            if a["type"] == "ban":
                if a["n"] in PHASE1_BANS:
                    bans1[a["champ"]] += 1
                elif a["n"] in PHASE2_BANS:
                    bans2[a["champ"]] += 1
            else:
                slot += 1
                picks[a["champ"]] += 1
                pick_wins[a["champ"]] += won
                slots[a["champ"]].append(slot)
                if a["n"] in PHASE1_PICKS:
                    first_phase[a["champ"]] += 1
                by_game_no[g["game_no"]]["picks"][a["champ"]] += 1
        by_game_no[g["game_no"]]["n"] += 1

    priority = [{"champ": c, "n": k, "wins": pick_wins[c], "first_phase": first_phase[c],
                 "mean_slot": sum(slots[c]) / len(slots[c])} for c, k in picks.items()]
    priority.sort(key=lambda r: (-r["first_phase"], -r["n"], r["mean_slot"], r["champ"]))

    players = []
    if mine:
        roles = usual_roles(games)
        latest, latest_side = max(mine, key=lambda gs: (gs[0].get("date") or "", gs[0]["game_no"]))
        for pl in latest["teams"][latest_side]["players"]:
            players.append({"id": pl["id"], "name": pl["name"], "role": roles.get(pl["id"], pl.get("role")),
                            "pool": player_pool(games, pl["id"])})
        order = {"top": 0, "jungle": 1, "mid": 2, "bot": 3, "support": 4}
        players.sort(key=lambda p: order.get(p["role"], 9))

    fearless = [{"game_no": k, "n": v["n"], "picks": _ranked(v["picks"], v["n"])} for k, v in sorted(by_game_no.items())]
    name = next((g["teams"][s]["name"] for g, s in reversed(mine)), None)
    return {"team": {"id": team_id, "name": name}, "games": {"n": n, "wins": wins}, "sides": sides,
            "first_draft": first_draft, "bans_phase1": _ranked(bans1, n), "bans_phase2": _ranked(bans2, n),
            "priority_picks": priority, "players": players, "fearless": fearless,
            "contested": _ranked(contested, n)}


def teams(games, since=None):
    """All teams with their game counts, most games first."""
    seen = {}
    for g in usable(games, since):
        for side in ("blue", "red"):
            t = g["teams"][side]
            row = seen.setdefault(t["id"], {"id": t["id"], "name": t["name"], "n": 0, "last": ""})
            row["n"] += 1
            if (g.get("date") or "") >= row["last"]:
                row["last"], row["name"], row["event"] = g.get("date") or "", t["name"], g.get("event")
    return sorted(seen.values(), key=lambda r: (-r["n"], r["name"] or ""))
