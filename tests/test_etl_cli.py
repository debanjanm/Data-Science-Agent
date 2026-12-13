import pandas as pd

from etl.__main__ import main


def test_cli_cleans_csv(tmp_path):
    src, out = tmp_path / "in.csv", tmp_path / "out.csv"
    pd.DataFrame({"a": [1.0, None, 3.0, 3.0], "label": [0, 1, 0, 0]}).to_csv(src, index=False)
    assert main([str(src), "--target", "label", "--out", str(out)]) == 0
    cleaned = pd.read_csv(out)
    assert cleaned["a"].isna().sum() == 0 and len(cleaned) == 3  # duplicate dropped, NaN imputed


def test_cli_dry_run_writes_nothing(tmp_path):
    src, out = tmp_path / "in.csv", tmp_path / "out.csv"
    pd.DataFrame({"a": [1, 2], "label": [0, 1]}).to_csv(src, index=False)
    assert main([str(src), "--target", "label", "--out", str(out), "--dry-run"]) == 0
    assert not out.exists()
