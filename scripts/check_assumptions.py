#Tests rules that must be true (makes <= attempts, points add up)
#Shows the data is internally sensible

import hashlib
import json
from pathlib import Path

import pandas as pd

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw" / "leaguedashplayerstats"

meta_path = sorted(RAW_DIR.glob("2024-25_regular-season_*.meta.json"))[-1]
metadata = json.loads(meta_path.read_text(encoding="utf-8"))
raw_bytes = (RAW_DIR / metadata["raw_file"]).read_bytes()

if hashlib.sha256(raw_bytes).hexdigest() != metadata["raw_sha256"]:
    raise ValueError("Snapshot does not match its recorded SHA-256")

result_set = json.loads(raw_bytes)["resultSets"][0]
df = pd.DataFrame(result_set["rowSet"], columns=result_set["headers"])


def report(label, bad_rows):
    print(f"{label}: {len(bad_rows)} violations")
    if len(bad_rows):
        print(bad_rows.head(5).to_string(index=False))


columns = ["PLAYER_NAME", "GP", "MIN", "FGM", "FGA", "FG_PCT"]

report("REB != OREB + DREB", df[df["REB"] != df["OREB"] + df["DREB"]][["PLAYER_NAME", "OREB", "DREB", "REB"]])
report("FGM > FGA", df[df["FGM"] > df["FGA"]][columns])
report("FG3M > FG3A", df[df["FG3M"] > df["FG3A"]][columns])
report("FTM > FTA", df[df["FTM"] > df["FTA"]][columns])
report("FG3A > FGA", df[df["FG3A"] > df["FGA"]][columns])
report("FG3M > FGM", df[df["FG3M"] > df["FGM"]][columns])
report("W + L != GP", df[df["W"] + df["L"] != df["GP"]][["PLAYER_NAME", "GP", "W", "L"]])

points = 2 * (df["FGM"] - df["FG3M"]) + 3 * df["FG3M"] + df["FTM"]
report("PTS != 2*FG2M + 3*FG3M + FTM", df[df["PTS"] != points][["PLAYER_NAME", "PTS", "FGM", "FG3M", "FTM"]])

zero_fga = df[df["FGA"] == 0]
print("\nPlayers with 0 FGA:", len(zero_fga))
print("Their FG_PCT values:", zero_fga["FG_PCT"].unique())

print("\nMIN per game above 48:", int((df["MIN"] / df["GP"] > 48).sum()))
print("GP above 82:", int((df["GP"] > 82).sum()))
