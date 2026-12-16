import pandas as pd
from common import DATA

TARGET = "sot2"   #2+ shots on taret in the match

#FACTORS
FEATURES = [
    "mins_last5",              #avg min last 5 games
    "starts_last5",            #starts in last 5 games
    "sot_p90_last10",          #shots on target per 90, last 10 gamse
    "is_home",                 #1 is home else 0 is away
    "opp_conceded_last10",     #the other teams goals conceded per game, last 10
]


LEAGUE_AVG_CONCEDED = 1.3 

def load_players():
    players = pd.read_csv(DATA / "player_stats.csv").rename(columns={
        "shooting.total_shots": "shots",
        "shooting.shots_on_target": "sot",
    })

    players["shots"] = players["shots"].fillna(0)        #missing numbers means 0
    players["sot"] = players["sot"].fillna(0)            #misssing numbers means 0
    players["started"] = players["started"].astype(int)  #started into 1 or 0 


    matches = pd.read_csv(DATA / "matches.csv")
    info = matches[["id", "utc_date", "competition_id"]].rename(columns={"id": "match_id"})
    players = players.merge(info, on="match_id", how = "left")
    players["utc_date"] = pd.to_datetime(players["utc_date"])
    players = players.dropna(subset=["utc_date"])
    return players.sort_values(["utc_date", "player_id"]).reset_index(drop=True)


def add_player_features(players):
    """
    Adds the ployers factors, than shifts the games before each row's match
    """

    g = players.groupby("player_id")

    def last(col, n):
        return g[col].transform(lambda s: s.shift(1).rolling(n, min_periods= 1).sum())
    players["mins_last5"] = g["minutes_played"].transform(
        lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    players["starts_last5"] = last("started",5)
    players["sot_p90_last10"] = last("sot", 10) / last("minutes_played", 10) * 90

    return players


def team_games_table():
    """
    one row per team per laliga match, with that team;s average goal
    conceded over it previous 10 games (before that match)
    """

    league = pd.read_csv(DATA / "league_matches.csv")
    home = league[["id", "utc_date", "home_team.id", "home_team.name", "score.away"]]
    away = league[["id", "utc_date", "away_team.id", "away_team.name", "score.home"]]
    cols = ["match_id", "utc_date", "team_id", "team_name", "conceded"]
    games = pd.concat([home.set_axis(cols, axis=1), away.set_axis(cols, axis = 1)])
    games["utc_date"] = pd.to_datetime(games["utc_date"])
    games = games.sort_values("utc_date")
    games["conceded_last10"] = games.groupby("team_id")["conceded"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    return games


def add_opponent_features(players):
    """Adds is_home and opp_conceded_last10 for each Barça match."""
    matches = pd.read_csv(DATA / "matches.csv")
    barca_id = players["team_id"].iloc[0]

    m = matches[["id", "home_team.id", "away_team.id"]].rename(columns={"id": "match_id"})
    m["is_home"] = (m["home_team.id"] == barca_id).astype(int)
    m["opp_id"] = m["away_team.id"].where(m["is_home"] == 1, m["home_team.id"])

    games = team_games_table()[["match_id", "team_id", "conceded_last10"]]
    m = m.merge(games.rename(columns={"team_id": "opp_id", "conceded_last10": "opp_conceded_last10"}),
                on=["match_id", "opp_id"], how="left")

    players = players.merge(m[["match_id", "is_home", "opp_conceded_last10"]], on="match_id", how="left")
    players["opp_conceded_last10"] = players["opp_conceded_last10"].fillna(LEAGUE_AVG_CONCEDED)
    return players
