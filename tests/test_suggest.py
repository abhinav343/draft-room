from draftroom.draft import Draft
from draftroom.rating import WinModel
from draftroom.scout import team_report
from draftroom.suggest import champion_roles, fearless_plan, suggest
from tests.builders import A, B, game

# Team B's mid (b3) lives on Orianna; B's jungler (b2) on Sejuani. Team A's top (a1) on Jax, mid (a3) on Azir.
AP = ["Jax", "Vi", "Azir", "Varus", "Rell"]
BP = ["Gnar", "Sejuani", "Orianna", "Kai'Sa", "Nautilus"]


def history():
    gs = []
    for i in range(6):
        gs.append(game(A, B, AP, BP, "blue" if i % 2 else "red",
                       blue_bans=["Yone", "Ashe", "Zed", "Lulu", "Poppy"], red_bans=["Ahri", "Jinx", "Galio", "Karma", "Zyra"]))
    gs.append(game(B, A, ["Gnar", "Sejuani", "Syndra", "Kai'Sa", "Nautilus"], ["Jax", "Vi", "Orianna", "Varus", "Rell"], "red"))
    return gs


def setup():
    gs = history()
    return gs, team_report(gs, "A"), team_report(gs, "B"), WinModel().fit(gs), champion_roles(gs)


def test_champion_roles_are_the_most_common_role():
    roles = champion_roles(history())
    assert roles["Orianna"] == "mid" and roles["Sejuani"] == "jungle"


def test_our_ban_targets_opponent_comfort_with_a_reason():
    gs, us, them, model, roles = setup()
    d = Draft("blue", champions={c for g in gs for a in g["actions"] for c in [a["champ"]]} | set(BP) | set(AP))
    out = suggest(d, "blue", us, them, model, roles)
    assert out["for"] == "us" and out["step"]["type"] == "ban"
    top = [s["champ"] for s in out["suggestions"][:3]]
    assert set(top) <= set(BP) | {"Orianna"}
    sug = {s["champ"]: s for s in out["suggestions"]}
    assert "Sejuani" in sug and "7 of 7" in sug["Sejuani"]["reason"]


def test_pick_suggestions_fill_only_open_roles():
    gs, us, them, model, roles = setup()
    d = Draft("blue")
    for c in ["Yone", "Ahri", "Ashe", "Jinx", "Zed", "Galio", "Jax"]:
        d.apply(c)  # blue picks Jax (top) with the first pick
    for c in ["Gnar", "Sejuani"]:
        d.apply(c)
    out = suggest(d, "blue", us, them, model, roles)
    assert out["step"]["type"] == "pick" and out["for"] == "us"
    champs = [s["champ"] for s in out["suggestions"]]
    assert "Jax" not in champs
    assert all(roles.get(c) != "top" for c in champs)
    assert "Azir" in champs or "Vi" in champs


def test_opponent_step_shows_what_they_are_likely_to_do():
    gs, us, them, model, roles = setup()
    d = Draft("blue")
    d.apply("Yone")
    out = suggest(d, "blue", us, them, model, roles)
    assert out["for"] == "them"
    assert out["suggestions"] and all(s["champ"] not in {"Yone"} for s in out["suggestions"])


def test_finished_draft_has_no_suggestions():
    gs, us, them, model, roles = setup()
    d = Draft("blue")
    for i in range(20):
        d.apply(f"C{i}")
    assert suggest(d, "blue", us, them, model, roles)["suggestions"] == []


def test_fearless_plan_spends_contested_comfort_early():
    gs, us, them, model, roles = setup()
    plan = fearless_plan(us, them, games_in_series=3)
    mid = next(p for p in plan["players"] if p["role"] == "mid")
    champs = {c["champ"]: c for c in mid["champs"]}
    assert champs["Orianna"]["advice"] == "spend early"   # B plays it in 6 of 7 games
    assert champs["Azir"]["advice"] == "can hold"         # B never touches Azir
    assert champs["Azir"]["n"] == 6 and "contest" in champs["Azir"]
    assert plan["games_in_series"] == 3


def test_one_game_pool_entries_are_not_used_as_evidence():
    gs, us, them, model, roles = setup()
    d = Draft("blue")
    out = suggest(d, "blue", us, them, model, roles, k=20)
    assert "Syndra" not in {s["champ"] for s in out["suggestions"]}  # b3 played Syndra once
