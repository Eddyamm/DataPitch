import time
import pandas as pd
from common import DATA, LALIGA, get_matches

barca_matches = pd.read_csv(DATA / "matches.csv")

barca_matches = barca_matches[barca_matches["competition_id"] == LALIGA]

team_ids = sorted(set(barca_matches["home_team.id"]) | set(barca_matches["away_team.id"]))

oldest = pd.to_datetime(barca_matches["utc_date"]).min() - pd.Timedelta(days=150)

older_than = oldest.strftime("%Y-%m-%dT%H:%M:%SZ") 

all_matches = []
for i, team_id in enumerate(team_ids, start=1):
    all_matches += get_matches(team_id, older_than=older_than)
    print(f"  {i}/{len(team_ids)} teams done")
    time.sleep(1)

league = pd.json_normalize(all_matches)
league = league[league["competition_id"] == LALIGA]
league = league.drop_duplicates(subset="id")
league.to_csv(DATA / "league_matches.csv", index=False)
print(f"LaLiga matches saved: {len(league)}")