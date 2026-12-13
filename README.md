# DLS Match Performance Dashboard

Turns my Dream League Soccer match history into a stats dashboard: win/loss
trends, possession vs. result, shot accuracy, goal-minute distribution, top
scorers/assisters, performance by weekday/hour, home vs. away, card
discipline, and a sortable table of the squad's player cards.

Python + SQLite + vanilla JS. No frameworks, no build step, no third-party
packages — a static HTML file, a small `http.server` backend, and two
plain-Python scripts that turn the raw match export into that HTML's data.

## How it works

```
dls_matches_raw.json          raw match export (list of match records)
        │
        ├── build_db.py       ──► dls_matches.db   (SQLite: matches / goals / cards)
        │                          used by analyze.py for ad-hoc stats queries
        │
        └── make_dashboard_data.py ──► dash_data/matches.json, goals.json, cards.json
                                        (flattened, dashboard-friendly JSON)

server.py   serves dashboard.html + dash_data/*.json, and on POST /api/sync
            merges newly supplied raw records into dls_matches_raw.json and
            re-runs both ETL scripts to refresh everything. The sync endpoint
            is protected by a shared token (`.sync_token`), generated on
            first run and never committed; the page picks it up automatically
            from the server, so nothing needs to be configured by hand.

dashboard.html   single-file frontend: fetches the dash_data JSON and renders
                 all the charts/leaderboards/tables client-side.
```

`dash_data/players.json` (stat cards of the players on this specific in-game
squad) was filled in by hand from in-game screenshots; the screenshots
themselves aren't part of this repo. `make_dashboard_data.py` and
`build_db.py` are idempotent; running them again fully regenerates their
outputs from `dls_matches_raw.json`.

## Running it locally

Requires Python 3.9+ (stdlib only, no third-party packages).

```bash
python server.py
# or, on Windows:
start.bat
```

Then open <http://127.0.0.1:8787/>. To rebuild the SQLite DB / dashboard JSON
from scratch (e.g. after editing `dls_matches_raw.json`):

```bash
python make_dashboard_data.py
python build_db.py
```

`analyze.py` prints a plain-text statistical report straight to the console:

```bash
python analyze.py
```

## Using it with your own data

The dashboard's "fetch new matches" button and the `TRACKER_ID` constant in
`build_db.py` are placeholders (`YOUR_TRACKER_ID_HERE`) — they identify a
specific account against Dream League Soccer's own stats backend, so I'm not
shipping mine. To live-sync your own history, put your account's tracker ID
and install timestamp in `dashboard.html` (`TID`/`ITS`, near the sync code).
Everything else works offline against whatever's already in
`dls_matches_raw.json`.

## About the sample data

`dls_matches_raw.json`, `dls_matches.db` and `dash_data/*` are real match
history from my own account, with one thing scrubbed: the account's
StatsTracker identifier (`TID`/`ITS`/`TRACKER_ID`), replaced with
`YOUR_TRACKER_ID_HERE` everywhere, because it could be used to pull this
account's live match data from the game's backend.

Everything else is data the game itself generated or displays, not personal
data: `dash_data/players.json` lists real footballers because DLS licenses
real player likenesses for its cards, and the opponent "club names" in
`dash_data/matches.json` are just pseudonymous names other players picked for
their club — the same thing a gamertag is in any match-history viewer.

If you fork this with your own match history, scrubbing your own `TID`/`ITS`
is the only thing you need to do.
