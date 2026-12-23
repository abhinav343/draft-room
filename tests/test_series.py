from draftroom.server import App
from tests.builders import A, B, game

BP = ["Gnar", "Sejuani", "Orianna", "Kai'Sa", "Nautilus"]


def games():
    """a3 (our mid) plays Azir 4 times and Orianna 3; b3 (their mid) plays Orianna every game."""
    out = []
    for i in range(7):
        mid = "Azir" if i < 4 else "Orianna"
        theirs = BP if i < 4 else ["Gnar", "Sejuani", "Azir", "Kai'Sa", "Nautilus"]
        out.append(game(A, B, ["Jax", "Vi", mid, "Varus", "Rell"], theirs, date=f"2026-02-{i + 1:02d}T00:00:00Z"))
    return out


def call(picks, **extra):
    return App(games()).series({"us": "A", "them": "B", "games": 3, "picks": picks, **extra})


def player(out, g, team, pid):
    return next(p for p in out["games"][g][team] if p["id"] == pid)


def test_a_pick_is_gone_for_both_teams_from_the_next_game():
    out = call([{"a3": "Orianna"}])
    assert [r["champ"] for r in player(out, 0, "us", "a3")["left"]] == ["Azir", "Orianna"]
    assert [r["champ"] for r in player(out, 1, "us", "a3")["left"]] == ["Azir"]
    assert [r["champ"] for r in player(out, 1, "them", "b3")["left"]] == ["Azir"]
    assert out["games"][0]["gone"] == [] and out["games"][2]["gone"] == ["Orianna"]


def test_comfort_counts_champions_with_three_games():
    out = call([{"a3": "Azir"}])
    assert player(out, 0, "us", "a3")["comfort"] == 2 and player(out, 1, "us", "a3")["comfort"] == 1


def test_used_says_who_else_loses_the_champion():
    out = call([{"a3": "Orianna", "a1": "Jax"}])
    used = {u["champ"]: u for u in out["games"][0]["used"]}
    assert used["Orianna"]["also"] == [{"team": "them", "name": "Pb3", "n": 4}]
    assert used["Jax"]["also"] == []


def test_a_repeat_is_cleared_from_the_later_game_with_a_note():
    out = call([{"a3": "Azir"}, {"b3": "Azir"}])
    assert out["games"][1]["picks"] == {}
    assert out["notes"] == ["Pa3 already has Azir in game 1, so it was cleared for Pb3 in game 2."]


def test_a_repeat_in_the_same_game_and_an_unknown_champion_are_cleared():
    out = call([{"b3": "Azir", "a3": "Azir", "a1": "Nobody"}])
    assert out["games"][0]["picks"] == {"a3": "Azir"}
    assert len(out["notes"]) == 2


def test_fill_keeps_picks_spends_contested_first_and_never_repeats():
    out = call([{"b3": "Kai'Sa"}], fill=True)
    picks = [g["picks"] for g in out["games"]]
    assert picks[0]["b3"] == "Kai'Sa"
    assert (picks[0]["a3"], picks[1]["a3"]) == ("Orianna", "Azir")  # they play Orianna in 4 of 7 games, Azir in 3
    assert "a3" not in picks[2]  # nothing left in the pool: stays open rather than made up
    everything = [c for g in picks for c in g.values()]
    assert len(everything) == len(set(everything))


def test_bad_requests_get_an_error():
    app = App(games())
    base = {"us": "A", "them": "B", "games": 3, "picks": []}
    for bad in ({"them": "A"}, {"games": 4}, {"picks": "x"}, {"picks": [["a3"]]}, {"picks": [{"a3": 5}]}):
        assert "error" in app.series({**base, **bad})


def test_more_games_than_asked_for_and_unknown_players_are_ignored():
    out = call([{"zz": "Azir"}, {}, {}, {"a3": "Azir"}])
    assert len(out["games"]) == 3 and all(g["picks"] == {} for g in out["games"])


def test_a_team_without_games_in_the_period_gives_empty_rows():
    out = App(games()).series({"us": "A", "them": "nobody", "games": 5, "picks": []})
    assert len(out["games"]) == 5 and out["games"][0]["them"] == []
