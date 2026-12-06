import json
import sqlite3
import os
import datetime

SCRATCH = os.path.dirname(os.path.abspath(__file__))
RAW_JSON = os.path.join(SCRATCH, "dls_matches_raw.json")
DB_PATH = os.path.join(SCRATCH, "dls_matches.db")

# Bu, DLS StatsTracker servisindeki hesap kimliğidir; gercek değeri public
# repoda paylaşılmaz (bkz. README "Kendi verinle çalıştırma"). dls_matches.db
# bu placeholder ile yeniden üretildi.
TRACKER_ID = "YOUR_TRACKER_ID_HERE"

def main():
    with open(RAW_JSON, encoding="utf-8") as f:
        raw = json.load(f)

    # dedupe by MTm (pagination boundary overlap produces exact duplicate records)
    by_mtm = {}
    for rec in raw:
        by_mtm[rec["MTm"]] = rec
    matches = list(by_mtm.values())
    matches.sort(key=lambda r: int(r["MTm"]))

    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.executescript("""
    CREATE TABLE matches (
        match_id INTEGER PRIMARY KEY,
        tracker_id TEXT NOT NULL,
        played_at_utc TEXT NOT NULL,
        weekday INTEGER NOT NULL,
        weekday_name TEXT NOT NULL,
        hour_utc INTEGER NOT NULL,
        opponent_id TEXT,
        opponent_name_long TEXT,
        opponent_name_short TEXT,
        is_home INTEGER NOT NULL,
        user_score INTEGER NOT NULL,
        opponent_score INTEGER NOT NULL,
        result TEXT NOT NULL CHECK(result IN ('W','D','L')),
        user_possession_raw INTEGER,
        opponent_possession_raw INTEGER,
        user_possession_pct REAL,
        user_shots INTEGER,
        user_shots_on_target INTEGER,
        user_corners INTEGER,
        user_offsides INTEGER,
        user_fouls INTEGER,
        user_red_cards INTEGER,
        user_yellow_cards INTEGER,
        opponent_shots INTEGER,
        opponent_shots_on_target INTEGER,
        opponent_corners INTEGER,
        opponent_offsides INTEGER,
        opponent_fouls INTEGER,
        opponent_red_cards INTEGER,
        opponent_yellow_cards INTEGER,
        home_penalties INTEGER,
        away_penalties INTEGER,
        match_length_min INTEGER,
        match_mode INTEGER,
        lam_ver INTEGER,
        gcr INTEGER,
        team_motm_flag INTEGER,
        motm_name TEXT,
        ttl_raw TEXT,
        raw_json TEXT NOT NULL
    );

    CREATE TABLE goals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        match_id INTEGER NOT NULL REFERENCES matches(match_id),
        side TEXT NOT NULL CHECK(side IN ('user','opponent')),
        minute INTEGER NOT NULL,
        scorer TEXT,
        assister TEXT,
        type_code INTEGER
    );

    CREATE TABLE cards (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        match_id INTEGER NOT NULL REFERENCES matches(match_id),
        side TEXT NOT NULL CHECK(side IN ('user','opponent')),
        minute INTEGER NOT NULL,
        is_yellow INTEGER NOT NULL,
        player TEXT
    );

    CREATE INDEX idx_matches_played_at ON matches(played_at_utc);
    CREATE INDEX idx_matches_result ON matches(result);
    CREATE INDEX idx_goals_match ON goals(match_id);
    CREATE INDEX idx_cards_match ON cards(match_id);
    """)

    WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

    match_rows = []
    goal_rows = []
    card_rows = []

    for rec in matches:
        match_id = int(rec["MTm"])
        dt = datetime.datetime.fromtimestamp(match_id, tz=datetime.timezone.utc)
        is_home = bool(rec.get("Hom"))
        hsc = rec.get("HSc", 0)
        asc = rec.get("ASc", 0)
        if is_home:
            user_score, opp_score = hsc, asc
        else:
            user_score, opp_score = asc, hsc
        if user_score > opp_score:
            result = "W"
        elif user_score < opp_score:
            result = "L"
        else:
            result = "D"

        up = rec.get("UserPossession")
        op = rec.get("OpponentPossession")
        poss_pct = None
        if up is not None and op is not None and (up + op) > 0:
            poss_pct = round(up * 100.0 / (up + op), 2)

        user_yellow = sum(1 for e in rec.get("URe", []) if e.get("Ye"))
        opp_yellow = sum(1 for e in rec.get("ORe", []) if e.get("Ye"))

        match_rows.append((
            match_id,
            TRACKER_ID,
            dt.strftime("%Y-%m-%d %H:%M:%S"),
            dt.weekday(),
            WEEKDAY_NAMES[dt.weekday()],
            dt.hour,
            rec.get("OId"),
            rec.get("TNL"),
            rec.get("TNS"),
            int(is_home),
            user_score,
            opp_score,
            result,
            up,
            op,
            poss_pct,
            rec.get("UserShots"),
            rec.get("UserShotsOnTarget"),
            rec.get("UserCorners"),
            rec.get("UserOffsides"),
            rec.get("UserFouls"),
            rec.get("UserRedCards"),
            user_yellow,
            rec.get("OpponentShots"),
            rec.get("OpponentShotsOnTarget"),
            rec.get("OpponentCorners"),
            rec.get("OpponentOffsides"),
            rec.get("OpponentFouls"),
            rec.get("OpponentRedCards"),
            opp_yellow,
            rec.get("HPe"),
            rec.get("APe"),
            rec.get("Min"),
            rec.get("MDI"),
            rec.get("LamVer"),
            rec.get("GCR"),
            rec.get("Team_MOTM"),
            rec.get("MOTM"),
            rec.get("TTL"),
            json.dumps(rec, ensure_ascii=False),
        ))

        for g in rec.get("UGo", []):
            goal_rows.append((match_id, "user", g.get("Ti"), g.get("scorer"), g.get("assister"), g.get("Ty")))
        for g in rec.get("OGo", []):
            goal_rows.append((match_id, "opponent", g.get("Ti"), g.get("scorer"), g.get("assister"), g.get("Ty")))

        for c in rec.get("URe", []):
            card_rows.append((match_id, "user", c.get("Ti"), int(bool(c.get("Ye"))), c.get("player")))
        for c in rec.get("ORe", []):
            card_rows.append((match_id, "opponent", c.get("Ti"), int(bool(c.get("Ye"))), c.get("player")))

    cur.executemany(
        "INSERT INTO matches VALUES (" + ",".join(["?"] * 40) + ")",
        match_rows,
    )
    cur.executemany(
        "INSERT INTO goals (match_id, side, minute, scorer, assister, type_code) VALUES (?,?,?,?,?,?)",
        goal_rows,
    )
    cur.executemany(
        "INSERT INTO cards (match_id, side, minute, is_yellow, player) VALUES (?,?,?,?,?)",
        card_rows,
    )

    conn.commit()

    print(f"raw records: {len(raw)}")
    print(f"unique matches inserted: {len(match_rows)}")
    print(f"goals inserted: {len(goal_rows)}")
    print(f"cards inserted: {len(card_rows)}")

    cur.execute("SELECT MIN(played_at_utc), MAX(played_at_utc) FROM matches")
    print("date range:", cur.fetchone())

    conn.close()

if __name__ == "__main__":
    main()
