from draftroom.scout import team_report
from tests.builders import A, B, C, game

AP = ["Jax", "Vi", "Azir", "Varus", "Rell"]
BP = ["Gnar", "Sejuani", "Orianna", "Kai'Sa", "Nautilus"]


def games():
    return [
        game(A, B, AP, BP, "blue", blue_bans=["Yone", "Ashe", "Zed", "Lulu", "Poppy"], series="s1", game_no=1),
        game(B, A, BP, ["Jax", "Xin Zhao", "Taliyah", "Ezreal", "Braum"], "red",
             red_bans=["Yone", "Kalista", "Zed", "Karma", "Zyra"], series="s1", game_no=2),
        game(A, C, ["Jax", "Vi", "Azir", "Ezreal", "Rell"], ["K'Sante", "Maokai", "Ahri", "Jinx", "Alistar"], "red",
             blue_bans=["Yone", "Ashe", "Viktor", "Lulu", "Poppy"], series="s2", game_no=1),
    ]


def test_counts_and_sides():
    r = team_report(games(), "A")
    assert r["games"] == {"n": 3, "wins": 2}
    assert r["sides"]["blue"] == {"n": 2, "wins": 1}
    assert r["sides"]["red"] == {"n": 1, "wins": 1}


def test_phase_one_bans_with_rates():
    r = team_report(games(), "A")
    bans = {b["champ"]: b for b in r["bans_phase1"]}
    assert bans["Yone"]["n"] == 3 and abs(bans["Yone"]["rate"] - 1.0) < 1e-9
    assert bans["Zed"]["n"] == 2
    assert "Lulu" not in bans  # Lulu is a phase-two ban (4th ban of the team)
    assert {b["champ"] for b in r["bans_phase2"]} >= {"Lulu", "Poppy", "Karma", "Zyra"}
    assert r["bans_phase1"][0]["champ"] == "Yone"  # most common first


def test_priority_picks_record_first_phase_and_slot():
    r = team_report(games(), "A")
    picks = {p["champ"]: p for p in r["priority_picks"]}
    assert picks["Jax"]["n"] == 3 and picks["Jax"]["wins"] == 2
    assert picks["Jax"]["first_phase"] == 3
    assert picks["Jax"]["mean_slot"] == 1.0


def test_player_pools_by_usual_role_with_counts():
    r = team_report(games(), "A")
    players = {p["id"]: p for p in r["players"]}
    assert players["a1"]["role"] == "top"
    pool = {c["champ"]: c for c in players["a4"]["pool"]}
    assert pool["Ezreal"] == {"champ": "Ezreal", "n": 2, "wins": 1}
    assert pool["Varus"]["n"] == 1


def test_fearless_by_game_number():
    r = team_report(games(), "A")
    by_no = {f["game_no"]: f for f in r["fearless"]}
    assert by_no[1]["n"] == 2 and by_no[2]["n"] == 1
    assert {p["champ"] for p in by_no[2]["picks"]} == {"Jax", "Xin Zhao", "Taliyah", "Ezreal", "Braum"}


def test_unknown_team_gives_empty_report():
    r = team_report(games(), "Z")
    assert r["games"] == {"n": 0, "wins": 0}
    assert r["players"] == [] and r["bans_phase1"] == []


def test_since_filters_by_date():
    gs = games()
    r = team_report(gs, "A", since=gs[2]["date"])
    assert r["games"]["n"] == 1


def test_contested_counts_games_with_a_pick_or_ban():
    r = team_report(games(), "A")
    contested = {c["champ"]: c["n"] for c in r["contested"]}
    assert contested["Jax"] == 3 and contested["Yone"] == 3 and contested["Lulu"] == 2
