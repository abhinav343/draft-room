"""Invented GRID-style feeds for tests. No real match data lives in this repo."""
import json

ROLE_ITEMS = ["Doran's Shield", "Health Potion", "Doran's Ring", "Doran's Blade", "Health Potion"]
# GRID positions: top lane has x - y large, bot lane x - y very negative (top, jg, mid, bot, sup).
LANE_POS = [(11000, 1500), (6000, 5000), (7200, 7000), (1500, 11000), (1700, 11200)]

STANDARD = "BbRbBbRbBbRbBpRpRpBpBpRpRbBbRbBbRpBpBpRp"


def team(tid, name, side, won, champs, player_ids, slot_order=None):
    order = slot_order or list(range(5))
    return {
        "id": tid, "name": name, "side": side, "won": won,
        "players": [{"id": player_ids[i], "name": f"P{player_ids[i]}", "character": {"name": champs[i]}} for i in order],
    }


def draft_actions(blue_id, red_id, bans_b, bans_r, picks_b, picks_r, first="blue"):
    """Build the 20 draftActions in the real order. ``first`` is the side that drafts first."""
    pools = {("B", "b"): list(bans_b), ("R", "b"): list(bans_r), ("B", "p"): list(picks_b), ("R", "p"): list(picks_r)}
    if first == "red":
        pools = {("R" if s == "B" else "B", t): v for (s, t), v in pools.items()}
    ids = {"B": blue_id if first == "blue" else red_id, "R": red_id if first == "blue" else blue_id}
    out = []
    for n in range(20):
        s, t = STANDARD[2 * n], STANDARD[2 * n + 1]
        champ = pools[(s, t)].pop(0)
        out.append({"sequenceNumber": n + 1, "type": "ban" if t == "b" else "pick",
                    "drafter": {"id": ids[s], "type": "team"}, "draftable": {"name": champ, "type": "character"}})
    return out


class Feed:
    def __init__(self, series_id="900"):
        self.sid = series_id
        self.lines = []
        self.seq = 0

    def env(self, *events):
        self.seq += 1
        self.lines.append(json.dumps({"seriesId": self.sid, "sequenceNumber": self.seq,
                                      "occurredAt": "2025-01-01T00:00:00Z", "events": list(events)}, separators=(",", ":")))

    def start_feed(self):
        self.env({"type": "grid-started-feed", "actor": {}, "target": {}})

    def start_game(self, gid):
        self.env({"type": "series-started-game", "actor": {}, "target": {"type": "game", "id": gid}})

    def rollback_game(self, gid):
        self.env({"type": "series-!started-game", "actor": {}, "target": {"type": "game", "id": gid}})

    def purchases(self, gid, teams_players, second=5):
        """teams_players: list of (team_id, [player ids in role order])."""
        for tid, pids in teams_players:
            for i, pid in enumerate(pids):
                self.env({"type": "player-purchased-item",
                          "actor": {"type": "player", "id": pid, "state": {"id": pid, "teamId": tid}},
                          "target": {"type": "item", "stateDelta": {"name": ROLE_ITEMS[i]}},
                          "seriesState": {"id": self.sid, "games": [{"id": gid, "clock": {"currentSeconds": second}}]}})

    def camps(self, gid, player_id, n=4, second=100):
        for _ in range(n):
            self.env({"type": "player-killed-BTierNPC", "actor": {"type": "player", "id": player_id, "state": {}},
                      "target": {}, "seriesState": {"id": self.sid, "games": [{"id": gid, "clock": {"currentSeconds": second}}]}})

    def positions(self, gid, teams_players, second=200, mirror=False):
        teams = []
        for tid, pids in teams_players:
            teams.append({"id": tid, "players": [{"id": pid, "position": {"x": LANE_POS[i][0], "y": LANE_POS[i][1]},
                                                  "netWorth": [2100, 2000, 2200, 2300, 1400][i]}
                                                for i, pid in enumerate(pids)]})
        self.env({"type": "player-completed-increaseLevel", "actor": {"type": "player", "id": "x", "state": {}},
                  "target": {}, "seriesState": {"id": self.sid, "games": [{"id": gid, "clock": {"currentSeconds": second}, "teams": teams}]}})

    def final(self, games, valid=True, fmt="best-of-3"):
        self.env({"type": "series-ended-game", "includesFullState": True, "actor": {}, "target": {},
                  "seriesState": {"id": self.sid, "format": fmt, "valid": valid, "games": games}})

    def end_feed(self):
        self.env({"type": "grid-ended-feed", "actor": {}, "target": {}})


def two_game_series():
    """Series 900: game g1 blue-first (A on blue wins), rolled-back game, game g2 red-first (A on red loses).

    Team A players a1..a5 (top..support), team B players b1..b5. In g1 team A's slot order is shuffled so
    roles must come from items and positions.
    """
    f = Feed("900")
    f.start_feed()
    A = ("10", ["a1", "a2", "a3", "a4", "a5"])
    B = ("20", ["b1", "b2", "b3", "b4", "b5"])
    f.start_game("g1")
    f.purchases("g1", [A, B])
    f.camps("g1", "a2")
    f.camps("g1", "b2")
    f.positions("g1", [A, B])
    f.start_game("gx")
    f.purchases("gx", [A, B])
    f.rollback_game("gx")
    f.start_game("g2")
    f.purchases("g2", [A, B])
    f.camps("g2", "a2")
    f.camps("g2", "b2")
    f.positions("g2", [A, B])
    a_champs1 = ["Jax", "Vi", "Azir", "Varus", "Rell"]
    b_champs1 = ["Gnar", "Sejuani", "Orianna", "Kai'Sa", "Nautilus"]
    a_champs2 = ["Renekton", "Xin Zhao", "Taliyah", "Ezreal", "Braum"]
    b_champs2 = ["Rumble", "Wukong", "Viktor", "Corki", "Leona"]
    g1 = {"id": "g1", "sequenceNumber": 1, "finished": True, "titleVersion": {"name": "15.1"},
          "draftActions": draft_actions("10", "20", ["Ashe", "Yone", "Ziggs", "Lulu", "Poppy"], ["Kalista", "Aurora", "Karma", "Nidalee", "Zyra"],
                                        a_champs1, b_champs1, first="blue"),
          "teams": [team("10", "Alpha", "blue", True, a_champs1, A[1], slot_order=[4, 0, 3, 1, 2]),
                    team("20", "Bravo", "red", False, b_champs1, B[1])]}
    g2 = {"id": "g2", "sequenceNumber": 2, "finished": True, "titleVersion": {"name": "15.1"},
          "draftActions": draft_actions("20", "10", ["Ashe", "Yone", "Ziggs", "Lulu", "Poppy"], ["Kalista", "Aurora", "Karma", "Nidalee", "Zyra"],
                                        b_champs2, a_champs2, first="red"),
          "teams": [team("20", "Bravo", "blue", True, b_champs2, B[1]),
                    team("10", "Alpha", "red", False, a_champs2, A[1])]}
    f.final([g1, g2])
    f.end_feed()
    # A second, junk session (as in one real file): must be ignored.
    f.start_feed()
    f.final([], valid=False)
    f.end_feed()
    return f.lines
