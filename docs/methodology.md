# Methodology

All numbers below come from `python scripts/validate.py`, run on the League of Legends files of the hackathon data (`lol/` and `meta/`).

## Data

- 1,720 games in 721 series from the LCK, LEC, LTA and LCS, January 2025 to October 2026.
- 1,667 games are complete and valid. A game counts only if it has all 20 draft actions, a winner, exactly five players a side, and GRID did not mark the series invalid.
- No game ever repeats a champion picked earlier in its series, so every series in the data is Fearless.
- In 228 games, all in 2026, red side drafted first. Side and draft order are therefore separate inputs everywhere in the code.
- Blue side wins 52.5% of games.

Only the first feed session of each file counts, and games are taken from that session's last full state. A game started and then rolled back (`series-!started-game`) never appears there. One file has a second, junk session, which is ignored.

## Roles

The feed lists each team's players without roles, and its order is not reliable. Matching roles to list order gives only 31% to 68% agreement, depending on the league. Draft Room infers roles from the first minutes of every game:

1. **Jungle.** The player with clearly the most jungle-camp kills in the first seven minutes. The feed does not report the jungle pet purchase.
2. **Lanes.** For each player, the median of `x − y` over positions between 2:00 and 7:00. This is large at one side lane, near zero in mid lane, and large with the opposite sign at the other side lane. Of the four non-jungle players, the one nearest zero is mid. The other three split two to one: the pair is bot lane (carry and support) and the single player is top. The map is mirrored in some feeds, so the bot side is read from this split rather than assumed. When one team's split is unclear, the other team's split for the same game is used.
3. **Support.** Of the bot pair, the player with the support item, or otherwise the one with less net worth at five minutes.
4. **Settling.** Players almost never change role, so each player's most common per-game role is applied to all their games wherever it does not clash with a teammate's.

On a single game, the first three steps are noisy, roughly 80% consistent per player. After settling, the median player with 10 or more games plays 100% of their games in one role, and 11 of 251 fall below 90%. Some of those 11 may be genuine role swaps. Champion roles come out as expected: Rell and Leona support, Skarner jungle, Corki bot or mid, Jayce mostly top.

Things tried and dropped:
- Assuming a fixed map orientation. Some feeds are mirrored, and this got top and bot backwards.
- Using the support's position alone. Supports roam, so their median position often sits near the middle.
- Using the jungle pet purchase. The feed never reports it.
- Using how widely a player moves. It did not pick out the jungler.

## Predicting the winner

The games are sorted by date. The first 70% (1,166 games) are used for training and the latest 501 for testing.

| Model | Accuracy | Log loss |
|---|---:|---:|
| Blue side always wins (training rate) | 52.7% | 0.6917 |
| Picks only, k = 30 / 100 / 300 | 54.3% / 54.5% / 54.1% | 0.6932 / 0.6865 / 0.6853 |
| Team strength (Elo) | 64.1% | 0.6526 |
| Elo + picks, k = 30 / 100 / 300 | 63.9% / 64.7% / 63.9% | 0.6487 / 0.6445 / 0.6450 |

- **Elo.** Every team starts at 1500 and moves with K = 24, in date order. Blue side gets a bonus equal to its win rate, pulled towards 50% by 50 imaginary games; in this test the rate comes from the training games only. A pre-game probability only ever uses earlier games.
- **Champion effects.** For every game a champion was played in, the residual is the result minus the expected chance: from Elo for "Elo + picks", or from the blue-side rate for "Picks only". The effect is 4 × (sum of residuals) / (n + k), in log-odds, which shrinks rarely played champions towards zero. Its standard error is 2√n / (n + k). A draft's shift is the sum of its champions' effects, blue minus red.
- The app uses k = 100, the best log loss above. The live meter fits effects on all games; the table above fits them on the training games only.

**Conclusion.** Team strength explains most of what can be predicted. Picks alone are barely better than always choosing blue, and picks on top of Elo improve log loss by about 0.008 (0.6526 to 0.6445). Draft Room therefore shows the draft as a small, uncertain nudge on top of team strength. Its suggestions come from comfort, priority and denial, not from the win model.

## Suggestions

Each suggestion's score adds up these parts:

- **Comfort.** The player's share of games on the champion × (0.5 + win rate shrunk by 2 imaginary wins and 2 losses) × min(1, n/3). Only champions with at least 2 games count, and only in roles still open for the side that needs them. For a ban, that is the opponent's open roles; for a pick, our own.
- **Priority.** Half the team's rate of picking the champion in the first pick phase, if it did so at least twice.
- **Denial (picks only).** +0.15 if an opponent player has the champion in their pool (2+ games). In Fearless, taking it removes it for the rest of the series.
- **Tie-breaker.** 0.1 × the champion's effect from the win model.

On the opponent's turns the same scores, from their side, show what they are likely to do.

## Fearless plan

For each of our players, their most-played champions in the chosen period. "They pick/ban" counts the opponent's games in which they picked or banned the champion. At 30% or more, the champion is marked **spend early**: the opponent is likely to take or ban it later in the series, so it is worth using while it is open. Below 30% it is marked **can hold**. A player with fewer champions on 3 or more games than the series has games gets a warning.

## Design choices

- **A local app, not a website.** The data licence forbids sharing the match data, so Draft Room reads your own copy of it and nothing leaves your machine. A coach also needs it live during a draft, which rules out a printed report.
- **Considered and dropped.** A notebook that prints a scouting PDF was simpler, but it is a report rather than a tool and cannot follow a live draft. A Kotlin desktop app would have taken much longer to build and given a coach nothing extra.
- **Nothing to install.** The code uses only the Python standard library, which can read the compressed feeds directly, and the front end is plain HTML, CSS and JavaScript.
- **No claim that the draft decides the game.** The validation above shows team strength does most of the work, so the win meter is team strength plus a small, uncertain draft shift. A meter that overstated the draft would look impressive and be wrong.
- **League of Legends drafting only.** No VALORANT, and no in-game analysis beyond what the draft needs.
