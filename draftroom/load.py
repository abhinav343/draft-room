"""Read GRID League of Legends feeds into one plain record per game.

The data is licensed and stays in its own clone (``STL_DATA_DIR``, default
``../stl-hackathon-2026-grid-starter``). The parsed records are cached under
``.cache/`` in this repo, which is git-ignored: caches built from the data are
derivatives of it and must never be committed.
"""
import csv
import json
import os
import statistics
from multiprocessing import Pool
from pathlib import Path

from compression import zstd

from .roles import assign_roles, game_bot_sign, settle_roles

START_ITEM_SECONDS = 90          # purchases before this game time are starting items
LANE_WINDOW = (120, 420)         # game seconds used for early lane positions
CAMP_KILLS = {"player-killed-ATierNPC", "player-killed-BTierNPC"}
GOLD_SECONDS = 300               # net worth sampled at about five minutes
CACHE_VERSION = 8


def default_data_dir():
    repo = Path(__file__).resolve().parent.parent
    return Path(os.environ.get("STL_DATA_DIR", repo.parent / "stl-hackathon-2026-grid-starter"))


def _game_of(event):
    games = (event.get("seriesState") or {}).get("games") or []
    return games[-1] if games else None


def parse_series(lines, series_meta, game_meta=None):
    """Parse one feed file (an iterable of JSON lines) into game records.

    Only the first feed session counts. Games are taken from the last full state of
    that session, so rolled-back games never appear.
    """
    game_meta = game_meta or {}
    session = 0
    final = None
    start_items = {}    # (game id, player id) -> [item names]
    lane_points = {}    # (game id, player id) -> [x - y]
    camps = {}          # (game id, player id) -> early jungle camp kills
    gold = {}           # (game id, player id) -> net worth at the last sample up to GOLD_SECONDS

    for line in lines:
        if '"grid-started-feed"' in line:
            session += 1
            if session > 1:
                break
        if session != 1:
            continue
        has_full = '"includesFullState":true' in line or '"includesFullState": true' in line
        if not (has_full or '"player-purchased-item"' in line or '"clock"' in line):
            continue
        env = json.loads(line)
        for e in env["events"]:
            if e.get("includesFullState") and e.get("seriesState"):
                final = e["seriesState"]
            game = _game_of(e)
            if not game:
                continue
            seconds = (game.get("clock") or {}).get("currentSeconds")
            if e["type"] == "player-purchased-item" and seconds is not None and seconds <= START_ITEM_SECONDS:
                name = ((e.get("target") or {}).get("stateDelta") or {}).get("name")
                if name:
                    start_items.setdefault((game["id"], e["actor"]["id"]), []).append(name)
            if e["type"] in CAMP_KILLS and seconds is not None and seconds <= LANE_WINDOW[1]:
                key = (game["id"], e["actor"]["id"])
                camps[key] = camps.get(key, 0) + 1
            if seconds is not None and LANE_WINDOW[0] <= seconds <= LANE_WINDOW[1]:
                for t in game.get("teams") or []:
                    for pl in t.get("players") or []:
                        pos = pl.get("position")
                        if pos:
                            lane_points.setdefault((game["id"], pl["id"]), []).append(pos["x"] - pos["y"])
                        if seconds <= GOLD_SECONDS and pl.get("netWorth") is not None:
                            gold[(game["id"], pl["id"])] = pl["netWorth"]

    if not final:
        return []
    out = []
    for idx, g in enumerate(final.get("games") or []):
        evidence_by_side, raw = {}, {}
        for t in g.get("teams") or []:
            side = t.get("side")
            if side not in ("blue", "red"):
                continue
            playing = [pl for pl in t.get("players") or [] if (pl.get("character") or {}).get("name")]
            evidence = []
            for slot, pl in enumerate(playing):
                pts = lane_points.get((g["id"], pl["id"]))
                evidence.append({"id": pl["id"], "slot": slot, "start_items": start_items.get((g["id"], pl["id"]), []),
                                 "lane_d": statistics.median(pts) if pts else None,
                                 "camps": camps.get((g["id"], pl["id"]), 0),
                                 "gold": gold.get((g["id"], pl["id"]))})
            evidence_by_side[side], raw[side] = evidence, (t, playing)
        bot_sign = game_bot_sign(list(evidence_by_side.values()))
        teams = {}
        for side, (t, playing) in raw.items():
            roles = assign_roles(evidence_by_side[side], bot_sign)
            teams[side] = {
                "id": t["id"], "name": (t.get("name") or "").strip(), "won": bool(t.get("won")),
                "players": [{"id": pl["id"], "name": (pl.get("name") or "").strip(),
                             "champ": (pl.get("character") or {}).get("name"), "role": roles.get(pl["id"])}
                            for pl in playing],
            }
        if set(teams) != {"blue", "red"}:
            continue
        side_of = {teams["blue"]["id"]: "blue", teams["red"]["id"]: "red"}
        actions = []
        for a in sorted(g.get("draftActions") or [], key=lambda a: a["sequenceNumber"]):
            side = side_of.get(a["drafter"]["id"])
            if side:
                actions.append({"n": a["sequenceNumber"], "type": a["type"], "side": side, "champ": a["draftable"]["name"]})
        winner = "blue" if teams["blue"]["won"] else "red" if teams["red"]["won"] else None
        meta = game_meta.get(g["id"], {})
        tv = g.get("titleVersion")
        patch = meta.get("patch") or (tv.get("name") if isinstance(tv, dict) else tv)
        out.append({
            "series": series_meta.get("series"), "event": series_meta.get("event"), "stage": series_meta.get("stage"),
            "date": series_meta.get("date"), "game_id": g["id"], "game_no": meta.get("game_no") or g.get("sequenceNumber") or idx + 1,
            "patch": patch, "format": final.get("format") if isinstance(final.get("format"), str) else None,
            "valid": bool(final.get("valid", True)) and meta.get("valid", True),
            "first_drafter": actions[0]["side"] if actions else None,
            "actions": actions, "winner_side": winner, "teams": teams,
            "complete": (len(actions) == 20 and winner is not None and bool(g.get("finished", True))
                         and all(len(teams[s]["players"]) == 5 for s in ("blue", "red"))),
        })
    return out


def _read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _parse_file(job):
    path, series_meta, game_meta = job
    try:
        with zstd.open(path, "rt", encoding="utf-8") as f:
            return parse_series(f, series_meta, game_meta)
    except Exception as exc:  # name the file: worker errors are otherwise hard to trace
        raise RuntimeError(f"failed to parse {path}: {exc!r}") from None


def load_games(data_dir=None, cache_dir=None, processes=None):
    """All League games, oldest first. Parses the feeds once, then reads the cache."""
    data_dir = Path(data_dir or default_data_dir())
    cache_dir = Path(cache_dir or Path(__file__).resolve().parent.parent / ".cache")
    series_csv = data_dir / "lol" / "series.csv"
    if not series_csv.exists():
        raise FileNotFoundError(
            f"No League data at {data_dir}. Clone github.com/cloud9esports/stl-hackathon-2026-grid-starter "
            "next to this repo, or set STL_DATA_DIR.")
    files = sorted((data_dir / "lol").glob("*.zst"))
    stamp = [CACHE_VERSION, len(files), max((p.stat().st_mtime for p in files), default=0)]
    cache = cache_dir / "games.cache.json"
    if cache.exists():
        saved = json.loads(cache.read_text(encoding="utf-8"))
        if saved.get("stamp") == stamp:
            return saved["games"]

    game_meta = {}
    games_csv = data_dir / "meta" / "games.csv"
    if games_csv.exists():
        for r in _read_csv(games_csv):
            if r["title"] == "lol" and r.get("session", "1") == "1":
                game_meta[r["game_id"]] = {"patch": r["patch"] or None, "game_no": int(r["game_number"]),
                                           "valid": r["session_valid"] == "True"}
    by_file = {Path(r["file"]).name: {"series": r["series_id"], "event": r["event"], "stage": r["stage"],
                                      "date": r["scheduled_start"]} for r in _read_csv(series_csv)}
    jobs = []
    for path in files:  # every feed file, including any series.csv does not list
        sid = path.name.split("_")[1]
        jobs.append((str(path), by_file.get(path.name, {"series": sid, "event": None, "stage": None, "date": None}), game_meta))
    with Pool(processes or min(8, os.cpu_count() or 1)) as pool:
        parsed = pool.map(_parse_file, jobs, chunksize=4)
    games = sorted((g for gs in parsed for g in gs), key=lambda g: (g["date"] or "", g["series"], g["game_no"]))
    settle_roles(games)
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"stamp": stamp, "games": games}), encoding="utf-8")
    return games
