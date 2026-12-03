#Web app: pick a player, see the most similar players and why
#Run from the project root: streamlit run scripts/app.py
#The maths lives in similarity.py, shared with the command-line tool

import pandas as pd
import streamlit as st

from similarity import CATEGORIES, FEATURE_NAMES, SimilarityModel, label

st.set_page_config(page_title="NBA Scouting Engine", page_icon=":material/sports_basketball:", layout="wide")

# Stats stored as fractions (0.637) that should display as percentages (63.7%)
PERCENT_FEATURES = {"TS_PCT", "FT_PCT", "USG_PCT", "FG3A_RATE"}
# Headline stats on the player card: (column, how to format the value)
PROFILE_STATS = [("PTS_PER100", "{:.1f}"), ("TS_PCT", "{:.1%}"), ("USG_PCT", "{:.1%}"), ("AST_PER100", "{:.1f}")]


# Build the model once and reuse it, instead of recomputing 70,125 pair distances on every click
@st.cache_resource
def load_model():
    return SimilarityModel()


def stat_columns(features):
    """Column settings for a stats table: readable names, and percentages shown as %."""
    return {
        label(f): st.column_config.NumberColumn(label(f), format="percent" if f in PERCENT_FEATURES else "%.2f")
        for f in features
    }


model = load_model()
players = model.players

st.title("NBA Scouting Engine", icon=":material/sports_basketball:")
st.caption(f"2024-25 regular season · {len(players)} players with 500+ minutes · "
           f"{len(model.feature_columns)} stats in {len(CATEGORIES)} equally weighted categories")

# Pick from a searchable list, so there is no ambiguous name matching
names = players.sort_values("PLAYER_NAME")["PLAYER_NAME"].tolist()
left, right = st.columns([3, 1], vertical_alignment="bottom")
name = left.selectbox("Player", names, index=names.index("Shai Gilgeous-Alexander"), key="player")
count = right.slider("Number of matches", min_value=3, max_value=15, value=5, key="count")
target = players.index[players["PLAYER_NAME"] == name][0]
player = players.loc[target]

# Player card: who they are and a few headline stats, compared with the league average
with st.container(border=True):
    st.subheader(name, icon=":material/person:")
    st.caption(f"{player['TEAM_ABBREVIATION']} · {player['GP']} games · {player['MIN']:,.0f} minutes")
    for column, (stat, fmt) in zip(st.columns(len(PROFILE_STATS)), PROFILE_STATS):
        column.metric(FEATURE_NAMES[stat], fmt.format(player[stat]),
                      help=f"League average: {fmt.format(players[stat].mean())} ({stat})")

# Most similar players. Clicking a row picks who to compare with below
matches = model.most_similar(target, n=count)
st.subheader(f"Most similar to {name}", icon=":material/group:")
display = matches[["PLAYER_NAME", "TEAM", "SCORE", "BIGGEST_DIFFERENCES"]].copy()
display["BIGGEST_DIFFERENCES"] = display["BIGGEST_DIFFERENCES"].map(lambda codes: "; ".join(label(c) for c in codes))
event = st.dataframe(
    display,
    hide_index=True,
    column_config={
        "PLAYER_NAME": "Player",
        "TEAM": "Team",
        "SCORE": st.column_config.ProgressColumn("Similarity", min_value=0, max_value=100, format="%.1f"),
        "BIGGEST_DIFFERENCES": "Biggest differences",
    },
    on_select="rerun",
    selection_mode="single-row",
    selection_default={"selection": {"rows": [0]}},
    key=f"matches_{player['PLAYER_ID']}",   # a new key per player resets the selection to the top match
    alt=f"Players most similar to {name}, with similarity score and biggest differences",
)
st.caption(f"Similarity = % of all {len(model.all_pairs):,} player pairs that are less alike than this pair. "
           "Very distinctive players have lower top scores, because nobody plays quite like them. "
           "Select a row to compare.")

# Compare the target with the selected match, category by category.
# If nothing is selected (or the selected row no longer exists), use the top match
selected = event.selection.rows
row = selected[0] if selected and selected[0] < len(matches) else 0
other = matches.loc[row, "index"]
other_name = matches.loc[row, "PLAYER_NAME"]

st.subheader(f"{name} vs {other_name}", icon=":material/compare_arrows:")
by_category = pd.DataFrame({"Category": [c.capitalize() for c in CATEGORIES],
                            "Similarity": list(model.category_similarity(target, other).values())})
st.bar_chart(by_category, x="Category", y="Similarity", horizontal=True, sort=False,
             alt=f"Similarity between {name} and {other_name} in each stat category, on a 0 to 100 scale")
st.caption("Each category uses the same 0-100 scale as the overall score, using only that category's stats.")

with st.expander("Underlying stats", icon=":material/table_chart:"):
    for category, features in CATEGORIES.items():
        st.markdown(f"**{category.capitalize()}**")
        table = players.loc[[target, other], ["PLAYER_NAME"] + features].set_index("PLAYER_NAME")
        st.dataframe(table.rename(columns=label), column_config=stat_columns(features),
                     alt=f"{category.capitalize()} stats for {name} and {other_name}")
