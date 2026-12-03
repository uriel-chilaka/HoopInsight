#Measures each coloumn's type, missing values and range
#Facts come from the data, not from memory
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

# The _RANK columns are positions within the league, so they are summarized as a group
rank_columns = [c for c in df.columns if c.endswith("_RANK")]
stat_columns = [c for c in df.columns if c not in rank_columns]

rows = []
for column in stat_columns:
    series = df[column]
    is_numeric = pd.api.types.is_numeric_dtype(series)
    rows.append(
        {
            "column": column,
            "dtype": str(series.dtype),
            "nulls": int(series.isna().sum()),
            "min": series.min() if is_numeric else "",
            "max": series.max() if is_numeric else "",
        }
    )

print("Snapshot:", metadata["raw_file"])
print(pd.DataFrame(rows).to_string(index=False))
print(f"\n{len(rank_columns)} rank columns, nulls in any of them:",
      int(df[rank_columns].isna().sum().sum()))

# Does 0 attempts produce a null percentage, a 0, or something else?
print("\nPlayers with 0 three-point attempts:", int((df["FG3A"] == 0).sum()))
print("Their FG3_PCT values:", df.loc[df["FG3A"] == 0, "FG3_PCT"].unique())
print("Players with 0 free-throw attempts:", int((df["FTA"] == 0).sum()))
print("Their FT_PCT values:", df.loc[df["FTA"] == 0, "FT_PCT"].unique())

# Is FG_PCT just FGM / FGA, or rounded?
computed = df["FGM"] / df["FGA"]
print("\nMax |FG_PCT - FGM/FGA|:", (df["FG_PCT"] - computed).abs().max())
