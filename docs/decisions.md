# Decisions log

One line per choice and why. This file holds the answers to "why did you do it this way?"

## Data collection and verification
- **Save the raw API response and never edit it.** Results can be reproduced, and there's no need to download again.
- **Record a SHA-256 hash for each raw file and check it before every analysis.** A file that changed after download stops the script with an error, instead of quietly producing wrong numbers.
- **Open raw files with `"x"` mode.** Running the download again can't overwrite an existing snapshot.
- **Key on `PLAYER_ID`, never the name.** Names aren't unique, don't stay the same, and don't match across sources. IDs are unique and shared between endpoints.
- **Check all 81 traded players against a second endpoint (PlayerCareerStats).** This confirmed that each row is a full-season total. 3 small mismatches were documented, not hidden or patched.

## Advanced stats (usage and possessions)
- **Same endpoint, different parameter.** Downloaded with `MeasureType=Advanced` instead of `Base`, which added `USG_PCT` and `POSS`.
- **Store each measure type in its own folder.** Scripts load the newest file in a folder, so mixing the two types would make them quietly load the wrong table.
- **Take only `USG_PCT` and `POSS` from Advanced.** Its `MIN` is minutes per game, but in Base `MIN` is total minutes. Taking every column would mix the two meanings, and the 500-minute cutoff would remove everyone.
- **Check the join.** Both tables must have the same players and season, and `FGA` (which is in both) must match for every player. `validate="one_to_one"` stops duplicate keys.
- **Independent check of the true shooting formula.** Our TS% matches NBA.com's `TS_PCT` to within 0.0005, which is rounding.

## Building the clean table (`build_dataset.py`)
- **Drop the `_RANK`, fantasy and `NICKNAME` columns.** Ranks can be worked out from the other columns, and fantasy points and nicknames carry no information about playing style.
- **Recalculate percentages from makes and attempts, and leave them empty when attempts are 0.** The API stores "no attempts" as 0.0, which would look like a 0% shooter. The stored values are also rounded.
- **Add `SEASON` and `SEASON_TYPE` from the request metadata.** They aren't in the rows, but they're part of the key, so tables from other seasons can be combined later.
- **Check the key is unique before writing.** A duplicate key would make every later join unreliable.
- **Write a CSV.** At 569 rows, size and speed don't matter, and a human can read it. Switch to Parquet if the data grows to many seasons or play-by-play. pandas reads empty cells back as NaN, so don't fill them with 0 later.
- **Overwrite processed output, but never raw output.** Processed files can always be rebuilt from raw, and raw files can't be replaced.
- **Write a `.build.json` next to the output.** It records exactly which raw file, by hash, the table was built from.

## Features (`build_features.py`)
- **Use per-100-possession rates instead of totals.** Totals mostly measure playing time, while rates measure how a player plays. This started as per 36 minutes because the Base table has no possession data. After the Advanced table added `POSS`, it was switched to per 100 possessions, because that also adjusts for pace: fast teams create more chances per minute. For SGA, the top 3 matches stayed nearly the same.
- **Add usage rate (`USG_PCT`).** It's the share of team plays that end with this player. The lowest value among qualifying players is 0.073, so none of them has a fake 0.
- **Only include players with 500+ minutes (375 of 569 players).** Small samples give nonsense rates. Rates also flatter stars who missed time: Zion played 30 games and ranks 3rd in points per 36. That's fair for comparing style, but not for comparing value.
- **Leave out REB.** It's OREB + DREB, so including it would count rebounds twice.
- **Leave out 3P%, keep 3-point attempt rate.** 9 qualifying players took 0 threes, so their 3P% is undefined (0 / 0). Their attempt rate is a real 0, and it's a true fact about their style.
- **Use FT% as a measure of shooting touch.** Every qualifying player took at least one free throw, so it has no gaps.
- **Stop with an error if any feature is missing.** Similarity needs a value for every feature for every player.

## Similarity (`similar.py`)
- **Standardize every feature to a z-score first.** Features are on different scales (points per 36 is about 8 to 34, TS% about 0.50 to 0.66). Without this, points would outweigh everything else.
- **Use Euclidean distance, not cosine.** Euclidean measures how close two players are on every standardized feature, including how much they produce. Cosine compares only the shape of a player's stats, so it could match a bench player with a star. The goal is "plays like him, at his level." It's also simple to explain.
- **Weight by category, with equal total weight per category, split evenly across its features.** Without weights, a category's influence depended on how many columns it had: scoring had 6 votes, playmaking 2. The 5 categories are scoring, shot profile, playmaking, rebounding and defence.
  - **PFD (fouls drawn) goes in shot profile, not defence.** It happens on offence, when a player attacks and gets to the line.
  - **PF stays in defence, as a style signal, not a quality measure.** Foul counts don't show who's a good defender, but aggressive and careful defenders play differently.
  - **USG_PCT goes in scoring, as a simplification.** It actually measures how often the play ends with the player (shots, free throws or turnovers). On its own, it would get a whole category's weight.
  - **The script stops with an error if any feature is missing from the categories or appears twice.**
  - **Effect:** Jokić's list now includes passing big men (Giddey, Şengün). Gobert's list is all rim-running centres. Distances shrank because the weights add up to 5 instead of 17, so distances from different runs can't be compared.
- **Show a 0–100 percentile similarity score instead of the raw distance.** Score = % of all 70,125 player pairs that are less alike than this pair. It has an exact meaning, while a formula like `100 × e^(−distance)` would be an arbitrary curve.
  - **Unusual players have low top scores.** SGA's best match scores 85 and Jokić's 78. The score shows how unusual a player is, as well as who they're like.
  - **Implementation note:** each feature is scaled by √weight, so a plain Euclidean distance on the scaled values equals the weighted distance. That makes it possible to compute every pairwise distance in one pass.
- **Look players up by name, but work by row and ID.** Names are only for typing input. Lookups ignore accents, so "jokic" finds "Jokić". If more than one player matches, the script stops and asks for a more specific name instead of guessing.
- **Show the 2 biggest differences for each match.** This answers "why does the model think they're similar?"
- **Sanity check against basketball knowledge.** For SGA, I predicted Luka, Edwards, Maxey and Tatum. Luka ranked 1st, and the others ranked 10th, 13th and 21st of 374. Edwards ranks lower because half his shots are threes, against about a quarter for SGA. The model is picking up shot selection.
- **Known limitation: the model only sees box-score stats.** It has no usage rate, position, height or defensive data beyond steals and blocks. Adding those would be the next improvement.

## Web app (`app.py`)
- **Use Streamlit.** The whole web app is written in Python, so there's no separate frontend to build or explain. It backs up the "platform" claim with something that can be demoed live.
- **Keep the maths in one shared module (`similarity.py`).** Both the command line (`similar.py`) and the app use the same `SimilarityModel`, so a fix applies to both. After the refactor, the SGA results were checked and were identical to before.
- **Score each category with the same percentile method as the overall score.** A first draft used a made-up formula (`1 − gap/2`). It was replaced, because it contradicted the reason percentiles were chosen over formulas. Example: SGA vs Luka scores 71 on scoring, but 39 on rebounding and 46 on playmaking.
- **Choose players from a searchable list instead of typing a name.** This removes the problem of ambiguous names in the app.
- **Show plain-English stat names, with the code in brackets**, for example "True shooting % (TS_PCT)". Most users don't know the codes, and keeping the code shows exactly which column is meant. The names are kept in one place (`FEATURE_NAMES` in `similarity.py`). The model stops with an error if any feature has no name, so a new feature can't break the app.
- **Improved using Streamlit's official agent skills (`streamlit skills`), which follow the installed version's own documentation:**
  - **Click a row in the results to compare that player.** This replaces a second dropdown. The selection resets to the top match for each new player, and it falls back to the top match if the selected row disappears (for example, after reducing the number of matches).
  - **A player card with four headline stats**, each with the league average in its tooltip.
  - **Percentages are shown as %** (63.7% instead of 0.637), using the table's column settings (`column_config`).
  - **Every table and chart has an `alt` description**, for screen readers.
  - **Checked by running the real app in the background and controlling it through Streamlit's agent API:** switching players and changing the number of matches both worked, with no warnings in the server log. The API can't click table rows, so row selection needs a check in a browser.
- **Cache the model (`st.cache_resource`).** The 70,125 pair distances are computed once, not on every click.
- **Tested without a browser using Streamlit's `AppTest`.** The page loaded with no exceptions, and switching players updated the results.
- **List every package that's imported directly in `requirements.txt` (added numpy and streamlit).** numpy had only been installed as part of pandas.

## Fixes
- **Moving the scripts into `scripts/` broke every data path.** The paths pointed at the script's own folder. Fixed by pointing them one level up, at the project root, and re-running a script to confirm.
