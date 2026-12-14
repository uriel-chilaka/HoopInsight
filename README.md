# HoopInsight: NBA Player Similarity Engine

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-150458?style=flat-square&logo=pandas&logoColor=white)
![NumPy](https://img.shields.io/badge/NumPy-013243?style=flat-square&logo=numpy&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)

Pick an NBA player and see who plays most like them, how close the match is, and where the two differ.

![HoopInsight app showing the players most similar to Shai Gilgeous-Alexander](docs/images/app.png)

## Highlights

- Compares **375 players** (500+ minutes, 2024-25 regular season) on **17 features** in **5 equally weighted categories**.
- Scores each match from 0 to 100 by ranking it against all **70,125 player pairs**.
- Explains every match by showing the two stats that differ most.
- Verifies every raw data file with a **SHA-256 hash** before building the dataset.
- Checks all **81 traded players** against a second NBA endpoint. 78 matched exactly, and the other 3 differ by one rebound.

## How it works

1. **Collect:** download season stats from NBA.com and save the untouched response with its hash.
2. **Clean:** join the base and advanced tables, check that they agree, and recompute percentages.
3. **Build features:** convert totals to per-100-possession rates, so playing time and team pace do not skew the comparison.
4. **Compare:** standardize each feature, weight the categories equally, and measure Euclidean distance.
5. **Score:** report the percentage of all player pairs that are less alike than this one.

| Category | Features |
| :--- | :--- |
| Scoring | Points, field goal attempts, true shooting %, free throw %, usage rate |
| Shot profile | 3-point attempts, 3-point share, free throw attempts, free throw rate, fouls drawn |
| Playmaking | Assists, turnovers |
| Rebounding | Offensive and defensive rebounds |
| Defense | Steals, blocks, fouls committed |

The reasoning behind each choice is in the [decisions log](docs/decisions.md), and every column is described in the [data dictionary](docs/data_dictionary.md).

## Skills demonstrated

- **Data engineering:** reproducible pipeline, data validation, cross-source checks
- **Statistics:** z-scores, weighted distance, percentile ranking
- **Software design:** one shared model behind both the web app and the command-line tool

## Run it

Requires Python 3.12 or newer. The data is included, so nothing needs to be downloaded first.

```bash
git clone https://github.com/uriel-chilaka/HoopInsight.git
cd HoopInsight
pip install -r requirements.txt

streamlit run scripts/app.py                 # web app
python scripts/similar.py "Nikola Jokic"     # command line
```

To rebuild the dataset from the saved raw files:

```bash
python scripts/build_dataset.py
python scripts/build_features.py
```

## Project structure

```
scripts/   Data pipeline, similarity model, web app, and command-line tool
data/      Raw API snapshots with hashes, and the processed tables
docs/      Decisions log and data dictionary
```

## Limitations

- Covers one season and uses box-score stats only.
- Does not include position, height, or tracking data, so defense is measured only by steals, blocks, and fouls.
