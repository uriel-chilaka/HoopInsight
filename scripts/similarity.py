#The similarity model, shared by the command line (similar.py) and the web app (app.py)
#Keeping the maths in one place means a fix or change applies to both

import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FEATURES_PATH = PROJECT_ROOT / "data" / "processed" / "features_2024-25_regular-season.csv"
ID_COLUMNS = ["PLAYER_ID", "PLAYER_NAME", "TEAM_ABBREVIATION", "GP", "MIN"]

# Each category gets equal total weight, split evenly across its features.
# Without this, a category's influence would just depend on how many columns it has
# (scoring had 6 votes, playmaking 2)
CATEGORIES = {
    # USG_PCT is really "how often the play ends with you" (shots, free throws, turnovers),
    # but on its own it would get a whole category's weight, so it sits with scoring
    "scoring": ["PTS_PER100", "FGA_PER100", "TS_PCT", "FT_PCT", "USG_PCT"],
    # PFD (fouls drawn) happens on offense, so it sits with getting to the line
    "shot profile": ["FG3A_PER100", "FG3A_RATE", "FTA_PER100", "FTA_RATE", "PFD_PER100"],
    "playmaking": ["AST_PER100", "TOV_PER100"],
    "rebounding": ["OREB_PER100", "DREB_PER100"],
    # PF is a style signal (aggressive vs careful), not a measure of defensive quality
    "defense": ["STL_PER100", "BLK_PER100", "PF_PER100"],
}


# Plain-English names for display, with the original column code in brackets
FEATURE_NAMES = {
    "PTS_PER100": "Points per 100 possessions",
    "FGA_PER100": "Field goal attempts per 100 possessions",
    "TS_PCT": "True shooting %",
    "FT_PCT": "Free throw %",
    "USG_PCT": "Usage rate",
    "FG3A_PER100": "3-point attempts per 100 possessions",
    "FG3A_RATE": "Share of shots that are 3s",
    "FTA_PER100": "Free throw attempts per 100 possessions",
    "FTA_RATE": "Free throw attempts per shot",
    "PFD_PER100": "Fouls drawn per 100 possessions",
    "AST_PER100": "Assists per 100 possessions",
    "TOV_PER100": "Turnovers per 100 possessions",
    "OREB_PER100": "Offensive rebounds per 100 possessions",
    "DREB_PER100": "Defensive rebounds per 100 possessions",
    "STL_PER100": "Steals per 100 possessions",
    "BLK_PER100": "Blocks per 100 possessions",
    "PF_PER100": "Fouls committed per 100 possessions",
}


def label(column):
    """Display name for a feature, e.g. "True shooting % (TS_PCT)"."""
    return f"{FEATURE_NAMES[column]} ({column})"


def simplify(name):
    """Lowercase and strip accents, so "jokic" finds "Nikola Jokić"."""
    without_accents = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return without_accents.lower().strip()


class SimilarityModel:
    def __init__(self, features_path=FEATURES_PATH):
        self.players = pd.read_csv(features_path)
        self.feature_columns = [c for c in self.players.columns if c not in ID_COLUMNS]

        # Every feature must be in exactly one category, or it would be silently ignored or double counted
        assigned = [f for features in CATEGORIES.values() for f in features]
        if sorted(assigned) != sorted(self.feature_columns):
            raise ValueError(f"Categories do not match features. Unassigned: {set(self.feature_columns) - set(assigned)}, "
                             f"unknown or repeated: {[f for f in assigned if assigned.count(f) > 1 or f not in self.feature_columns]}")
        # Every feature needs a display name, or the app would crash on a new feature
        unnamed = set(self.feature_columns) - set(FEATURE_NAMES)
        if unnamed:
            raise ValueError(f"Features without a display name in FEATURE_NAMES: {unnamed}")
        self.weights = pd.Series({f: 1 / len(features) for features in CATEGORIES.values() for f in features})[self.feature_columns]

        # Standardize: each value becomes "standard deviations from the league average",
        # so a big number like points per 100 cannot drown out a small one like TS%
        features = self.players[self.feature_columns]
        self.z = (features - features.mean()) / features.std()

        # Scaling each feature by sqrt(weight) makes a plain Euclidean distance equal to the weighted one
        self.scaled = self.z * np.sqrt(self.weights)

        # Distance between every pair of players, used to turn a distance into a 0-100 score.
        # Done once overall, and once per category so categories can be scored the same way
        self.all_pairs = self._sorted_pair_distances(self.feature_columns)
        self.category_pairs = {c: self._sorted_pair_distances(f) for c, f in CATEGORIES.items()}

    def _sorted_pair_distances(self, columns):
        """Sorted distances between every pair of players, using only these columns."""
        values = self.scaled[columns].to_numpy()
        differences = values[:, None, :] - values[None, :, :]   # every player minus every player
        pair_distances = np.sqrt((differences ** 2).sum(axis=2))
        upper = np.triu_indices(len(values), k=1)                # each pair once, no player vs himself
        return np.sort(pair_distances[upper])

    @staticmethod
    def _percentile(sorted_pairs, distance):
        """Percent of pairs that are further apart than this distance."""
        further = len(sorted_pairs) - np.searchsorted(sorted_pairs, distance, side="right")
        return 100 * further / len(sorted_pairs)

    def find(self, query):
        """Row indices of players whose name contains the query (ignoring case and accents)."""
        query = simplify(query)
        return list(self.players.index[self.players["PLAYER_NAME"].map(simplify).str.contains(query, regex=False)])

    def score(self, distance):
        """Percent of all player pairs that are further apart than this distance."""
        return self._percentile(self.all_pairs, distance)

    def most_similar(self, target, n=5):
        """The n players closest to the target row, with score and the 2 biggest differences."""
        distances = np.sqrt(((self.scaled - self.scaled.loc[target]) ** 2).sum(axis=1))
        nearest = distances.drop(target).nsmallest(n)
        rows = []
        for index, distance in nearest.items():
            # Which features differ most between the two players (in standard deviations)
            gaps = (self.z.loc[index] - self.z.loc[target]).abs().nlargest(2)
            rows.append({
                "PLAYER_NAME": self.players.loc[index, "PLAYER_NAME"],
                "TEAM": self.players.loc[index, "TEAM_ABBREVIATION"],
                "SCORE": round(float(self.score(distance)), 1),
                "BIGGEST_DIFFERENCES": list(gaps.index),   # column codes; callers choose how to display them
                "index": index,
            })
        return pd.DataFrame(rows)

    def category_similarity(self, a, b):
        """For each category, the same percentile score as the overall one, using only that category's features."""
        result = {}
        for category, features in CATEGORIES.items():
            distance = np.sqrt(((self.scaled.loc[a, features] - self.scaled.loc[b, features]) ** 2).sum())
            result[category] = round(float(self._percentile(self.category_pairs[category], distance)), 1)
        return result
