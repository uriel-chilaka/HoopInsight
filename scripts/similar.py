#Command-line version: finds the players whose style is closest to a given player
#Usage: python scripts/similar.py "Nikola Jokic"
#The maths lives in similarity.py, shared with the web app

import sys

from similarity import CATEGORIES, SimilarityModel, label

query = " ".join(sys.argv[1:]).strip()
if not query:
    sys.exit('Usage: python scripts/similar.py "Player Name"')

model = SimilarityModel()
matches = model.find(query)
if len(matches) == 0:
    sys.exit(f"No player matching '{query}' with 500+ minutes")
if len(matches) > 1:
    sys.exit("More than one match, be more specific: " + ", ".join(model.players.loc[matches, "PLAYER_NAME"]))
target = matches[0]

print(f"Most similar to {model.players.loc[target, 'PLAYER_NAME']} "
      f"(2024-25, {len(model.feature_columns)} features in {len(CATEGORIES)} equally weighted categories):\n")
for rank, row in enumerate(model.most_similar(target).itertuples(), start=1):
    differences = "; ".join(label(c) for c in row.BIGGEST_DIFFERENCES)
    print(f"{rank}. {row.PLAYER_NAME:<26} score {row.SCORE:5.1f}   biggest differences: {differences}")
print(f"\nScore = % of all {len(model.all_pairs):,} player pairs that are less alike than this pair")
