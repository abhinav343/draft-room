from draftroom.rating import Elo, WinModel
from tests.builders import A, B, game

AP = ["Jax", "Vi", "Azir", "Varus", "Rell"]
BP = ["Gnar", "Sejuani", "Orianna", "Kai'Sa", "Nautilus"]


def test_elo_moves_toward_winner_and_pregame_uses_earlier_games_only():
    gs = [game(A, B, AP, BP, "blue") for _ in range(5)]
    elo = Elo().fit(gs)
    assert elo.rating("A") > 1500 > elo.rating("B")
    assert abs(elo.pregame(gs[0]) - 0.5) < 0.06  # first game: only the side bonus
    assert elo.pregame(gs[4]) > elo.pregame(gs[1])


def test_unknown_team_has_the_starting_rating():
    assert Elo().fit([]).rating("nobody") == 1500


def test_champion_effects_are_shrunk_and_have_uncertainty():
    gs = []
    for i in range(40):  # A and B take turns having "Strong", and whoever has it wins
        if i % 2:
            gs.append(game(A, B, ["Strong", "Vi", "Azir", "Varus", "Rell"], BP, "blue"))
        else:
            gs.append(game(A, B, AP, ["Strong", "Sejuani", "Orianna", "Kai'Sa", "Nautilus"], "red"))
    gs.append(game(A, B, ["Jax", "Vi", "Azir", "Varus", "Once"], BP, "blue"))
    m = WinModel(k=20).fit(gs)
    assert m.effect("Strong")["effect"] > 0.5
    assert abs(m.effect("Once")["effect"]) < m.effect("Strong")["effect"] / 5
    assert m.effect("Never seen")["effect"] == 0 and m.effect("Never seen")["n"] == 0
    p = m.predict("A", "B", ["Strong"], [])
    assert p["lo"] < p["p"] < p["hi"]
    assert p["draft_delta"] > 0
    assert set(p) >= {"p", "base", "draft_delta", "lo", "hi"}


def test_prediction_with_no_picks_is_the_base():
    gs = [game(A, B, AP, BP, "blue") for _ in range(3)]
    m = WinModel().fit(gs)
    p = m.predict("A", "B", [], [])
    assert p["p"] == p["base"] and p["draft_delta"] == 0


def test_blue_bonus_can_be_fixed_from_training_games():
    gs = [game(A, B, AP, BP, "blue") for _ in range(5)]
    elo = Elo(blue_logit=0.0).fit(gs)
    assert elo.blue_logit == 0.0
    assert abs(elo.pregame(gs[0]) - 0.5) < 1e-9
