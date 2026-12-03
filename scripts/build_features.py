#Turns season totals into per-100-possession rates and style ratios, for players with enough minutes
#Totals mostly measure playing time; rates measure how a player plays
#Per possession (not per minute) also removes pace: fast teams create more chances per minute

from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
IN_PATH = PROCESSED_DIR / "players_2024-25_regular-season.csv"
OUT_PATH = PROCESSED_DIR / "features_2024-25_regular-season.csv"

MIN_MINUTES = 500  # below this, rates are too noisy (one lucky game skews them)

# Counting stats converted to "per 100 possessions". REB is left out because it is OREB + DREB
PER_100 =["PTS", "FGA", "FG3A", "FTA", "OREB", "DREB", "AST", "TOV", "STL", "BLK", "PF", "PFD"]

df = pd.read_csv(IN_PATH)
players = df[df["MIN"] >= MIN_MINUTES].copy()

features = players[["PLAYER_ID", "PLAYER_NAME", "TEAM_ABBREVIATION", "GP", "MIN"]].copy()

# Step 1: per-100-possession rates
for stat in PER_100:
    features[f"{stat}_PER100"] = players[stat] / players["POSS"] * 100

# Step 2: style ratios
# True shooting %: scoring efficiency that counts threes and free throws
features["TS_PCT"] = players["PTS"] / (2 * (players["FGA"] + 0.44 * players["FTA"]))
# Share of shots that are threes. 0 here is a real zero (shoots, but never from three)
features["FG3A_RATE"] = players["FG3A"] / players["FGA"]
# Free throws earned per shot: how often a player gets to the line
features["FTA_RATE"] = players["FTA"] / players["FGA"]
# Free throw %: a proxy for shooting touch. 3P% is left out: 9 players have 0 attempts
features["FT_PCT"] = players["FT_PCT"]
# Usage %: share of team plays that end with this player (shot, free throws or turnover)
features["USG_PCT"] = players["USG_PCT"]

# Every feature needs a value for every player, or similarity cannot be computed
feature_columns = [c for c in features.columns if c.endswith("_PER100")] + ["TS_PCT", "FG3A_RATE", "FTA_RATE", "FT_PCT", "USG_PCT"]
missing = features[feature_columns].isna().sum()
if missing.any():
    raise ValueError(f"Missing feature values:\n{missing[missing > 0]}")

features.to_csv(OUT_PATH, index=False)

print("Wrote:", OUT_PATH)
print(f"Players: {len(features)} (of {len(df)}, cutoff {MIN_MINUTES} minutes)")
print(f"Features: {len(feature_columns)}")
print(features.sort_values("USG_PCT", ascending=False)[["PLAYER_NAME", "USG_PCT", "PTS_PER100", "TS_PCT"]].head(5).round(3).to_string(index=False))
print("Lowest usage:", features["USG_PCT"].min())
