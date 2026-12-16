Datapitch

predicts the chance that an fc barcelona forward gets 2+ shots on target in his next laliga match, and explains why.

how it works

1. download barça's last 200 matches and every laliga team's results from a football stats api.
2. build 5 factors from games before each match: minutes (last 5),
3. starts (last 5), shots on target per 90 (last 10), home or away, and the opponent's goals conceded per game.
4. train and compare logistic regression, naive bayes and random forest, always training on older games and testing on newer ones.
   use the best model to predict every forward against every opponent, with the reasons behind each prediction and an ai explanation.
5. show it all on a web page.

result: logistic regression won with roc auc 0.652 (a coin flip is 0.5).

setup pip install pandas requests python-dotenv scikit-learn matplotlib joblib