from draftroom import __main__ as cli
from draftroom.demo import CHAMPIONS, TEAMS, demo_games
from draftroom.draft import ORDER, Draft
from draftroom.server import App

import pytest


def test_demo_games_are_repeatable_and_enough_for_every_team():
    games = demo_games()
    assert games == demo_games()
    rows = App(games, demo=True).teams("2026-01-01")["teams"]
    assert {r["name"] for r in rows} == {t[0] for t in TEAMS}
    assert min(r["n"] for r in rows) >= 15


def test_every_demo_draft_is_legal_and_fearless():
    everyone = {c for champs in CHAMPIONS.values() for c in champs}
    assert len(everyone) == 80  # no champion is listed in two roles
    locked = {}
    for g in demo_games():
        before = locked.setdefault(g["series"], set())
        d = Draft(g["first_drafter"], before, everyone)
        for a in g["actions"]:
            d.apply(a["champ"])  # raises if banned, picked or locked
        assert d.actions == g["actions"] and len(d.actions) == len(ORDER)
        for side in ("blue", "red"):
            assert sorted(p["champ"] for p in g["teams"][side]["players"]) == sorted(d.picks(side))
        before.update(d.picks("blue") + d.picks("red"))


def test_demo_dates_run_forward():
    dates = [g["date"] for g in demo_games()]
    assert dates == sorted(dates) and dates[0] >= "2025" and dates[-1] < "2027"


def test_the_page_is_told_when_the_games_are_made_up():
    assert App(demo_games(), demo=True).teams()["demo"] is True
    assert App(demo_games()).teams()["demo"] is False


def test_missing_data_starts_the_demo_only_when_no_path_was_given(tmp_path, monkeypatch):
    pytest.importorskip("compression.zstd")
    missing = tmp_path / "nothing"
    monkeypatch.delenv("STL_DATA_DIR", raising=False)
    monkeypatch.setattr("draftroom.load.default_data_dir", lambda: missing)
    assert cli.open_games(None, False)[1] is True
    with pytest.raises(SystemExit):
        cli.open_games(str(missing), False)
    monkeypatch.setenv("STL_DATA_DIR", str(missing))
    with pytest.raises(SystemExit):
        cli.open_games(None, False)
