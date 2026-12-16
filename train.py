import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score, roc_curve
from sklearn.naive_bayes import GaussianNB
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from common import DATA
from features import FEATURES, TARGET

N_CHUNKS = 6   # 6 date chunks -> 5 walk-forward rounds

# The 3 models. Each "lambda" is a recipe for a fresh, untrained model.
MODELS = {
    "Logistic Regression": lambda: make_pipeline(
        StandardScaler(), LogisticRegression(C=0.1, max_iter=1000)),
    "Naive Bayes": lambda: GaussianNB(),
    "Random Forest": lambda: RandomForestClassifier(
        n_estimators=300, max_depth=4, min_samples_leaf=20, random_state=42),
}

# Load the training data, oldest first
df = pd.read_csv(DATA / "model_data.csv", parse_dates=["utc_date"])
df = df.sort_values("utc_date").reset_index(drop=True)

# Walk-forward rounds: train on the past, test on the next chunk
dates = np.sort(df["utc_date"].unique())
chunks = np.array_split(dates, N_CHUNKS)

rounds = []
for k in range(1, N_CHUNKS):
    train = df[df["utc_date"] < chunks[k][0]]
    test = df[df["utc_date"].isin(chunks[k])]
    rounds.append((train, test))


#every round test
results = {}
for name, make_model in MODELS.items():
    all_p, all_y = [], []
    for train, test in rounds:
        model = make_model()
        model.fit(train[FEATURES], train[TARGET])
        all_p.extend(model.predict_proba(test[FEATURES])[:, 1])
        all_y.extend(test[TARGET])
    p, y = np.array(all_p), np.array(all_y)
    results[name] = {
        "auc": roc_auc_score(y, p),
        "log_loss": log_loss(y, np.clip(p, 1e-6, 1 - 1e-6), labels=[0, 1]),
        "brier": brier_score_loss(y, p),
        "p": p, "y": y,
    }

# ---------- 2. Dumb guess: everyone gets the average rate ----------
dumb_p, dumb_y = [], []
for train, test in rounds:
    dumb_p.extend([train[TARGET].mean()] * len(test))
    dumb_y.extend(test[TARGET])
dumb_ll = log_loss(dumb_y, dumb_p, labels=[0, 1])

# ---------- 3. Winner: best ROC AUC among models with honest percentages ----------
honest = [n for n in results if results[n]["log_loss"] < dumb_ll]
winner = max(honest, key=lambda n: results[n]["auc"]) if honest else \
         min(results, key=lambda n: results[n]["log_loss"])

# ---------- 4. ROC chart ----------
plt.figure(figsize=(6, 6))
for name, r in results.items():
    fpr, tpr, _ = roc_curve(r["y"], r["p"])
    plt.plot(fpr, tpr, label=f"{name} (AUC {r['auc']:.3f})")
plt.plot([0, 1], [0, 1], "k--", label="Coin flip (AUC 0.500)")
plt.xlabel("False positive rate")
plt.ylabel("True positive rate")
plt.title("2+ shots on target: ROC curves")
plt.legend(loc="lower right")
plt.tight_layout()
plt.savefig(DATA / "roc_curve.png", dpi=150)

# ---------- 5. Retrain all 3 on ALL data and save ----------
final = {name: make() .fit(df[FEATURES], df[TARGET]) for name, make in MODELS.items()}
joblib.dump({
    "models": final, "winner": winner, "features": FEATURES,
    "scores": {n: {k: float(r[k]) for k in ("auc", "log_loss", "brier")} for n, r in results.items()},
}, DATA / "model_sot2.joblib")
