"""Work out which role each player had in a game.

The GRID feed lists five players per team but no roles, and the list order is
not reliable (in some leagues it is close to arbitrary). The early game gives
roles away:

* jungle camps: the jungler kills far more camps in the first minutes than
  anyone else;
* lanes: ``d = x - y`` of a player's early positions is large at one side lane,
  near zero in mid lane and large with the other sign at the other side lane.
  Two laners share one side lane (bot: carry and support) and one is alone at
  the other (top). The map is mirrored in some feeds, so we read which side is
  bot off that pair rather than assuming a sign;
* gold and items: of the bot pair, the support has the support item (when the
  patch has one) and much less gold after five minutes.

Where evidence is missing we fall back to the list order. The five roles are
always all given out; a sixth listed player gets None.
"""

ROLES = ("top", "jungle", "mid", "bot", "support")

SUPPORT_ITEMS = {"World Atlas", "Spellthief's Edge", "Relic Shield", "Steel Shoulderguards", "Spectral Sickle"}
JUNGLE_ITEMS = {"Gustwalker Hatchling", "Mosstomper Seedling", "Scorchclaw Pup"}
LANE_THRESHOLD = 3000.0  # |x - y| beyond this is a side lane


def _top_camper(players):
    counts = sorted((p.get("camps", 0) for p in players), reverse=True)
    if not counts or counts[0] < 2 or (len(counts) > 1 and counts[1] == counts[0]):
        return None
    return next(p for p in players if p.get("camps", 0) == counts[0])


def _single(players, items):
    hits = [p for p in players if items & set(p.get("start_items") or [])]
    return hits[0] if len(hits) == 1 else None


def find_support(players):
    return _single(players, SUPPORT_ITEMS)


def bot_side(players):
    """+1 or -1: the sign of d in bot lane for this team, or None if unclear.

    Takes the four non-jungle players with positions, drops the one nearest the
    middle (the mid laner) and looks for a 2-1 split of the rest by side of the
    map: the pair is bot (carry and a possibly roaming support), the single is
    top. Top and the bot carry must be clearly in their lanes.
    """
    jungler = _top_camper(players)
    laners = [p for p in players if p is not jungler and p.get("lane_d") is not None]
    if len(laners) != 4:
        return None
    laners.sort(key=lambda p: abs(p["lane_d"]))
    rest = laners[1:]
    for sign in (1, -1):
        pair = [p for p in rest if p["lane_d"] * sign > 0]
        single = [p for p in rest if p["lane_d"] * sign < 0]
        if len(pair) == 2 and len(single) == 1 and abs(single[0]["lane_d"]) > LANE_THRESHOLD \
                and max(abs(p["lane_d"]) for p in pair) > LANE_THRESHOLD:
            return sign
    return None


def game_bot_sign(teams_evidence):
    """Bot-lane sign for a game from both teams' lane splits (they share one map)."""
    total = sum(s for s in (bot_side(ev) for ev in teams_evidence) if s)
    return 1 if total > 0 else -1 if total < 0 else None


def assign_roles(players, bot_sign=None):
    """Map player id -> role for one team in one game.

    Each player is ``{id, slot, start_items, lane_d, camps, gold}``: ``lane_d`` is
    the median ``x - y`` of early positions (or None), ``camps`` early jungle camp
    kills, ``gold`` net worth around five minutes (or None). ``bot_sign`` is the
    sign of ``lane_d`` in bot lane for this game when known (from both teams);
    otherwise this team's own lane split is used.
    """
    roles = {}
    used = set()

    def give(player, role):
        if player is not None and player["id"] not in roles and role not in used:
            roles[player["id"]] = role
            used.add(role)

    give(_top_camper(players) or _single(players, JUNGLE_ITEMS), "jungle")

    sign = bot_side(players) or bot_sign
    laners = [p for p in players if p["id"] not in roles and p.get("lane_d") is not None]
    if sign and len(laners) == 4:
        laners.sort(key=lambda p: abs(p["lane_d"]))
        rest = laners[1:]
        bot_pair = [p for p in rest if p["lane_d"] * sign > 0]
        if len(bot_pair) == 2:
            give(laners[0], "mid")
            give(next(p for p in rest if p not in bot_pair), "top")
            support = _single(bot_pair, SUPPORT_ITEMS)
            golds = [p.get("gold") for p in bot_pair]
            if support is None and None not in golds and golds[0] != golds[1]:
                support = min(bot_pair, key=lambda p: p["gold"])
            if support is not None:
                give(support, "support")
                give(next(p for p in bot_pair if p is not support), "bot")
        elif len(bot_pair) == 1 and abs(laners[1]["lane_d"]) < LANE_THRESHOLD:
            # The support roamed towards mid: the two nearest the middle are mid and support,
            # the poorer of them is the support.
            give(bot_pair[0], "bot")
            give(next((p for p in rest if p["lane_d"] * sign < 0 and abs(p["lane_d"]) > LANE_THRESHOLD), None), "top")
    if "support" not in used:
        give(find_support(players), "support")

    for player in sorted(players, key=lambda p: p["slot"]):
        if player["id"] in roles:
            continue
        slot_role = ROLES[player["slot"]] if 0 <= player["slot"] < len(ROLES) else None
        role = slot_role if slot_role and slot_role not in used else next((r for r in ROLES if r not in used), None)
        if role is None:
            roles[player["id"]] = None  # more than five players listed (a substitute): no role left
        else:
            give(player, role)
    return roles


def settle_roles(games, min_games=3):
    """Second pass over all games: pros almost never change role.

    Each player's usual role is the most common per-game guess across their
    games (if they have at least ``min_games``). In every game, players whose
    usual roles do not clash take them; the others keep the per-game guess when
    that role is still free, and any role left over goes to whoever is left.
    Changes the games in place and returns them.
    """
    from collections import Counter, defaultdict

    votes = defaultdict(Counter)
    for g in games:
        for side in ("blue", "red"):
            for pl in g["teams"][side]["players"]:
                if pl.get("role"):
                    votes[pl["id"]][pl["role"]] += 1
    usual = {pid: c.most_common(1)[0][0] for pid, c in votes.items() if sum(c.values()) >= min_games}

    for g in games:
        for side in ("blue", "red"):
            players = g["teams"][side]["players"]
            if len(players) != 5:
                continue
            claims = Counter(usual.get(pl["id"]) for pl in players if usual.get(pl["id"]))
            final, used = {}, set()
            for pl in players:
                role = usual.get(pl["id"])
                if role and claims[role] == 1:
                    final[pl["id"]] = role
                    used.add(role)
            for pl in players:
                if pl["id"] not in final and pl.get("role") and pl["role"] not in used:
                    final[pl["id"]] = pl["role"]
                    used.add(pl["role"])
            free = [r for r in ROLES if r not in used]
            for pl in players:
                if pl["id"] not in final:
                    final[pl["id"]] = free.pop(0)
            for pl in players:
                pl["role"] = final[pl["id"]]
    return games
