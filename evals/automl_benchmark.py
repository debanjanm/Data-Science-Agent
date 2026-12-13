"""AutoML benchmark: does the leaderboard beat a trivial baseline on known datasets?

    python -m evals.automl_benchmark            # iris, wine, breast_cancer, diabetes
    python -m evals.automl_benchmark --seeds 5  # repeat over 5 train/test splits

For each dataset it trains the whole model zoo (the same `train_leaderboard` the UI uses),
and compares the best model's held-out score with a majority-class (classification) or
mean-prediction (regression) baseline. Scores are averaged over seeds. No network, no API key
(datasets ship with scikit-learn). Output: a table plus artifacts/automl_benchmark.json.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.model_selection import train_test_split

from ai.modeling import detect_task_type, train_leaderboard
from etl.loaders import BUILT_IN_TARGETS, load_builtin

DATASETS = ("iris", "wine", "breast_cancer", "diabetes")
ROOT = Path(__file__).resolve().parent.parent


def baseline(df: pd.DataFrame, target: str, task_type: str, seed: int) -> float:
    """Held-out score of a trivial model (majority class or mean)."""
    X, y = df.drop(columns=[target]), df[target]
    stratify = y if task_type == "classification" else None
    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.2, random_state=seed, stratify=stratify
    )
    model = (
        DummyClassifier(strategy="most_frequent")
        if task_type == "classification"
        else DummyRegressor()
    )
    return float(
        model.fit(X_tr, y_tr).score(X_te, y_te)
    )  # accuracy or r2, same as the leaderboard's primary metric


def run(datasets: tuple[str, ...] = DATASETS, seeds: int = 3) -> list[dict]:
    """Benchmark the leaderboard against the baseline over several seeds."""
    rows = []
    for name in datasets:
        df, target = load_builtin(name), BUILT_IN_TARGETS[name]
        task = detect_task_type(df, target)
        best, base, winners = [], [], []
        for seed in range(seeds):
            res = train_leaderboard(df, target, task, random_state=seed)
            top = res["leaderboard"].iloc[0]
            best.append(float(top[res["primary_metric"]]))
            winners.append(top["model"])
            base.append(baseline(df, target, task, seed))
        rows.append(
            {
                "dataset": name,
                "task": task,
                "rows": len(df),
                "metric": res["primary_metric"],
                "best_mean": round(float(np.mean(best)), 4),
                "best_std": round(float(np.std(best)), 4),
                "baseline_mean": round(float(np.mean(base)), 4),
                "most_common_winner": max(set(winners), key=winners.count),
                "seeds": seeds,
            }
        )
    return rows


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--datasets", nargs="+", default=list(DATASETS))
    a = ap.parse_args()
    rows = run(a.datasets, a.seeds)
    print(f"{'dataset':<14}{'task':<16}{'metric':<9}{'best (mean±sd)':<18}{'baseline':>9}  winner")
    for r in rows:
        print(
            f"{r['dataset']:<14}{r['task']:<16}{r['metric']:<9}{r['best_mean']:.3f} ± {r['best_std']:.3f}   "
            f"{r['baseline_mean']:>8.3f}  {r['most_common_winner']}"
        )
    out = ROOT / "artifacts" / "automl_benchmark.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(rows, indent=2))
    print(f"\nresults: {out}")


if __name__ == "__main__":
    main()
