# Data dictionary: LeagueDashPlayerStats, 2024-25 Regular Season, Totals

Source: NBA.com stats API via nba_api 1.12.0. Snapshot `2024-25_regular-season_20261026T165606Z.json` (569 rows, 69 columns).

Status labels:
- **Confirmed**: measured from the snapshot or checked against a second source.
- **Assumed**: standard NBA meaning that has not been verified here. Do not build on it without checking.

Types and ranges below come from `profile_columns.py`, not from memory.

## Grain and keys

| Fact | Status |
|---|---|
| 569 rows, 569 unique `PLAYER_ID`, 0 duplicates | Confirmed |
| One row per player, even when traded (81 players have `TEAM_COUNT` > 1, max 3) | Confirmed |
| For a traded player, the row is the full-season total across teams. Checked all 81 traded players against PlayerCareerStats (16 count stats, stint sum vs `TOT` row vs dashboard, `verify_all_traded.py`). 78 match exactly. 3 differ by 1 in OREB and REB (see below) | Confirmed for all 81 |
| Discrepancy: Kelly Olynyk (OREB 63 vs 62, REB 207 vs 206), Vasilije Micic (OREB 21 vs 20, REB 90 vs 89), De'Andre Hunter (OREB 45 vs 44, REB 259 vs 258). In each case the dashboard is 1 higher and PlayerCareerStats stints and `TOT` agree with each other | Confirmed difference, cause unknown |
| Key for the future database: (`PLAYER_ID`, season, season type) | Design decision |

## Identifier and descriptive columns

| Column | Type | Range / nulls | Meaning | Notes |
|---|---|---|---|---|
| PLAYER_ID | int | 2544 to 1642530, 0 nulls | NBA player ID | Use as the key, never the name |
| PLAYER_NAME | text | 0 nulls | Display name | Not unique or stable across sources |
| NICKNAME | text | 0 nulls | Player nickname field | Assumed. Not used for modeling |
| TEAM_ID | int | 0 nulls | NBA team ID | Final team for traded players (Assumed from Davis, Wiggins, Simmons) |
| TEAM_ABBREVIATION | text | 0 nulls | Team code | Same caveat. Not "the team these stats belong to" for traded players |
| AGE | float | 19.0 to 40.0, 0 nulls | Player age | Assumed to be age during the season. Reference date not verified |
| TEAM_COUNT | int | 1 to 3 | Number of teams played for | Confirmed that > 1 identifies traded players |

## Count statistics (totals)

All are integers with 0 nulls. Meanings are the standard NBA definitions (Assumed) unless noted.

| Column | Range | Meaning | Notes |
|---|---|---|---|
| GP | 1 to 82 | Games played | Players with 1 game are tiny samples |
| W, L | 0 to 64 | Team wins and losses in games the player appeared in | Assumed |
| MIN | 2.60 to 3036.09 (float) | Total minutes | Fractional, so minutes appear to be tracked to the second. PlayerCareerStats rounds the same value to whole minutes (Confirmed for Davis) |
| FGM, FGA | 0 to 860, 0 to 1656 | Field goals made, attempted | Includes three-pointers |
| FG3M, FG3A | 0 to 320, 0 to 811 | Three-pointers made, attempted | |
| FTM, FTA | 0 to 601, 0 to 707 | Free throws made, attempted | |
| OREB, DREB, REB | up to 300, 710, 1010 | Offensive, defensive, total rebounds | REB = OREB + DREB is Assumed, not yet checked |
| AST, TOV | up to 880, 355 | Assists, turnovers | |
| STL, BLK | up to 229, 176 | Steals, blocks | Weak measures of defense |
| BLKA | up to 106 | Player's shots blocked by opponents | Assumed |
| PF, PFD | up to 257, 507 | Personal fouls committed, drawn | PFD meaning is Assumed |
| PTS | 0 to 2484 | Points | |
| PLUS_MINUS | -798 to 918 | Team point differential while on court | Assumed. Heavily depends on teammates |
| DD2, TD3 | up to 61, 34 | Double-doubles, triple-doubles | |

## Percentage columns

| Column | Type | Range | Finding |
|---|---|---|---|
| FG_PCT, FG3_PCT, FT_PCT | float | 0.0 to 1.0, 0 nulls | Rounded to 3 decimals: max gap from FGM / FGA is 0.0005 (Confirmed) |
| W_PCT | float | 0.0 to 1.0 | W / GP is Assumed |

**Undefined percentages are stored as 0.0, not null.**
- 28 players have 0 three-point attempts and all have `FG3_PCT` = 0.0.
- 22 players have 0 free-throw attempts and all have `FT_PCT` = 0.0.
- A value of 0.0 here means "no attempts", not "shot 0%". Treat it as missing. Never feed it into a model as a real zero.
- Recompute percentages from makes and attempts, and use null when attempts = 0. Do not rely on the provided percentage columns.

## Other columns

| Column | Notes |
|---|---|
| NBA_FANTASY_PTS, WNBA_FANTASY_PTS, FP_HIGH_SCORE | Fantasy scoring. Not useful for similarity. Likely excluded from the feature set |
| 31 `_RANK` columns | Position within this league table for each stat (Assumed). 0 nulls. Derived from the other columns, so redundant. Excluded from modeling and from the database |

## Missing from this endpoint

Not present, so not available without another source or a derived calculation: usage rate, true shooting percentage, position, height, weight, minutes per game, per-36 rates, three-point attempt rate. True shooting and attempt rates can be computed from totals. Usage and position cannot.

## Internal consistency checks (check_assumptions.py)

All Confirmed on the 569 rows, 0 violations each:
- REB = OREB + DREB
- FGM <= FGA, FG3M <= FG3A, FTM <= FTA, FG3A <= FGA, FG3M <= FGM
- W + L = GP
- PTS = 2 * (FGM - FG3M) + 3 * FG3M + FTM
- Minutes per game never exceed 48, and GP never exceeds 82

The 3 players with 0 FGA also have `FG_PCT` = 0.0, so the undefined-percentage rule applies to field goals too.

These checks show the columns agree with each other. They do not show the numbers match what actually happened in games.

## Open questions

- Why do three traded players differ by one offensive rebound between the two endpoints, and which is right? Both are NBA.com, so this may be a stat correction applied to one endpoint only. Not investigated. Impact is about 0.5% of those players' rebounds.
- What reference date does `AGE` use?
- Where will position and usage come from?
