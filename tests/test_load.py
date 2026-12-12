from draftroom.load import parse_series
from tests.fixtures import two_game_series

META = {"series": "900", "event": "Test League 2025", "stage": "Groups", "date": "2025-01-01T00:00:00Z"}


def games():
    return parse_series(two_game_series(), META, {"g1": {"patch": "15.1", "game_no": 1, "valid": True}})


def test_only_games_in_the_final_state_of_session_one():
    gs = games()
    assert [g["game_id"] for g in gs] == ["g1", "g2"]
    assert all(g["event"] == "Test League 2025" for g in gs)


def test_sides_winner_and_draft_order():
    g1, g2 = games()
    assert g1["teams"]["blue"]["id"] == "10" and g1["winner_side"] == "blue"
    assert g1["first_drafter"] == "blue"
    assert g2["first_drafter"] == "red"
    assert g2["teams"]["red"]["id"] == "10" and g2["winner_side"] == "blue"
    assert len(g1["actions"]) == 20 and g1["complete"]
    first = g2["actions"][0]
    assert first == {"n": 1, "type": "ban", "side": "red", "champ": "Kalista"}


def test_roles_come_from_items_and_positions_not_slot_order():
    g1, _ = games()
    alpha = {p["id"]: p for p in g1["teams"]["blue"]["players"]}
    assert alpha["a1"]["role"] == "top" and alpha["a1"]["champ"] == "Jax"
    assert alpha["a2"]["role"] == "jungle"
    assert alpha["a5"]["role"] == "support" and alpha["a5"]["champ"] == "Rell"
    assert alpha["a4"]["role"] == "bot"


def test_game_number_from_meta_or_sequence():
    g1, g2 = games()
    assert g1["game_no"] == 1 and g1["patch"] == "15.1"
    assert g2["game_no"] == 2


def test_incomplete_draft_is_flagged():
    lines = two_game_series()
    import json
    out = []
    for line in lines:
        env = json.loads(line)
        for e in env["events"]:
            if e.get("includesFullState") and e["seriesState"]["games"]:
                e["seriesState"]["games"][0]["draftActions"] = e["seriesState"]["games"][0]["draftActions"][:18]
        out.append(json.dumps(env))
    g1, g2 = parse_series(out, META, {})
    assert not g1["complete"] and g2["complete"]


def test_game_without_exactly_five_players_per_team_is_incomplete():
    import json
    out = []
    for line in two_game_series():
        env = json.loads(line)
        for e in env["events"]:
            if e.get("includesFullState") and e["seriesState"]["games"]:
                e["seriesState"]["games"][1]["teams"][0]["players"].pop()
        out.append(json.dumps(env))
    g1, g2 = parse_series(out, META, {})
    assert g1["complete"] and not g2["complete"]
