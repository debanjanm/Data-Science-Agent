"""Clean a CSV from the command line, using the same rule-based plan as the Data prep page.

python -m etl data/raw.csv --target label --out artifacts/clean.csv
python -m etl data/raw.csv --target label --dry-run     # just print the proposed plan
"""

import argparse
from pathlib import Path

from etl.cleaning import apply_plan, propose_plan
from etl.loaders import load_csv


def main(argv: list[str] | None = None) -> int:
    """Parse arguments, print the cleaning plan, and write the cleaned CSV."""
    parser = argparse.ArgumentParser(prog="python -m etl", description=__doc__.split("\n")[0])
    parser.add_argument("csv", help="path to the input CSV")
    parser.add_argument("--target", required=True, help="target column (never modified)")
    parser.add_argument(
        "--out", default="artifacts/clean.csv", help="where to write the cleaned CSV"
    )
    parser.add_argument("--dry-run", action="store_true", help="print the plan and exit")
    args = parser.parse_args(argv)

    df = load_csv(args.csv)
    if args.target not in df.columns:
        parser.error(f"target '{args.target}' not in columns: {list(df.columns)}")
    plan = propose_plan(df, args.target)
    for step in plan:
        print(f"{step['action']:<16} {step['column']:<20} {step['issue']}")
    if args.dry_run:
        return 0
    cleaned = apply_plan(df, plan)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    cleaned.to_csv(out, index=False)
    print(
        f"{len(df)} -> {len(cleaned)} rows, {df.shape[1]} -> {cleaned.shape[1]} cols, wrote {out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
