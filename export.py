import json
import os

import joblib
import pandas as pd
import requests

from common import DATA, LALIGA
from features import FEATURES, LEAGUE_AVG_CONCEDED, add_player_features, load_players, team_games_table

from dotenv import load_dotenv
load_dotenv()

NEXT_OPPONENT = "Málaga"
NEXT_HOME = 0
OUT = ["Lamine Yamal"]       #injured/suspended
 
saved = joblib.load(DATA / "model_sot2.joblib")
model = saved["models"][saved["winner"]]
lr = saved["models"]["Logistic Regression"]

players = load_players()
barca_id = players["team_id"].iloc[0]

recent_ids = players.drop_duplicates("match_id").nlargest(10, "utc_date")["match_id"]
current_ids = players.loc[players["match_id"].isin(recent_ids), "player_id"].unique()
hist = players[players["player_id"].isin(current_ids)]

nxt = hist.groupby("player_id").tail(1).copy()
nxt["match_id"] = "NEXT"
nxt["utc_date"] = hist["utc_date"].max() + pd.Timedelta(days=30)
nxt[["minutes_played", "started", "sot", "shots"]] = 0
both = pd.concat([hist, nxt]).sort_values(["utc_date", "player_id"]).reset_index(drop=True)
both = add_player_features(both)
form = both[both["match_id"] == "NEXT"].set_index("player_id")
form = form[~form["player_name"].isin(OUT)]                 

PLAYER_FACTORS = [f for f in FEATURES if f not in ("is_home", "opp_conceded_last10")]

# ================= PART 2: opponents + explanation helpers =================
games = team_games_table().sort_values("utc_date")
last10 = games.groupby("team_id").tail(10)
opps = last10.groupby("team_id").agg(name=("team_name", "last"),
                                     n=("conceded", "size"),
                                     conceded=("conceded", "mean"))
opps.loc[opps["n"] < 3, "conceded"] = LEAGUE_AVG_CONCEDED
opps = opps.drop(index=barca_id, errors="ignore").sort_values("name")

LABELS = {
    "mins_last5": "Minutes (last 5)",
    "starts_last5": "Starts (last 5)",
    "sot_p90_last10": "Shots on target per 90 (last 10)",
    "is_home": "Home / away",
    "opp_conceded_last10": "Opponent's defense",
}


def why(x):
    """How much each factor pushed the chance up (+) or down (-)."""
    scaler, weights = lr[0], lr[-1].coef_[0]
    z = (x - scaler.mean_) / scaler.scale_
    parts = [{"label": LABELS[f], "feature": f, "value": round(float(v), 2), "push": round(float(w * s), 3)}
             for f, v, w, s in zip(FEATURES, x, weights, z)]
    return sorted(parts, key=lambda p: abs(p["push"]), reverse=True)


def template(name, prob, parts):
    up = [p["label"].lower() for p in parts if p["push"] > 0.05][:2]
    down = [p["label"].lower() for p in parts if p["push"] < -0.05][:1]
    text = f"{name} has a {prob:.0%} chance of 2+ shots on target."
    if up:
        text += " Pushing it up: " + " and ".join(up) + "."
    if down:
        text += " Holding it back: " + down[0] + "."
    return text


def ask_llm(name, prob, parts, opp_name, home):
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        return None
    facts = "\n".join(f"- {p['label']}: {p['value']} (pushes {'up' if p['push'] > 0 else 'down'}, "
                      f"strength {abs(p['push'])})" for p in parts)
    prompt = (f"A model estimates {name} (FC Barcelona forward) has a {prob:.0%} chance of 2+ shots "
              f"on target {'at home vs' if home else 'away at'} {opp_name}.\nFactors:\n{facts}\n\n"
              "In 2 short sentences for a football fan, explain why the model gave this number. "
              "Use only these facts. No betting advice.")
    try:
        r = requests.post("https://api.anthropic.com/v1/messages",
                          headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                                   "content-type": "application/json"},
                          json={"model": "claude-haiku-5-5", "max_tokens": 1000,
                                "messages": [{"role": "user", "content": prompt}]},
                          timeout=20)
        r.raise_for_status()
        data = r.json()
        for block in data["content"]:
            if block["type"] == "text":
                return block["text"].strip()
        print("  No text block in response:", data)
        return None
    except Exception as e:
        print("  LLM failed, using template:", e)
        return None

# every prediction -> predictions.json 
next_opp = opps[opps["name"].str.contains(NEXT_OPPONENT, case=False)].index[0]

predictions = {}
for opp_id, opp in opps.iterrows():
    for home in (1, 0):
        rows = []
        for pid, f in form.iterrows():
            factors = {**f[PLAYER_FACTORS], "is_home": home, "opp_conceded_last10": opp["conceded"]}
            x = pd.Series(factors)[FEATURES].astype(float).to_numpy()
            prob = float(model.predict_proba(pd.DataFrame([x], columns=FEATURES))[0, 1])
            parts = why(x)

            text, source = None, "template"
            if opp_id == next_opp and home == NEXT_HOME:          # LLM only for the real next match
                text = ask_llm(f["player_name"], prob, parts, opp["name"], home)
                source = "AI" if text else "template"
            if not text:
                text = template(f["player_name"], prob, parts)

            rows.append({"player_id": str(pid), "prob": round(prob, 4), "fair_odds": round(1 / prob, 2),
                         "factors": parts, "explanation": text, "source": source})
        predictions[f"{opp_id}|{home}"] = sorted(rows, key=lambda r: r["prob"], reverse=True)

# Recent form table for each player (last 5 games, any competition)
matches = pd.read_csv(DATA / "matches.csv")
player_info = []
for pid, f in form.iterrows():
    last5 = hist[hist["player_id"] == pid].tail(5).merge(
        matches[["id", "home_team.id", "home_team.name", "away_team.name"]], left_on="match_id", right_on="id")
    recent = [{"date": g["utc_date"].strftime("%d %b"),
               "match": ("vs " + g["away_team.name"]) if g["home_team.id"] == barca_id else ("at " + g["home_team.name"]),
               "comp": "LaLiga" if g["competition_id"] == LALIGA else "Other",
               "minutes": int(g["minutes_played"]), "sot": int(g["sot"]), "started": bool(g["started"])}
              for _, g in last5.iloc[::-1].iterrows()]
    player_info.append({"id": str(pid), "name": f["player_name"],
                        "games": int((players["player_id"] == pid).sum()), "recent": recent})

output = {
    "next": {"opponent": str(next_opp), "home": NEXT_HOME},
    "data_through": players["utc_date"].max().strftime("%d %b %Y"),
    "model": {"winner": saved["winner"], "scores": saved["scores"]},
    "opponents": [{"id": str(i), "name": o["name"], "conceded": round(float(o["conceded"]), 2)}
                  for i, o in opps.iterrows()],
    "players": player_info,
    "predictions": predictions,
}
with open(DATA / "predictions.json", "w") as fh:
    json.dump(output, fh, indent=1)
print(f"Saved predictions.json: {len(opps)} opponents x 2 venues x {len(form)} forwards")