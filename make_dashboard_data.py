# -*- coding: utf-8 -*-
import json
import os
import re

SCRATCH = os.path.dirname(os.path.abspath(__file__))
RAW_JSON = os.path.join(SCRATCH, "dls_matches_raw.json")
OUT_DIR = os.path.join(SCRATCH, "dash_data")
os.makedirs(OUT_DIR, exist_ok=True)

_NAME_RE = re.compile(r"[^\w\s.'\-]", re.UNICODE)

def clean_name(v):
    if v is None:
        return None
    v = _NAME_RE.sub("", str(v)).strip()[:80]
    return v or None

def round1(v):
    return round(v, 1) if v is not None else None

def main():
    with open(RAW_JSON, encoding="utf-8") as f:
        raw = json.load(f)
    by_mtm = {}
    for rec in raw:
        by_mtm[int(rec["MTm"])] = rec
    mtms = sorted(by_mtm.keys())

    match_rows = []
    goal_rows = []
    card_rows = []

    for mtm in mtms:
        rec = by_mtm[mtm]
        is_home = bool(rec.get("Hom"))
        hsc = rec.get("HSc", 0)
        asc = rec.get("ASc", 0)
        us, osc = (hsc, asc) if is_home else (asc, hsc)
        result = "W" if us > osc else ("L" if us < osc else "D")

        up = rec.get("UserPossession")
        op = rec.get("OpponentPossession")
        tot = (up or 0) + (op or 0)
        u_poss_pct = round1(up * 100.0 / tot) if tot else None
        o_poss_pct = round1(op * 100.0 / tot) if tot else None

        ush = rec.get("UserShots") or 0
        usot = rec.get("UserShotsOnTarget") or 0
        osh = rec.get("OpponentShots") or 0
        osot = rec.get("OpponentShotsOnTarget") or 0

        match_rows.append({
            "match_id": str(mtm),
            "mtm": mtm,
            "opponent_id": rec.get("OId"),
            "opponent_name": clean_name(rec.get("TNL")),
            "is_home": 1 if is_home else 0,
            "user_score": us,
            "opponent_score": osc,
            "goal_diff": us - osc,
            "result": result,
            "user_possession_pct": u_poss_pct,
            "opponent_possession_pct": o_poss_pct,
            "user_shots": ush,
            "user_shots_on_target": usot,
            "user_shot_accuracy_pct": round1(usot * 100.0 / ush) if ush else None,
            "opp_shots": osh,
            "opp_shots_on_target": osot,
            "opp_shot_accuracy_pct": round1(osot * 100.0 / osh) if osh else None,
            "user_corners": rec.get("UserCorners") or 0,
            "opp_corners": rec.get("OpponentCorners") or 0,
            "user_fouls": rec.get("UserFouls") or 0,
            "opp_fouls": rec.get("OpponentFouls") or 0,
            "user_offsides": rec.get("UserOffsides") or 0,
            "opp_offsides": rec.get("OpponentOffsides") or 0,
            "user_red": rec.get("UserRedCards") or 0,
            "user_yellow": sum(1 for e in rec.get("URe", []) if e.get("Ye")),
            "opp_red": rec.get("OpponentRedCards") or 0,
            "opp_yellow": sum(1 for e in rec.get("ORe", []) if e.get("Ye")),
            "home_pen": rec.get("HPe") or 0,
            "away_pen": rec.get("APe") or 0,
            "length_min": rec.get("Min"),
            "mode": rec.get("MDI"),
            "motm": clean_name(rec.get("MOTM")),
            "team_motm": rec.get("Team_MOTM") or 0,
        })

        for g in rec.get("UGo", []):
            goal_rows.append({
                "match_id": str(mtm), "mtm": mtm, "side": "user",
                "minute": g.get("Ti"), "scorer": clean_name(g.get("scorer")), "assister": clean_name(g.get("assister")),
            })
        for g in rec.get("OGo", []):
            goal_rows.append({
                "match_id": str(mtm), "mtm": mtm, "side": "opponent",
                "minute": g.get("Ti"), "scorer": clean_name(g.get("scorer")), "assister": clean_name(g.get("assister")),
            })

        for c in rec.get("URe", []):
            card_rows.append({
                "match_id": str(mtm), "mtm": mtm, "side": "user",
                "minute": c.get("Ti"), "is_yellow": 1 if c.get("Ye") else 0, "player": clean_name(c.get("player")),
            })
        for c in rec.get("ORe", []):
            card_rows.append({
                "match_id": str(mtm), "mtm": mtm, "side": "opponent",
                "minute": c.get("Ti"), "is_yellow": 1 if c.get("Ye") else 0, "player": clean_name(c.get("player")),
            })

    with open(os.path.join(OUT_DIR, "matches.json"), "w", encoding="utf-8") as f:
        json.dump(match_rows, f, ensure_ascii=False)
    with open(os.path.join(OUT_DIR, "goals.json"), "w", encoding="utf-8") as f:
        json.dump(goal_rows, f, ensure_ascii=False)
    with open(os.path.join(OUT_DIR, "cards.json"), "w", encoding="utf-8") as f:
        json.dump(card_rows, f, ensure_ascii=False)

    print("matches:", len(match_rows), "goals:", len(goal_rows), "cards:", len(card_rows))
    print("matches.json bytes:", os.path.getsize(os.path.join(OUT_DIR, "matches.json")))
    print("goals.json bytes:", os.path.getsize(os.path.join(OUT_DIR, "goals.json")))
    print("cards.json bytes:", os.path.getsize(os.path.join(OUT_DIR, "cards.json")))

if __name__ == "__main__":
    main()
