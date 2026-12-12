# Draft Room

A draft-preparation tool for League of Legends coaches, built on GRID match data for the Cloud9 × JetBrains "Sky's The Limit" hackathon (category: drafting).

Pick an opponent and Draft Room answers the questions a coach asks before and during a series:

- **What do they ban and prioritise?** Phase-one and phase-two bans, first-phase picks, and each player's champion pool, with wins and losses.
- **What happens across a Fearless series?** Every series in the data is Fearless: a champion picked by either team cannot be picked again in that series. The planner shows which of our comfort picks the opponent also picks or bans, so we know which to spend early and which can wait.
- **What should we ban or pick right now?** A live draft board in the real 20-step order (either side can draft first, as some 2026 events allow) suggests each ban and pick with a one-line reason, and shows what the opponent is likely to do on their turns.

Every number shows how many games it rests on. Anything based on fewer than 5 games is greyed out.

![Live draft](docs/screenshots/draft.png)

| Scout | Fearless plan |
|---|---|
| ![Scout](docs/screenshots/scout.png) | ![Fearless plan](docs/screenshots/plan.png) |

## What the data says about predicting the winner

Most draft tools show a win percentage that moves a lot with every pick. On this data, that would be misleading. Training on the first 70% of games and testing on the latest 501 (September 2025 to October 2026):

| Model | Accuracy | Log loss |
|---|---:|---:|
| Blue side always wins | 52.7% | 0.692 |
| Picks only | 54.5% | 0.687 |
| Team strength (Elo rating) | 64.1% | 0.653 |
| Team strength + picks | 64.7% | 0.645 |

Picks on their own barely beat a coin flip, and they add only a little on top of team strength. So Draft Room's win meter starts from team strength and shows the draft as a small nudge with its uncertainty. Its suggestions come from what teams and players actually play (comfort, priority, and denying the opponent), which is where the data is strong.

Run `python scripts/validate.py` to reproduce this table and the other numbers in this README.

## Setup

You need Python 3.14 or newer (it reads `.zst` files without extra packages) and the hackathon data.

1. Clone the GRID data next to this repository. The League files are enough:

   ```bash
   git clone --filter=blob:none --sparse https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git
   cd stl-hackathon-2026-grid-starter
   git sparse-checkout set lol meta
   ```

   The folder layout should be:

   ```
   stl-hackathon-2026-grid-starter/
   draft-room/
   ```

   If the data is somewhere else, set `STL_DATA_DIR` or pass `--data PATH`.

2. Run Draft Room from this repository:

   ```bash
   python -m draftroom
   ```

   The first run reads every match feed (one to three minutes) and keeps the result in `.cache/`. It then opens `http://127.0.0.1:8000`. The server only listens on your own machine.

3. Optional: run the tests (`pip install pytest`, then `python -m pytest -q`) and the validation script.

### In PyCharm

Open the folder as a project. The `.run/` folder holds three run configurations: **Draft Room** (the app), **Tests** (pytest) and **Validate** (reproduces the numbers above). Set the project interpreter to Python 3.14 or newer first.

## How it works

- **Reading the feeds** (`draftroom/load.py`). Each GRID feed is one series. Draft Room keeps the first feed session and the games in its final state, so rolled-back games drop out. Each game records the 20 draft actions, which side drafted first, the winner, and the five players on each side.
- **Roles** (`draftroom/roles.py`). The feed has no role field, and its player order is unreliable. Roles come from the first minutes of each game: the jungler clears camps; two laners share one side lane (carry and support) and one is alone at the other (top); the laner nearest the middle is mid; the support is the poorer of the bot pair at five minutes. The map is mirrored in some feeds, so the bot side is read from that pair rather than assumed. Finally, each player's most common role across all their games settles any noisy game. Of 251 players with at least 10 games, the median plays 100% of their games in one role.
- **Scouting** (`draftroom/scout.py`). Counts of bans by phase, first-phase picks, pick order, side records, player pools, and picks by game number within a series.
- **Team strength and win chance** (`draftroom/rating.py`). A chronological Elo rating with a small blue-side bonus. Each champion gets an effect: how much teams playing it beat what Elo expected, shrunk towards zero by 100 imaginary games, with a standard error. The meter shows team strength, the draft's shift and a 90% range.
- **Suggestions and the Fearless plan** (`draftroom/suggest.py`). Bans target the opponent's comfort and priority champions in roles they have not filled yet. Picks favour our players' comfort champions in our open roles, plus a bonus for champions that also deny an opponent player. A champion counts as part of a pool only with at least 2 games. In the Fearless plan, a comfort champion the opponent picks or bans in at least 30% of their games is marked "spend early".

More detail, including what was tried and rejected, is in [docs/methodology.md](docs/methodology.md).

## Limits

- The data covers the LCK, LEC, LTA and LCS in 2025 and 2026. Ratings across leagues are not comparable, because teams from different leagues almost never meet in this data.
- Champion pools follow players across teams. A player new to a team brings their history with them; a player with few games shows little.
- A champion that never appears in the data cannot be entered in the live draft.
- The draft effect is small and uncertain by design. It is not a reason to pick a champion on its own.

## Data licence

The GRID data is licensed only for this hackathon and must not be redistributed. This repository contains no match data: the code reads your local clone, and the cache it builds stays in `.cache/`, which git ignores. The screenshots and aggregate results here are allowed by the licence.

## How it was built

Python standard library only, with a plain HTML, CSS and JavaScript front end. The tests cover the parser, role inference, scouting counts, ratings, draft rules, suggestions and the web API, using invented games only.

## Licence

Code: MIT (see [LICENSE](LICENSE)). The data is not covered by this licence.
