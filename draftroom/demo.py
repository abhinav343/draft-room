"""Made-up games for demo mode, so the app can be tried without the hackathon data.

Nothing here comes from the GRID data. The teams, players, pools and results are
invented and drawn with a fixed random seed; only the champion names are real.
Records have the same shape as the ones ``load.parse_series`` returns.
"""
import random
from datetime import datetime, timedelta

from .draft import Draft

ROLES = ("top", "jungle", "mid", "bot", "support")

CHAMPIONS = {
    "top": ["Aatrox", "Camille", "Fiora", "Garen", "Gwen", "Irelia", "Jax", "Kennen", "Malphite", "Mordekaiser",
            "Ornn", "Shen", "Sion", "Teemo", "Urgot", "Volibear"],
    "jungle": ["Amumu", "Diana", "Ekko", "Elise", "Graves", "Hecarim", "Kha'Zix", "Kindred", "Lee Sin", "Lillia",
               "Nidalee", "Rammus", "Rengar", "Viego", "Warwick", "Zac"],
    "mid": ["Ahri", "Anivia", "Annie", "Cassiopeia", "Fizz", "Kassadin", "Katarina", "LeBlanc", "Lissandra", "Lux",
            "Malzahar", "Syndra", "Twisted Fate", "Veigar", "Viktor", "Zed"],
    "bot": ["Aphelios", "Ashe", "Caitlyn", "Draven", "Jhin", "Jinx", "Kog'Maw", "Lucian", "Miss Fortune", "Samira",
            "Sivir", "Tristana", "Twitch", "Vayne", "Xayah", "Zeri"],
    "support": ["Alistar", "Blitzcrank", "Braum", "Janna", "Leona", "Lulu", "Milio", "Morgana", "Nami", "Pyke",
                "Rakan", "Sona", "Soraka", "Taric", "Thresh", "Zyra"],
}

# name, hidden strength, players from top to support
TEAMS = [
    ("Copper Owls", 0.5, ["Thimble", "Ottoman", "Parsnip", "Tugboat", "Mothball"]),
    ("Harbour Foxes", 0.4, ["Gravel", "Lampshade", "Turnip", "Doorbell", "Marzipan"]),
    ("Quiet Comets", 0.1, ["Bathmat", "Crumpet", "Snorkel", "Woodchip", "Teaspoon"]),
    ("Salt Lanterns", 0.0, ["Pillowcase", "Gherkin", "Trellis", "Hubcap", "Nutmeg Joe"]),
    ("Tin Rockets", -0.3, ["Driftwood", "Porridge", "Corkscrew", "Windsock", "Beanbag"]),
    ("Velvet Moose", -0.6, ["Sawdust", "Radish", "Clothespeg", "Paperclip", "Umbrella Stan"]),
]
SERIES = 96
START = datetime(2025, 1, 11, 17)


def _make_teams(rng):
    out = []
    for t, (name, strength, names) in enumerate(TEAMS):
        players = []
        for role, player in zip(ROLES, names):
            champs = rng.sample(CHAMPIONS[role], 10)
            weights = [9, 7, 6, 5, 4, 3, 2, 2, 1, 1]
            players.append({"id": f"demo-{t}-{role}", "name": player, "role": role, "pool": dict(zip(champs, weights))})
        out.append({"id": f"demo-{t}", "name": name, "strength": strength, "players": players})
    return out


def _choose(rng, weights):
    return rng.choices(list(weights), list(weights.values()))[0]


def _draft(rng, sides, first, locked):
    """Play out one legal draft. Returns the actions and each side's champion by role."""
    everyone = {c for champs in CHAMPIONS.values() for c in champs}
    draft = Draft(first, locked, everyone)
    got = {"blue": {}, "red": {}}
    while (step := draft.next_step()):
        side = step["side"]
        other = "red" if side == "blue" else "blue"
        free = draft.available()
        target = side if step["type"] == "pick" else other
        weights = {}
        for p in sides[target]["players"]:
            if p["role"] in got[target]:
                continue
            open_pool = {c: w ** 1.5 for c, w in p["pool"].items() if c in free}
            if not open_pool and step["type"] == "pick":  # pool used up late in a series
                open_pool = {c: 0.1 for c in CHAMPIONS[p["role"]] if c in free}
            weights.update({(c, p["role"]): w for c, w in open_pool.items()})
        if not weights:
            weights = {(c, None): 1 for c in sorted(free)}
        champ, role = _choose(rng, weights)
        draft.apply(champ)
        if step["type"] == "pick":
            got[side][role] = champ
    return draft.actions, got


def demo_games(seed=11):
    """About 250 invented games in Fearless series, oldest first."""
    rng = random.Random(seed)
    teams = _make_teams(rng)
    games = []
    for s in range(SERIES):
        a, b = rng.sample(teams, 2)
        day = START + timedelta(days=round(s * 620 / SERIES))
        best_of = 5 if s % 8 == 7 else 3
        locked, wins, n = set(), {a["id"]: 0, b["id"]: 0}, 0
        blue, red = a, b
        while max(wins.values()) <= best_of // 2:
            n += 1
            first = "red" if day.year == 2026 and rng.random() < 0.25 else "blue"
            sides = {"blue": blue, "red": red}
            actions, got = _draft(rng, sides, first, locked)
            p_blue = 1 / (1 + 2.718281828 ** -(blue["strength"] - red["strength"] + 0.1))
            winner = "blue" if rng.random() < p_blue else "red"
            games.append({
                "series": f"demo-s{s + 1}", "event": f"Demo League - {day.year}", "stage": "",
                "date": (day + timedelta(hours=n - 1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "game_id": f"demo-s{s + 1}-g{n}", "game_no": n, "patch": "demo", "format": f"best-of-{best_of}",
                "valid": True, "complete": True, "first_drafter": first, "actions": actions, "winner_side": winner,
                "teams": {side: {"id": team["id"], "name": team["name"], "won": side == winner,
                                 "players": [{"id": p["id"], "name": p["name"], "role": p["role"],
                                              "champ": got[side][p["role"]]} for p in team["players"]]}
                          for side, team in sides.items()}})
            wins[sides[winner]["id"]] += 1
            locked |= {x["champ"] for x in actions if x["type"] == "pick"}
            blue, red = red, blue
    return games
