"""
download_data.py

dowloads barca matches (all compettitons) and the players stats from each one

"""

import time
import pandas as pd

from common import DATA, LALIGA, TEAM_NAME, api_get, get_matches


"""
Grab the TeamID
collect matches, turn into csv
count laliga matches
"""
team = api_get("teams", {"search": TEAM_NAME, "is_mens_team": "true", "per_page": 1})["data"][0]
TEAM_ID = team['id']
matches = pd.json_normalize(get_matches(TEAM_ID, stop_after=200))
matches.to_csv(DATA / "matches.csv", index=False)
n_laliga = (matches["competition_id"] == LALIGA).sum()

"""
Collect player stats for every match

"""

all_players = []

for i, match_id in enumerate(matches["id"], start=1):
    time.sleep(1.5)
    try:
        data = api_get(f"matches/{match_id}/player-stats")
    except Exception as e:
        print(f"    Skipped {match_id}: {e}")
        continue
    players = pd.json_normalize(data["data"])
    players["match_id"] = match_id
    all_players.append(players)
players = pd.concat(all_players, ignore_index=True)
players = players[players["team_id"] == TEAM_ID]
players = players[players["minutes_played"] > 0 ]
players = players[players["position"] == "F"]
players.to_csv(DATA / "player_stats.csv", index =False)

print(f"Forward rows saved: {len(players)}")




