"""Build invented game records (the shape load.parse_series returns) for tests."""
from draftroom.roles import ROLES
from tests.fixtures import STANDARD

_counter = [0]


def game(blue, red, blue_picks, red_picks, winner="blue", blue_bans=None, red_bans=None,
         first="blue", series=None, game_no=1, date=None):
    """``blue``/``red`` are (team id, [5 player ids]); picks in role order top..support."""
    _counter[0] += 1
    n = _counter[0]
    blue_bans = list(blue_bans or [f"BB{n}_{i}" for i in range(5)])
    red_bans = list(red_bans or [f"RB{n}_{i}" for i in range(5)])
    pools = {("blue", "b"): blue_bans, ("red", "b"): red_bans,
             ("blue", "p"): list(_pick_order(blue_picks)), ("red", "p"): list(_pick_order(red_picks))}
    second = "red" if first == "blue" else "blue"
    actions = []
    for i in range(20):
        who = first if STANDARD[2 * i] == "B" else second
        t = STANDARD[2 * i + 1]
        actions.append({"n": i + 1, "type": "ban" if t == "b" else "pick", "side": who, "champ": pools[(who, t)].pop(0)})

    def team(spec, picks, won):
        tid, pids = spec
        return {"id": tid, "name": f"Team {tid}", "won": won,
                "players": [{"id": pid, "name": f"P{pid}", "champ": c, "role": r} for pid, c, r in zip(pids, picks, ROLES)]}

    return {"series": series or f"s{n}", "event": "Test", "stage": "", "date": date or f"2025-01-{n:02d}T00:00:00Z",
            "game_id": f"g{n}", "game_no": game_no, "patch": "15.1", "format": "best-of-3", "valid": True,
            "first_drafter": first, "actions": actions, "winner_side": winner,
            "teams": {"blue": team(blue, blue_picks, winner == "blue"), "red": team(red, red_picks, winner == "red")},
            "complete": True}


def _pick_order(picks):
    """Picks are given in role order; draft them in that order too."""
    return picks


A = ("A", ["a1", "a2", "a3", "a4", "a5"])
B = ("B", ["b1", "b2", "b3", "b4", "b5"])
C = ("C", ["c1", "c2", "c3", "c4", "c5"])
