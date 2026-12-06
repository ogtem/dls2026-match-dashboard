# -*- coding: utf-8 -*-
import sqlite3
import os
import datetime

SCRATCH = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(SCRATCH, "dls_matches.db")
TZ_OFFSET_HOURS = 3  # Europe/Istanbul, fixed UTC+3

conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row
cur = conn.cursor()

def section(title_tr, title_en):
    print("\n" + "=" * 70)
    print(f"{title_tr}  /  {title_en}")
    print("=" * 70)

# ---------- Overview ----------
section("GENEL OZET", "OVERVIEW")
cur.execute("SELECT COUNT(*), SUM(result='W'), SUM(result='D'), SUM(result='L') FROM matches")
total, w, d, l = cur.fetchone()
print(f"Toplam mac / Total matches: {total}  |  Galibiyet/Wins: {w} ({w/total*100:.1f}%)  Beraberlik/Draws: {d} ({d/total*100:.1f}%)  Maglubiyet/Losses: {l} ({l/total*100:.1f}%)")
cur.execute("SELECT AVG(user_score), AVG(opponent_score) FROM matches")
avg_us, avg_os = cur.fetchone()
print(f"Mac basi ortalama / Average per match: {avg_us:.2f} attigin gol/goals scored, {avg_os:.2f} yedigin gol/goals conceded")

# ---------- 1. Possession vs result ----------
section("1. TOPA SAHIP OLMA (POSSESSION) ve SONUC ILISKISI", "1. POSSESSION vs RESULT")
cur.execute("""
    SELECT result, COUNT(*), AVG(user_possession_pct)
    FROM matches WHERE user_possession_pct IS NOT NULL
    GROUP BY result ORDER BY result
""")
for row in cur.fetchall():
    print(f"  {row[0]}: {row[1]} mac/matches, ortalama possession/avg possession %{row[2]:.1f}")

cur.execute("""
    SELECT
      CASE
        WHEN user_possession_pct < 40 THEN '1) <40%'
        WHEN user_possession_pct < 50 THEN '2) 40-50%'
        WHEN user_possession_pct < 60 THEN '3) 50-60%'
        WHEN user_possession_pct < 70 THEN '4) 60-70%'
        ELSE '5) >=70%'
      END AS bucket,
      COUNT(*) AS n,
      SUM(result='W') AS wins,
      ROUND(100.0*SUM(result='W')/COUNT(*),1) AS win_pct
    FROM matches
    WHERE user_possession_pct IS NOT NULL
    GROUP BY bucket ORDER BY bucket
""")
print("\n  Possession araligina gore galibiyet orani / Win rate by possession bracket:")
for row in cur.fetchall():
    print(f"    {row[0]}: {row[1]} mac/matches, {row[2]} galibiyet/wins -> win% {row[3]}")

# correlation (pearson) possession vs goal diff
cur.execute("SELECT user_possession_pct, (user_score - opponent_score) FROM matches WHERE user_possession_pct IS NOT NULL")
rows = cur.fetchall()
import statistics
xs = [r[0] for r in rows]
ys = [r[1] for r in rows]
def pearson(xs, ys):
    n = len(xs)
    mx, my = sum(xs)/n, sum(ys)/n
    cov = sum((x-mx)*(y-my) for x,y in zip(xs,ys))
    sx = (sum((x-mx)**2 for x in xs))**0.5
    sy = (sum((y-my)**2 for y in ys))**0.5
    return cov/(sx*sy) if sx>0 and sy>0 else None
print(f"\n  Possession% ile gol farki arasindaki Pearson korelasyonu / Pearson correlation between possession% and goal diff: {pearson(xs,ys):.3f}")

# ---------- 2. Shots & accuracy ----------
section("2. SUT ve ISABET ORANLARI", "2. SHOTS & ACCURACY")
cur.execute("""
    SELECT AVG(user_shots), AVG(user_shots_on_target),
           AVG(opponent_shots), AVG(opponent_shots_on_target)
    FROM matches
""")
us, usot, os_, osot = cur.fetchone()
print(f"  Ortalama sut/mac / Avg shots per match: Sen/You {us:.2f}  |  Rakip/Opponent {os_:.2f}")
print(f"  Ortalama isabetli sut/mac / Avg shots on target per match: Sen/You {usot:.2f}  |  Rakip/Opponent {osot:.2f}")
print(f"  Isabet orani / Accuracy: Sen/You %{usot/us*100:.1f}  |  Rakip/Opponent %{osot/os_*100:.1f}")

cur.execute("""
    SELECT result, AVG(user_shots), AVG(user_shots_on_target),
           AVG(1.0*user_shots_on_target/NULLIF(user_shots,0))*100
    FROM matches GROUP BY result ORDER BY result
""")
print("\n  Sonuca gore sut istatistikleri / Shot stats by result:")
for row in cur.fetchall():
    print(f"    {row[0]}: ort. sut/avg shots {row[1]:.2f}, isabetli/on target {row[2]:.2f}, isabet%/accuracy% {row[3]:.1f}")

# conversion rate: goals per shot on target
cur.execute("SELECT SUM(user_score)*1.0/SUM(user_shots_on_target) FROM matches WHERE user_shots_on_target>0")
print(f"\n  Isabetli sut basina gol (donusum orani) / Goals per shot on target (conversion rate): {cur.fetchone()[0]:.3f}")

# ---------- 3. Goal minute distribution ----------
section("3. GOL DAKIKASI DAGILIMI", "3. GOAL MINUTE DISTRIBUTION")
cur.execute("""
    SELECT
      CASE
        WHEN minute <= 15 THEN '00-15'
        WHEN minute <= 30 THEN '16-30'
        WHEN minute <= 45 THEN '31-45'
        WHEN minute <= 60 THEN '46-60'
        WHEN minute <= 75 THEN '61-75'
        WHEN minute <= 90 THEN '76-90'
        ELSE '90+'
      END AS bucket,
      side, COUNT(*)
    FROM goals
    GROUP BY bucket, side
    ORDER BY bucket, side
""")
data = {}
for bucket, side, n in cur.fetchall():
    data.setdefault(bucket, {'user':0,'opponent':0})[side] = n
print(f"  {'Dakika/Min':<12}{'Attigin/Scored':<16}{'Yedigin/Conceded':<16}")
for bucket in ['00-15','16-30','31-45','46-60','61-75','76-90','90+']:
    v = data.get(bucket, {'user':0,'opponent':0})
    print(f"  {bucket:<12}{v['user']:<16}{v['opponent']:<16}")

# ---------- 4. Top scorers ----------
section("4. EN COK GOL ATAN OYUNCULAR (SENIN TAKIMIN)", "4. TOP SCORERS (YOUR TEAM)")
cur.execute("""
    SELECT scorer, COUNT(*) as n
    FROM goals WHERE side='user' AND scorer IS NOT NULL
    GROUP BY scorer ORDER BY n DESC LIMIT 15
""")
for scorer, n in cur.fetchall():
    print(f"  {scorer}: {n} gol/goals")

section("4b. EN COK ASIST YAPAN OYUNCULAR (SENIN TAKIMIN)", "4b. TOP ASSISTERS (YOUR TEAM)")
cur.execute("""
    SELECT assister, COUNT(*) as n
    FROM goals WHERE side='user' AND assister IS NOT NULL AND assister != ''
    GROUP BY assister ORDER BY n DESC LIMIT 10
""")
for assister, n in cur.fetchall():
    print(f"  {assister}: {n} asist/assists")

# ---------- 5. Daily & hourly performance ----------
section("5. GUNLUK PERFORMANS (haftanin gunune gore)", "5. PERFORMANCE BY DAY OF WEEK")
cur.execute("""
    SELECT weekday_name, COUNT(*), SUM(result='W'),
           ROUND(100.0*SUM(result='W')/COUNT(*),1),
           ROUND(AVG(user_score - opponent_score),2)
    FROM matches GROUP BY weekday ORDER BY weekday
""")
for row in cur.fetchall():
    print(f"  {row[0]:<10} {row[1]:>4} mac/matches | win% {row[3]:>5} | ort. gol farki/avg goal diff {row[4]:+.2f}")

section("5b. SAATLIK PERFORMANS (Turkiye saati, UTC+3 varsayimi)", "5b. PERFORMANCE BY HOUR (Turkey time, UTC+3 assumed)")
cur.execute(f"""
    SELECT CAST((hour_utc + {TZ_OFFSET_HOURS}) AS INTEGER) % 24 AS hour_local,
           COUNT(*), SUM(result='W'),
           ROUND(100.0*SUM(result='W')/COUNT(*),1),
           ROUND(AVG(user_score - opponent_score),2)
    FROM matches GROUP BY hour_local ORDER BY hour_local
""")
print(f"  {'Saat/Hour':<10}{'Mac/Matches':<14}{'Win%':<8}{'Ort.GolFarki/AvgDiff':<22}")
for row in cur.fetchall():
    print(f"  {row[0]:02d}:00     {row[1]:<14}{row[3]:<8}{row[4]:+.2f}")

# ---------- 6. Streak / tilt effect ----------
section("6. SERI (TILT) ETKISI: ust uste maglubiyet sonrasi performans", "6. STREAK (TILT) EFFECT: performance after consecutive losses")
cur.execute("SELECT match_id, result FROM matches ORDER BY match_id")
all_results = cur.fetchall()
# build streak-of-losses-entering-this-match feature
streak = 0
buckets = {}  # streak bucket -> list of this-match-is-win(1/0)
for i, (mid, res) in enumerate(all_results):
    key = streak if streak < 4 else 4
    buckets.setdefault(key, []).append(1 if res == 'W' else 0)
    if res == 'L':
        streak += 1
    else:
        streak = 0

print("  Gelen kayip serisine gore bir sonraki macta kazanma orani / Win rate in the next match, by incoming loss streak:")
labels = {
    0: '0 (seri yok / son mac kazanilmis-beraberlik) / no streak (last match was a win/draw)',
    1: '1 ust uste kayiptan sonra / after 1 consecutive loss',
    2: '2 ust uste kayiptan sonra / after 2 consecutive losses',
    3: '3 ust uste kayiptan sonra / after 3 consecutive losses',
    4: '4+ ust uste kayiptan sonra / after 4+ consecutive losses',
}
for k in sorted(buckets):
    vals = buckets[k]
    print(f"    {labels[k]}: {len(vals)} mac/matches, win% {100*sum(vals)/len(vals):.1f}")

# also check win-streak momentum effect
streak_w = 0
buckets_w = {}
for i, (mid, res) in enumerate(all_results):
    key = streak_w if streak_w < 4 else 4
    buckets_w.setdefault(key, []).append(1 if res == 'W' else 0)
    if res == 'W':
        streak_w += 1
    else:
        streak_w = 0
print("\n  Gelen galibiyet serisine gore bir sonraki macta kazanma orani / Win rate in the next match, by incoming win streak:")
labelsw = {
    0: '0 (seri yok) / no streak',
    1: '1 ust uste galibiyetten sonra / after 1 consecutive win',
    2: '2 ust uste galibiyetten sonra / after 2 consecutive wins',
    3: '3 ust uste galibiyetten sonra / after 3 consecutive wins',
    4: '4+ ust uste galibiyetten sonra / after 4+ consecutive wins',
}
for k in sorted(buckets_w):
    vals = buckets_w[k]
    print(f"    {labelsw[k]}: {len(vals)} mac/matches, win% {100*sum(vals)/len(vals):.1f}")

# tilt via session: matches played within short time of previous match (same "session")
section("6b. SESSION ICI YORGUNLUK/TILT: ardisik maclar arasindaki sureye gore performans",
        "6b. IN-SESSION FATIGUE/TILT: performance by gap between consecutive matches")
cur.execute("SELECT match_id, result, user_score, opponent_score FROM matches ORDER BY match_id")
rows = cur.fetchall()
gap_buckets = {
    '<5dk (ardisik) / <5min (back-to-back)': [],
    '5-30dk / 5-30min': [],
    '30dk-2sa / 30min-2h': [],
    '>2sa / ilk mac / >2h or first match': [],
}
prev_time = None
for mid, res, us_, os__ in rows:
    if prev_time is None:
        gap_buckets['>2sa / ilk mac / >2h or first match'].append(1 if res=='W' else 0)
    else:
        gap_min = (mid - prev_time) / 60.0
        if gap_min < 5:
            gap_buckets['<5dk (ardisik) / <5min (back-to-back)'].append(1 if res=='W' else 0)
        elif gap_min < 30:
            gap_buckets['5-30dk / 5-30min'].append(1 if res=='W' else 0)
        elif gap_min < 120:
            gap_buckets['30dk-2sa / 30min-2h'].append(1 if res=='W' else 0)
        else:
            gap_buckets['>2sa / ilk mac / >2h or first match'].append(1 if res=='W' else 0)
    prev_time = mid
for k, vals in gap_buckets.items():
    if vals:
        print(f"    {k}: {len(vals)} mac/matches, win% {100*sum(vals)/len(vals):.1f}")

# ---------- extra: conceded minute, cards, home/away ----------
section("7. EK: EV SAHIBI / DEPLASMAN FARKI", "7. EXTRA: HOME vs AWAY")
cur.execute("""
    SELECT is_home, COUNT(*), SUM(result='W'), ROUND(100.0*SUM(result='W')/COUNT(*),1),
           ROUND(AVG(user_possession_pct),1)
    FROM matches GROUP BY is_home
""")
for row in cur.fetchall():
    label = "Ev sahibi/Home" if row[0] else "Deplasman/Away"
    print(f"  {label}: {row[1]} mac/matches, win% {row[3]}, ort. possession/avg possession %{row[4]}")

section("8. EK: KART ISTATISTIKLERI", "8. EXTRA: CARD STATS")
cur.execute("SELECT SUM(user_red_cards), SUM(user_yellow_cards), SUM(opponent_red_cards), SUM(opponent_yellow_cards) FROM matches")
ur, uy, orr, oy = cur.fetchone()
print(f"  Sen/You: {ur} kirmizi/red, {uy} sari/yellow kart | Rakip/Opponent: {orr} kirmizi/red, {oy} sari/yellow kart")
cur.execute("SELECT AVG(result='W') FROM matches WHERE user_red_cards>0")
rc = cur.fetchone()[0]
if rc is not None:
    print(f"  Kirmizi kart gordugun maclarda win% / Win% in matches where you got a red card: {rc*100:.1f}")

conn.close()
