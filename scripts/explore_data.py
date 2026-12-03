#Reads the saved file and checks the fingerprint before using it
#Analysis never touches the network, and changed data causes an error, not wrong results


import hashlib
import json
from pathlib import Path

import pandas as pd

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw" / "leaguedashplayerstats"

# Timestamps in the filenames sort chronologically, so the last one is the newest
meta_path = sorted(RAW_DIR.glob("2024-25_regular-season_*.meta.json"))[-1]
metadata = json.loads(meta_path.read_text(encoding="utf-8"))
raw_path = RAW_DIR / metadata["raw_file"]
raw_bytes = raw_path.read_bytes()

if hashlib.sha256(raw_bytes).hexdigest() != metadata["raw_sha256"]:
    raise ValueError(f"{raw_path.name} does not match its recorded SHA-256")

print("Loaded snapshot:", raw_path.name)
print("Retrieved at (UTC):", metadata["retrieved_at_utc"])

result_set = json.loads(raw_bytes)["resultSets"][0]
df = pd.DataFrame(result_set["rowSet"], columns=result_set["headers"])

print("Dataset dimensions:", df.shape)
print("Available columns:", df.columns.tolist())
print(df.head())

print("\nUnique player IDs:", df["PLAYER_ID"].nunique())
print("Duplicate player IDs:", df["PLAYER_ID"].duplicated().sum())

columns = [
    "PLAYER_NAME",
    "TEAM_ABBREVIATION",
    "TEAM_COUNT",
    "GP",
    "MIN",
    "PTS",
    "FGA",
]

print("\nPlayers associated with multiple teams:")
print(
    df.loc[df["TEAM_COUNT"] > 1, columns]
    .head(10)
    .to_string(index=False)
)
print("Players with TEAM_COUNT > 1:", (df["TEAM_COUNT"] > 1).sum())
