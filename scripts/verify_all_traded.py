#Compared traded players against a second endpoint
#Proved each row is a full-season total
import truststore

truststore.inject_into_ssl()

import hashlib
import json
import time
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import pandas as pd
from nba_api.stats.endpoints import playercareerstats

SEASON = "2024-25"
PAUSE_SECONDS = 2
COUNT_STATS = ["GP", "FGM", "FGA", "FG3M", "FG3A", "FTM", "FTA",
               "OREB", "DREB", "REB", "AST", "TOV", "STL", "BLK", "PF", "PTS"]

ROOT = Path(__file__).resolve().parent.parent / "data" / "raw"
LEAGUE_DIR = ROOT / "leaguedashplayerstats"
CAREER_DIR = ROOT / "playercareerstats"
CAREER_DIR.mkdir(parents=True, exist_ok=True)

# Load the league snapshot, checking its hash first
meta_path = sorted(LEAGUE_DIR.glob(f"{SEASON}_regular-season_*.meta.json"))[-1]
metadata = json.loads(meta_path.read_text(encoding="utf-8"))
raw_bytes = (LEAGUE_DIR / metadata["raw_file"]).read_bytes()
if hashlib.sha256(raw_bytes).hexdigest() != metadata["raw_sha256"]:
    raise ValueError("League snapshot does not match its recorded SHA-256")

result_set = json.loads(raw_bytes)["resultSets"][0]
league = pd.DataFrame(result_set["rowSet"], columns=result_set["headers"])
traded = league[league["TEAM_COUNT"] > 1].sort_values("PLAYER_ID")
print(f"Traded players in snapshot: {len(traded)}")


def save_career_response(player_id):
    """Fetch one player's career stats and save the raw response, unless already saved."""
    existing = sorted(CAREER_DIR.glob(f"{player_id}_*.meta.json"))
    if existing:
        return False

    response = playercareerstats.PlayerCareerStats(
        player_id=player_id, per_mode36="Totals", timeout=60
    )
    retrieved_at = datetime.now(timezone.utc)
    body = response.get_response().encode("utf-8")

    base = f"{player_id}_{retrieved_at.strftime('%Y%m%dT%H%M%SZ')}"
    raw_path = CAREER_DIR / f"{base}.json"
    meta = {
        "source": "NBA.com stats API via nba_api",
        "endpoint": "playercareerstats",
        "request_url": response.get_request_url(),
        "request_parameters": response.parameters,
        "retrieved_at_utc": retrieved_at.isoformat(),
        "nba_api_version": version("nba_api"),
        "raw_file": raw_path.name,
        "raw_sha256": hashlib.sha256(body).hexdigest(),
        "raw_size_bytes": len(body),
    }
    with open(raw_path, "xb") as f:
        f.write(body)
    with open(CAREER_DIR / f"{base}.meta.json", "x", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    return True


def load_season_rows(player_id):
    """Read the saved raw response and return the player's 2024-25 regular season rows."""
    meta_file = sorted(CAREER_DIR.glob(f"{player_id}_*.meta.json"))[-1]
    meta = json.loads(meta_file.read_text(encoding="utf-8"))
    body = (CAREER_DIR / meta["raw_file"]).read_bytes()
    if hashlib.sha256(body).hexdigest() != meta["raw_sha256"]:
        raise ValueError(f"{meta['raw_file']} does not match its recorded SHA-256")
    sets = {s["name"]: s for s in json.loads(body)["resultSets"]}
    table = sets["SeasonTotalsRegularSeason"]
    career = pd.DataFrame(table["rowSet"], columns=table["headers"])
    return career[career["SEASON_ID"] == SEASON]


# Step 1: download (only what is missing)
failed = []
for number, player_id in enumerate(traded["PLAYER_ID"], start=1):
    try:
        fetched = save_career_response(int(player_id))
    except Exception as error:
        failed.append((int(player_id), repr(error)))
        print(f"[{number}/{len(traded)}] {player_id} FAILED: {error!r}")
        continue
    if fetched:
        print(f"[{number}/{len(traded)}] {player_id} saved")
        time.sleep(PAUSE_SECONDS)

# Step 2: compare, reading only from the saved files
problems = []
for _, row in traded.iterrows():
    player_id = int(row["PLAYER_ID"])
    name = row["PLAYER_NAME"]
    try:
        season = load_season_rows(player_id)
    except (IndexError, FileNotFoundError):
        problems.append((name, "no saved response"))
        continue

    stints = season[season["TEAM_ABBREVIATION"] != "TOT"]
    tot = season[season["TEAM_ABBREVIATION"] == "TOT"]

    if len(tot) != 1:
        problems.append((name, f"expected 1 TOT row, found {len(tot)}"))
        continue
    if len(stints) != row["TEAM_COUNT"]:
        problems.append((name, f"TEAM_COUNT {row['TEAM_COUNT']} but {len(stints)} stint rows"))

    for stat in COUNT_STATS:
        dash, tot_value, stint_sum = row[stat], tot[stat].iloc[0], stints[stat].sum()
        if not (dash == tot_value == stint_sum):
            problems.append((name, f"{stat}: dashboard {dash}, TOT {tot_value}, stint sum {stint_sum}"))

    # Both sources round minutes differently, so allow a small tolerance
    minutes_gap = abs(row["MIN"] - tot["MIN"].iloc[0])
    if minutes_gap > 1:
        problems.append((name, f"MIN: dashboard {row['MIN']:.1f}, TOT {tot['MIN'].iloc[0]}"))

print(f"\nPlayers checked: {len(traded)}")
print(f"Download failures: {len(failed)}")
print(f"Problems found: {len(problems)}")
for name, message in problems:
    print(f"  {name}: {message}")
for player_id, message in failed:
    print(f"  FAILED {player_id}: {message}")
