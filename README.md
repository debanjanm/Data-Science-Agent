# Agentic Data Science

[![CI](https://github.com/debanjanm/Data-Science-Agent/actions/workflows/ci.yml/badge.svg)](https://github.com/debanjanm/Data-Science-Agent/actions/workflows/ci.yml)

An agentic data science workbench for tabular data, through a Streamlit
UI: upload a CSV (or pick a built-in dataset), then either run AutoML
(profiling, a trained-model leaderboard, predictions) or classical
statistics (hypothesis testing, GLM, Bayesian modeling, time series,
survival analysis) on it, with a chat copilot throughout. See
[docs/PLAN.md](docs/PLAN.md) for the full product design and roadmap — all 8
planned phases are done.

## Run it

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
scripts/run.sh            # or: cd frontend && streamlit run app.py
```

Sectioned nav: **Data** (Upload & target, Data profile, Data prep) →
**AutoML** (Train, Leaderboard, Predict) → **Statistics** (Hypothesis
testing, Statistical modeling, Bayesian modeling, Time series, Survival
analysis) → **Copilot**. AutoML and Statistics are independent problem
types sharing only the Data pages — each Statistics page has its own
example questions and column pickers, not tied to the AutoML target.
Optional AI features (Data profile's summary, Leaderboard's executive
summary, every Statistics page's plain-English explanation, Copilot)
activate if `OPENROUTER_API_KEY` is set (see `.env.example`) — everything
else works without it. Copilot is a real tool-calling agent (26 tools —
every hypothesis test, GLM, Bayesian, ARIMA, Cox, plus NL-to-SQL — guided
by 5 `ai/skills/*.md` playbooks), not just a SQL box.

## Backend API

```bash
scripts/backend.sh        # http://localhost:8000/docs
```

Upload a CSV or pick a built-in dataset, then profile, clean, train the
AutoML leaderboard, predict, or ask the Copilot (needs `OPENROUTER_API_KEY`).
Datasets live in memory, so they are lost on restart.

## Clean a CSV from the command line

```bash
python -m etl data/raw.csv --target label --out artifacts/clean.csv
```

## Code quality

CI runs `black`, `isort`, `ruff` (type hints, docstrings, complexity <= 10) and the tests;
`mypy` runs as an advisory job. Locally:

```bash
black . && isort . && ruff check . && pytest
```

## Self-check

```bash
python3 -m tests.test_modeling
python3 -m tests.test_etl_cleaning
python3 -m tests.test_sql_safety
python3 -m tests.test_stats_tests
python3 -m tests.test_glm
python3 -m tests.test_bayesian
python3 -m tests.test_timeseries
python3 -m tests.test_survival
python3 -m tests.test_agent_tools
python3 -m tests.test_skills
python3 -m tests.test_run_agent
```

Or everything at once: `pytest`.

## Layout

```
etl/        dataset loading, rule-based cleaning, outlier detection; CLI: python -m etl (imports nothing from ai/backend/frontend)
ai/         analysis and agent code: AutoML, stats tests, GLM, Bayesian, time series, survival, SQL, agent tools
  skills/   markdown playbooks the Copilot loads
backend/    FastAPI service over etl/ and ai/ (app/main.py, routes.py, store.py)
frontend/   Streamlit app (app.py, app_pages/, theme, .streamlit/)
scripts/    run.sh, backend.sh
examples/   runnable demos (python -m examples.quickstart)
nbs/        notebooks to explore ai/ and etl/ without the UI (nbs/README.md)
evals/      benchmarks (python -m evals.automl_benchmark)
tests/      one module per area; `pytest` runs all
docs/       PLAN.md (product design and roadmap)
artifacts/  generated output (git-ignored)
data/       runtime database (git-ignored)
```

## Evals

`python -m evals.automl_benchmark` trains the full model zoo on four scikit-learn datasets and compares
the best model with a trivial baseline (majority class, or predict-the-mean), averaged over 3 train/test splits
(run 2026-12-04, no network or API key needed):

| dataset | task | metric | best model (mean ± sd) | baseline |
|---|---|---|---|---|
| iris | classification | accuracy | 0.989 ± 0.016 | 0.333 |
| wine | classification | accuracy | 1.000 ± 0.000 | 0.389 |
| breast_cancer | classification | accuracy | 0.985 ± 0.004 | 0.632 |
| diabetes | regression | R² | 0.404 ± 0.050 | -0.007 |

The best model is picked on the same held-out split it is scored on, so these numbers are slightly optimistic.
They show the leaderboard works on known data; they are not a claim about unseen datasets.
