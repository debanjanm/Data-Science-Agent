"""IQR outlier detection, used by the cleaning plan and by the EDA/agent tools."""

import pandas as pd


def detect_outliers(df: pd.DataFrame, column: str) -> dict:
    """IQR-fence outlier counts for one numeric column."""
    series = pd.to_numeric(df[column], errors="coerce").dropna()
    if series.empty:
        return {"column": column, "error": "no numeric values"}
    q1, q3 = float(series.quantile(0.25)), float(series.quantile(0.75))
    iqr = q3 - q1
    lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    outliers = series[(series < lower) | (series > upper)]
    return {
        "column": column,
        "total_rows": int(len(series)),
        "outlier_count": int(len(outliers)),
        "outlier_pct": round(len(outliers) / len(series) * 100, 2),
        "lower_fence": round(lower, 4),
        "upper_fence": round(upper, 4),
    }
