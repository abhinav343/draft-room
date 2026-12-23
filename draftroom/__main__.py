"""Run Draft Room: python -m draftroom [--demo] [--port 8000] [--data PATH]"""
import argparse
import os
import sys
import time
import webbrowser

from .demo import demo_games
from .server import App, make_server


def open_games(data, demo):
    """Returns (games, whether they are the made-up ones)."""
    if demo:
        print("Demo mode: made-up teams, players and results.")
        return demo_games(), True
    try:
        from .load import default_data_dir, load_games
    except ModuleNotFoundError as exc:  # reading the feeds needs the zstd module of Python 3.14
        if exc.name not in ("compression", "compression.zstd"):
            raise
        sys.exit("Reading the match data needs Python 3.14 or newer. Try the demo instead: python -m draftroom --demo")
    path = data or default_data_dir()
    if not os.path.isdir(path):
        if data or os.environ.get("STL_DATA_DIR"):
            sys.exit(f"No match data at {path}. Check the path, or try the demo: python -m draftroom --demo")
        print(f"No match data at {path}, so this is demo mode: made-up teams, players and results.")
        return demo_games(), True
    print(f"Reading League data from {path} (first run parses every feed, one to three minutes)...")
    return load_games(path), False


def main():
    ap = argparse.ArgumentParser(prog="python -m draftroom", description="League of Legends draft prep from GRID data")
    ap.add_argument("--data", default=None, help="path to the stl-hackathon-2026-grid-starter clone (or set STL_DATA_DIR)")
    ap.add_argument("--demo", action="store_true", help="use made-up teams and games; needs no data")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()

    t = time.time()
    games, demo = open_games(args.data, args.demo)
    print(f"{len(games)} games ({sum(g['complete'] for g in games)} with complete drafts) in {time.time() - t:.0f}s")
    server = make_server(App(games, demo), "127.0.0.1", args.port)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Draft Room is running at {url}  (Ctrl+C to stop)")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
