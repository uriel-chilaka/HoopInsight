#Joins the verified Base and Advanced snapshots into one clean table, keyed by (PLAYER_ID, SEASON, SEASON_TYPE)
#Raw data is never edited; this output can always be rebuilt from it

import hashlib
import json
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_ROOT = PROJECT_ROOT / "data" / "raw"
OUT_DIR = PROJECT_ROOT / "data" / "processed"

KEY = ["PLAYER_ID", "SEASON", "SEASON_TYPE"]
FANTASY_COLUMNS = ["NBA_FANTASY_PTS", "WNBA_FANTASY_PTS", "FP_HIGH_SCORE"]
# Each percentage column and the makes/attempts it should be recomputed from
PERCENTAGES = {"FG_PCT": ("FGM", "FGA"), "FG3_PCT": ("FG3M", "FG3A"), "FT_PCT": ("FTM", "FTA")}
# Only these come from the Advanced table. Its MIN is minutes PER GAME (Base MIN is the
# season total), so taking every column would silently mix two meanings of MIN
ADVANCED_COLUMNS = ["USG_PCT", "POSS"]


def load_snapshot(folder):
    """Load the newest snapshot in a folder, after checking its hash."""
    raw_dir = RAW_ROOT / folder
    meta_path = sorted(raw_dir.glob("2024-25_regular-season_*.meta.json"))[-1]
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    raw_bytes = (raw_dir / meta["raw_file"]).read_bytes()
    if hashlib.sha256(raw_bytes).hexdigest() != meta["raw_sha256"]:
        raise ValueError(f"{meta['raw_file']} does not match its recorded SHA-256")
    result_set = json.loads(raw_bytes)["resultSets"][0]
    return pd.DataFrame(result_set["rowSet"], columns=result_set["headers"]), meta


# Step 1: load both snapshots and check their hashes
df, metadata = load_snapshot("leaguedashplayerstats")
advanced, advanced_metadata = load_snapshot("leaguedashplayerstats_advanced")

# Both tables must describe the same players and the same season, or the join is meaningless
if set(df["PLAYER_ID"]) != set(advanced["PLAYER_ID"]):
    raise ValueError("Base and Advanced snapshots contain different players")
if metadata["request_parameters"]["Season"] != advanced_metadata["request_parameters"]["Season"]:
    raise ValueError("Base and Advanced snapshots are from different seasons")
# FGA appears in both tables, so it is a free cross-check that rows line up after the join
merged_fga = df[["PLAYER_ID", "FGA"]].merge(advanced[["PLAYER_ID", "FGA"]], on="PLAYER_ID")
if (merged_fga["FGA_x"] != merged_fga["FGA_y"]).any():
    raise ValueError("FGA differs between Base and Advanced for some players")

df = df.merge(advanced[["PLAYER_ID"] + ADVANCED_COLUMNS], on="PLAYER_ID", how="left", validate="one_to_one")

# Step 2: drop columns that are redundant (ranks) or not useful (fantasy, nickname)
rank_columns = [c for c in df.columns if c.endswith("_RANK")]
df = df.drop(columns=rank_columns + FANTASY_COLUMNS + ["NICKNAME"])

# Step 3: recompute percentages. 0 attempts becomes missing (NaN), not a fake 0.0
for pct, (made, attempted) in PERCENTAGES.items():
    df[pct] = (df[made] / df[attempted]).where(df[attempted] > 0)

# Step 4: add season and season type from the request that produced the data
df.insert(1, "SEASON", metadata["request_parameters"]["Season"])
df.insert(2, "SEASON_TYPE", metadata["request_parameters"]["SeasonType"])

# The key must be unique, or every later join is unreliable
if df.duplicated(subset=KEY).any():
    raise ValueError("Key (PLAYER_ID, SEASON, SEASON_TYPE) is not unique")

# Step 5: write the table, plus a note of which raw file it was built from
# Overwriting is fine here (unlike raw data), because this file is rebuilt from raw
OUT_DIR.mkdir(parents=True, exist_ok=True)
out_path = OUT_DIR / "players_2024-25_regular-season.csv"
df.to_csv(out_path, index=False)

build_info = {
    "built_from": [
        {"file": metadata["raw_file"], "sha256": metadata["raw_sha256"]},
        {"file": advanced_metadata["raw_file"], "sha256": advanced_metadata["raw_sha256"]},
    ],
    "rows": len(df),
    "columns": len(df.columns),
}
out_path.with_suffix(".build.json").write_text(json.dumps(build_info, indent=2), encoding="utf-8")

print("Wrote:", out_path)
print("Shape:", df.shape)
print("Missing percentages (0 attempts):")
for pct in PERCENTAGES:
    print(f"  {pct}: {int(df[pct].isna().sum())}")
