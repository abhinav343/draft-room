"""Run Draft Room: python -m draftroom [--port 8000] [--data PATH]"""
import argparse
import time
import webbrowser

from .load import default_data_dir, load_games
from .server import App, make_server


def main():
    ap = argparse.ArgumentParser(prog="python -m draftroom", description="League of Legends draft prep from GRID data")
    ap.add_argument("--data", default=None, help="path to the stl-hackathon-2026-grid-starter clone (or set STL_DATA_DIR)")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()

    data = args.data or default_data_dir()
    print(f"Reading League data from {data} (first run parses every feed, about a minute)...")
    t = time.time()
    games = load_games(data)
    print(f"{len(games)} games ({sum(g['complete'] for g in games)} with complete drafts) in {time.time() - t:.0f}s")
    server = make_server(App(games), "127.0.0.1", args.port)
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
