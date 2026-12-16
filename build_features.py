from common import DATA, LALIGA
from features import (FEATURES, TARGET, add_opponent_features, add_player_features, load_players)

"""
Load player stats, oldest first
add the factors to all comps
add opponent factors
player[target] asked the question did he have +2 sot

"""
players = load_players()

players = add_player_features(players)

players = add_opponent_features(players)

players[TARGET] = (players["sot"] >= 2).astype(int)
 
players = players[players["competition_id"] == LALIGA]

model_data = players.dropna(subset=FEATURES)

keep = ["player_id", "player_name", "match_id", "utc_date"] + FEATURES + [TARGET]
model_data[keep].to_csv(DATA / "model_data.csv", index=False)


print(f"Rows saved: {len(model_data)}")
print(f"2+ shots on target in {model_data[TARGET].mean():.0%} of games")