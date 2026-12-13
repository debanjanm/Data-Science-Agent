"""Run the pipeline end to end on a built-in dataset, no UI and no API key.

python -m examples.quickstart [iris|wine|breast_cancer|diabetes]
"""

import sys

from ai.modeling import detect_task_type, train_leaderboard
from etl.cleaning import apply_plan, propose_plan
from etl.loaders import BUILT_IN_TARGETS, load_builtin


def main(name: str = "iris") -> None:
    """Clean a built-in dataset, train the leaderboard and print it."""
    df, target = load_builtin(name), BUILT_IN_TARGETS[name]
    plan = propose_plan(df, target)
    print(f"{name}: {len(df)} rows, {len(plan)} cleaning step(s) proposed")
    df = apply_plan(df, plan)
    task = detect_task_type(df, target)
    result = train_leaderboard(df, target, task)
    print(f"task: {task}, ranked by {result['primary_metric']}")
    print(result["leaderboard"].round(3).to_string(index=False))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "iris")
