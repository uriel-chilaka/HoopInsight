#Downloads the 2024-2025 league table and saves the original response, plus notes a file (when, what was requested, and a fingerprint)
#So we have evidence of exactly what the source said, and never need to re-download

import truststore

truststore.inject_into_ssl()

import hashlib
import json
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import sys

from nba_api.stats.endpoints import leaguedashplayerstats

SEASON = "2024-25"
SEASON_TYPE = "Regular Season"
# Usage: python scripts/fetch_snapshot.py [Base|Advanced]   (default Base)
MEASURE_TYPE = sys.argv[1] if len(sys.argv) > 1 else "Base"
# Each measure type gets its own folder. Other scripts load "the newest file" in a folder,
# so mixing types in one folder would make them silently load the wrong table
FOLDERS = {"Base": "leaguedashplayerstats", "Advanced": "leaguedashplayerstats_advanced"}
if MEASURE_TYPE not in FOLDERS:
    sys.exit(f"Measure type must be one of {list(FOLDERS)}")
RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw" / FOLDERS[MEASURE_TYPE]

print(f"Requesting {MEASURE_TYPE} player statistics...")

response = leaguedashplayerstats.LeagueDashPlayerStats(
    season=SEASON,
    season_type_all_star=SEASON_TYPE,
    per_mode_detailed="Totals",
    measure_type_detailed_defense=MEASURE_TYPE,
    timeout=60,
)
retrieved_at = datetime.now(timezone.utc)

# get_response() is the body as received; get_json() would re-encode it
raw_bytes = response.get_response().encode("utf-8")
row_count = len(response.get_dict()["resultSets"][0]["rowSet"])

stamp = retrieved_at.strftime("%Y%m%dT%H%M%SZ")
season_type_slug = SEASON_TYPE.lower().replace(" ", "-")
base_name = f"{SEASON}_{season_type_slug}_{stamp}"

RAW_DIR.mkdir(parents=True, exist_ok=True)
raw_path = RAW_DIR / f"{base_name}.json"
meta_path = RAW_DIR / f"{base_name}.meta.json"

metadata = {
    "source": "NBA.com stats API via nba_api",
    "endpoint": "leaguedashplayerstats",
    "request_url": response.get_request_url(),
    "request_parameters": response.parameters,
    "retrieved_at_utc": retrieved_at.isoformat(),
    "nba_api_version": version("nba_api"),
    "raw_file": raw_path.name,
    "raw_sha256": hashlib.sha256(raw_bytes).hexdigest(),
    "raw_size_bytes": len(raw_bytes),
    "row_count": row_count,
}

# "x" mode raises FileExistsError instead of overwriting an existing snapshot
with open(raw_path, "xb") as f:
    f.write(raw_bytes)

with open(meta_path, "x", encoding="utf-8") as f:
    json.dump(metadata, f, indent=2)

print("Saved raw response:", raw_path)
print("Saved metadata:", meta_path)
print("Rows:", row_count)
