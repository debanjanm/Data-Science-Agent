# nbs (notebooks)

Explore the data science pipeline in-process, without running the backend or the UI.
Notebooks only call into `ai/` and `etl/`; no logic lives here, so anything worth keeping
moves into a package.

```bash
pip install -r nbs/requirements.txt
jupyter lab nbs/
```

| Notebook | What it does | Needs API key |
|----------|--------------|---------------|
| `01_eda_and_cleaning.ipynb` | Profile a dataset, correlations, outliers, propose and apply a cleaning plan | No |
| `02_modeling.ipynb` | Train the AutoML leaderboard and compare it with a trivial baseline | No |
| `03_stats_tests.ipynb` | Assumption-checked hypothesis tests (two groups, many groups, correlation) | No |

All three use datasets bundled with scikit-learn, so they run offline.
Commit notebooks with outputs cleared, so diffs stay readable.
