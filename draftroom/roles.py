"""Work out which role each player had in a game.

The GRID feed lists five players per team but has no role field. Two kinds of
evidence give roles away early in a game:

* starting items: the support buys the support starter and the jungler buys a
  jungle pet, before the first minion wave;
* early positions: top lane runs along the left and top edges of the map and
  bot lane along the bottom and right edges, so ``y - x`` is large in top lane,
  near zero in mid lane and very negative in bot lane, for both sides.

Where the evidence is missing or contradictory we fall back to the player's
slot (the feed's spawn order), which follows top/jungle/mid/bot/support in most
games. The result is always a full permutation of the five roles.
"""

ROLES = ("top", "jungle", "mid", "bot", "support")

SUPPORT_ITEMS = {"World Atlas"}
JUNGLE_ITEMS = {"Gustwalker Hatchling", "Mosstomper Seedling", "Scorchclaw Pup"}
LANE_THRESHOLD = 3000.0  # |y - x| beyond this is a side lane


def _single(players, items):
    hits = [p for p in players if items & set(p["start_items"])]
    return hits[0] if len(hits) == 1 else None


def _lane_of(d):
    if d > LANE_THRESHOLD:
        return "top"
    if d < -LANE_THRESHOLD:
        return "bot"
    return "mid"


def assign_roles(players):
    """Map player id -> role for one team in one game.

    Each player is ``{id, slot, start_items, lane_d}`` where ``lane_d`` is the
    median ``y - x`` of the player's early in-lane positions, or None.
    """
    roles = {}
    used = set()

    def give(player, role):
        if player is not None and player["id"] not in roles and role not in used:
            roles[player["id"]] = role
            used.add(role)

    give(_single(players, SUPPORT_ITEMS), "support")
    give(_single(players, JUNGLE_ITEMS), "jungle")

    laners = [p for p in players if p["id"] not in roles]
    if len(laners) == 3 and all(p["lane_d"] is not None for p in laners):
        for player, role in zip(sorted(laners, key=lambda p: -p["lane_d"]), ("top", "mid", "bot")):
            give(player, role)
    else:
        for player in laners:
            if player["lane_d"] is not None:
                give(player, _lane_of(player["lane_d"]))

    for player in sorted(players, key=lambda p: p["slot"]):
        if player["id"] in roles:
            continue
        slot_role = ROLES[player["slot"]] if 0 <= player["slot"] < len(ROLES) else None
        role = slot_role if slot_role and slot_role not in used else next(r for r in ROLES if r not in used)
        give(player, role)
    return roles
