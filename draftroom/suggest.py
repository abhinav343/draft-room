"""Ban and pick suggestions during a draft, and the Fearless series planner.

Suggestions are built from what the teams actually play (player champion pools
and first-phase priorities), not from the win model: validation shows picks
barely predict results, so comfort and denial are the useful signals. The
model's small champion effect only breaks near-ties.
"""
from collections import Counter, defaultdict

SPEND_EARLY = 0.3   # opponent picks or bans it in at least 30% of their games


def champion_roles(games):
    votes = defaultdict(Counter)
    for g in games:
        for side in ("blue", "red"):
            for pl in g["teams"][side]["players"]:
                if pl.get("role"):
                    votes[pl["champ"]][pl["role"]] += 1
    return {c: v.most_common(1)[0][0] for c, v in votes.items()}


def _shrunk_wr(wins, n, prior=2):
    return (wins + prior) / (n + 2 * prior)


def _comfort(player, pool_row):
    total = sum(c["n"] for c in player["pool"]) or 1
    n, wins = pool_row["n"], pool_row["wins"]
    share = n / total
    confidence = min(1.0, n / 3)
    return share * (0.5 + _shrunk_wr(wins, n)) * confidence, total


def _filled_roles(picks, roles):
    return {roles.get(c) for c in picks if roles.get(c)}


def _comfort_rows(report, open_roles, unavailable, roles):
    """(champ, score, reason, role) for each player's available pool champions in open roles."""
    out = []
    for p in report["players"]:
        if p["role"] not in open_roles:
            continue
        for row in p["pool"]:
            champ = row["champ"]
            if champ in unavailable or roles.get(champ, p["role"]) not in open_roles:
                continue
            score, total = _comfort(p, row)
            reason = f"{p['name']} ({p['role']}) played it in {row['n']} of {total} games, {row['wins']} wins"
            out.append((champ, score, reason, p["role"]))
    return out


def _priority_rows(report, open_roles, unavailable, roles):
    n = report["games"]["n"] or 1
    out = []
    for row in report["priority_picks"]:
        champ = row["champ"]
        if champ in unavailable or row["first_phase"] == 0 or roles.get(champ) not in open_roles:
            continue
        out.append((champ, 0.5 * row["first_phase"] / n,
                    f"first-phase pick in {row['first_phase']} of {n} games", roles.get(champ)))
    return out


def _merge(rows, k):
    best = {}
    for champ, score, reason, role in rows:
        cur = best.get(champ)
        if cur is None:
            best[champ] = {"champ": champ, "score": score, "reason": reason, "role": role}
        else:
            cur["score"] += score * 0.5
            if score > 0 and reason not in cur["reason"]:
                cur["reason"] += "; " + reason
    return sorted(best.values(), key=lambda r: (-r["score"], r["champ"]))[:k]


def suggest(draft, us_side, us_report, them_report, model, roles, k=8):
    """Suggestions for the next step. ``for`` is "us" (what to do) or "them" (what they will likely do)."""
    step = draft.next_step()
    if step is None:
        return {"step": None, "for": None, "suggestions": []}
    actor_is_us = step["side"] == us_side
    actor, other = (us_report, them_report) if actor_is_us else (them_report, us_report)
    actor_side = step["side"]
    other_side = "red" if actor_side == "blue" else "blue"
    unavailable = draft.used() | draft.locked
    all_roles = {"top", "jungle", "mid", "bot", "support"}

    if step["type"] == "ban":
        # Ban what the other team is comfortable on, in roles they still have to fill.
        open_roles = all_roles - _filled_roles(draft.picks(other_side), roles)
        rows = _comfort_rows(other, open_roles, unavailable, roles) + _priority_rows(other, open_roles, unavailable, roles)
    else:
        open_roles = all_roles - _filled_roles(draft.picks(actor_side), roles)
        rows = _comfort_rows(actor, open_roles, unavailable, roles) + _priority_rows(actor, open_roles, unavailable, roles)
        # Taking a champion the other team also plays denies it to them (and, in Fearless, for the series).
        other_pools = {}
        for p in other["players"]:
            for row in p["pool"]:
                if row["n"] >= 2:
                    other_pools.setdefault(row["champ"], (p, row))
        denial = []
        for champ, score, reason, role in rows:
            if champ in other_pools:
                p, row = other_pools[champ]
                denial.append((champ, 0.15, f"also denies {p['name']} ({row['n']} games on it)", role))
        rows += denial
        if model is not None:  # effects are already "good for the team that has it"; only a tie-breaker
            rows += [(champ, 0.1 * model.effect(champ)["effect"], "", role) for champ, _, _, role in rows]

    suggestions = _merge(rows, k)
    for s in suggestions:
        s["score"] = round(s["score"], 3)
    return {"step": step, "for": "us" if actor_is_us else "them", "suggestions": suggestions}


def fearless_plan(us_report, them_report, games_in_series=3, per_player=6):
    """For each of our players: comfort champions, how contested each is by the opponent, and when to use it.

    In Fearless a champion picked by either team is gone for the rest of the series, so a comfort pick the
    opponent also picks or bans often should be spent early; one they never touch can wait.
    """
    n_them = them_report["games"]["n"] or 0
    contested = {c["champ"]: c["n"] for c in them_report.get("contested", [])}
    players = []
    for p in us_report["players"]:
        champs = []
        for row in p["pool"][:per_player]:
            rate = contested.get(row["champ"], 0) / n_them if n_them else 0.0
            champs.append({"champ": row["champ"], "n": row["n"], "wins": row["wins"],
                           "contest": round(rate, 3), "contest_n": contested.get(row["champ"], 0),
                           "advice": "spend early" if rate >= SPEND_EARLY else "can hold"})
        deep = sum(1 for row in p["pool"] if row["n"] >= 3)
        warning = (f"only {deep} champions with 3+ games for a best-of-{games_in_series}"
                   if deep < games_in_series else None)
        players.append({"id": p["id"], "name": p["name"], "role": p["role"], "champs": champs,
                        "comfort_depth": deep, "warning": warning})
    return {"games_in_series": games_in_series, "opponent_games": n_them, "players": players}
