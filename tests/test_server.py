import json
import threading
import urllib.request

from draftroom.server import App, make_server
from tests.builders import A, B, game

AP = ["Jax", "Vi", "Azir", "Varus", "Rell"]
BP = ["Gnar", "Sejuani", "Orianna", "Kai'Sa", "Nautilus"]


def app():
    gs = [game(A, B, AP, BP, "blue" if i % 2 else "red", blue_bans=["Yone", "Ashe", "Zed", "Lulu", "Poppy"],
               red_bans=["Ahri", "Jinx", "Galio", "Karma", "Zyra"], date=f"2026-02-{i + 1:02d}T00:00:00Z")
          for i in range(6)]
    return App(gs)


def test_teams_lists_teams_with_ratings_and_champions():
    out = app().teams()
    ids = {t["id"] for t in out["teams"]}
    assert ids == {"A", "B"}
    assert all("rating" in t and t["n"] == 6 for t in out["teams"])
    assert "Orianna" in out["champions"] and out["champions"] == sorted(out["champions"])


def test_scout_returns_report_and_threshold():
    out = app().scout("B")
    assert out["games"]["n"] == 6 and out["low_n"] == 5
    assert out["rating"] > 0
    assert app().scout("nobody")["games"]["n"] == 0


def test_plan_has_both_teams_and_players():
    out = app().plan("A", "B", 3)
    assert out["games_in_series"] == 3 and len(out["players"]) == 5
    assert out["us"]["name"] == "Team A" and out["them"]["name"] == "Team B"


def test_draft_replays_actions_and_suggests():
    out = app().draft({"us": "A", "them": "B", "us_side": "blue", "first_side": "blue", "actions": ["Yone"], "locked": []})
    assert out["next"] == {"n": 2, "side": "red", "type": "ban"}
    assert out["for"] == "them" and out["bans"]["blue"] == ["Yone"]
    assert set(out["win"]) >= {"p", "base", "lo", "hi"} and out["win_side"] == "blue"


def test_draft_reports_an_illegal_action_with_its_position():
    out = app().draft({"us": "A", "them": "B", "us_side": "red", "first_side": "blue", "actions": ["Yone", "Yone"]})
    assert "already" in out["error"] and out["error_at"] == 1
    assert out["bans"]["blue"] == ["Yone"]  # the legal prefix is kept


def test_draft_rejects_fearless_locked_champion():
    out = app().draft({"us": "A", "them": "B", "us_side": "blue", "first_side": "red", "actions": ["Azir"], "locked": ["Azir"]})
    assert "Fearless" in out["error"]


def test_draft_rejects_bad_input():
    out = app().draft({"us": "A", "them": "B", "us_side": "green", "first_side": "blue", "actions": []})
    assert "error" in out


def test_http_server_serves_api_and_page_and_blocks_traversal():
    server = make_server(app(), "127.0.0.1", 0)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        base = f"http://127.0.0.1:{port}"
        teams = json.load(urllib.request.urlopen(base + "/api/teams"))
        assert len(teams["teams"]) == 2
        page = urllib.request.urlopen(base + "/").read().decode()
        assert "Draft Room" in page
        req = urllib.request.Request(base + "/api/draft", method="POST", data=json.dumps(
            {"us": "A", "them": "B", "us_side": "blue", "first_side": "blue", "actions": []}).encode(),
            headers={"Content-Type": "application/json"})
        assert json.load(urllib.request.urlopen(req))["next"]["n"] == 1
        try:
            urllib.request.urlopen(base + "/..%2f..%2fREADME.md")
            assert False, "traversal should fail"
        except urllib.error.HTTPError as e:
            assert e.code == 404
    finally:
        server.shutdown()
        server.server_close()
