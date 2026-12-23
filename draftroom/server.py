"""Local web server: a small JSON API over the game records, plus the static page in web/.

Binds to 127.0.0.1 only. Nothing is uploaded anywhere: the data stays on this machine.
"""
import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from .draft import Draft, IllegalAction
from .rating import WinModel
from .scout import team_report, teams as list_teams
from .series import clean_picks, fill_plan, what_if
from .suggest import champion_roles, fearless_plan, suggest

WEB = Path(__file__).resolve().parent.parent / "web"
LOW_N = 5  # fewer games than this is shown as low confidence


class App:
    def __init__(self, games, demo=False):
        self.games = games
        self.demo = demo  # made-up games: the page says so
        self.model = WinModel().fit(games)
        self.roles = champion_roles(games)
        self.champions = sorted({a["champ"] for g in games for a in g["actions"]} |
                                {p["champ"] for g in games for s in ("blue", "red") for p in g["teams"][s]["players"]})

    def teams(self, since=None):
        rows = list_teams(self.games, since)
        for r in rows:
            r["rating"] = round(self.model.elo.rating(r["id"]))
        return {"teams": rows, "champions": self.champions, "low_n": LOW_N, "demo": self.demo}

    def scout(self, team, since=None):
        out = team_report(self.games, team, since)
        out["rating"] = round(self.model.elo.rating(team))
        out["low_n"] = LOW_N
        return out

    def plan(self, us, them, games_in_series=3, since=None):
        us_r, them_r = team_report(self.games, us, since), team_report(self.games, them, since)
        out = fearless_plan(us_r, them_r, games_in_series)
        out["us"], out["them"] = us_r["team"], them_r["team"]
        out["low_n"] = LOW_N
        return out

    def series(self, body):
        us, them, n = body.get("us"), body.get("them"), body.get("games", 3)
        picks = body.get("picks") or []
        if us == them:
            return {"error": "choose two different teams"}
        if n not in (3, 5):
            return {"error": "games must be 3 or 5"}
        if not isinstance(picks, list) or not all(isinstance(g, dict) and all(isinstance(c, str) for c in g.values())
                                                  for g in picks):
            return {"error": "picks must be a list with one {player id: champion} object per game"}
        since = body.get("since")
        us_r, them_r = team_report(self.games, us, since), team_report(self.games, them, since)
        kept, notes = clean_picks(us_r, them_r, picks, n, set(self.champions))
        if body.get("fill"):
            kept = fill_plan(us_r, them_r, kept)
        return {"us": us_r["team"], "them": them_r["team"], "games": what_if(us_r, them_r, kept),
                "notes": notes, "low_n": LOW_N}

    def draft(self, body, since=None):
        us, them = body.get("us"), body.get("them")
        us_side, first = body.get("us_side"), body.get("first_side", "blue")
        if us_side not in ("blue", "red") or first not in ("blue", "red"):
            return {"error": "us_side and first_side must be blue or red"}
        actions = body.get("actions") or []
        d = Draft(first, locked=body.get("locked") or [], champions=self.champions or None)
        error, error_at = None, None
        for i, champ in enumerate(actions):
            try:
                d.apply(champ)
            except IllegalAction as exc:
                error, error_at = str(exc), i
                break
        since = body.get("since", since)
        us_r, them_r = team_report(self.games, us, since), team_report(self.games, them, since)
        out = suggest(d, us_side, us_r, them_r, self.model, self.roles)
        blue_id, red_id = (us, them) if us_side == "blue" else (them, us)
        win = self.model.predict(blue_id, red_id, d.picks("blue"), d.picks("red"))
        result = {"next": out["step"], "for": out["for"], "suggestions": out["suggestions"],
                  "picks": {s: d.picks(s) for s in ("blue", "red")}, "bans": {s: d.bans(s) for s in ("blue", "red")},
                  "win": win, "win_side": "blue",
                  "effects": [self.model.effect(c) for c in d.picks("blue") + d.picks("red")]}
        if error:
            result["error"], result["error_at"] = error, error_at
        return result


class Handler(BaseHTTPRequestHandler):
    app = None

    def log_message(self, fmt, *args):  # keep the console quiet
        pass

    def _json(self, obj, status=200):
        data = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _static(self, path):
        rel = unquote(path).lstrip("/") or "index.html"
        target = (WEB / rel).resolve()
        if WEB.resolve() not in target.parents or not target.is_file():
            self.send_error(404)
            return
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(target.name)[0] or "application/octet-stream")
        self.send_header("Cache-Control", "no-cache")  # always pick up an updated page
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        since = q.get("since") or None
        try:
            if url.path == "/api/teams":
                return self._json(self.app.teams(since))
            if url.path == "/api/scout":
                return self._json(self.app.scout(q.get("team"), since))
            if url.path == "/api/plan":
                return self._json(self.app.plan(q.get("us"), q.get("them"), int(q.get("games", 3)), since))
        except (ValueError, KeyError) as exc:
            return self._json({"error": str(exc)}, 400)
        return self._static(url.path)

    def do_POST(self):
        action = {"/api/draft": self.app.draft, "/api/series": self.app.series}.get(urlparse(self.path).path)
        if action is None:
            return self.send_error(404)
        try:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self._json({"error": "body must be JSON"}, 400)
        if not isinstance(body, dict):
            return self._json({"error": "body must be a JSON object"}, 400)
        return self._json(action(body))


def make_server(app, host="127.0.0.1", port=8000):
    handler = type("BoundHandler", (Handler,), {"app": app})
    return ThreadingHTTPServer((host, port), handler)
