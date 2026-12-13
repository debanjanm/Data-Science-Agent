"""Groups of LLM-callable tools, each bound to one dataframe. No analysis logic lives here:
every tool is a thin wrapper around the `ai/` analysis modules.
"""

import json
from collections.abc import Callable
from typing import Any

import pandas as pd
from langchain_core.tools import tool

from ai import bayesian as bys
from ai import glm
from ai import stats_tests as sx
from ai import survival as sv
from ai import timeseries as ts
from ai.eda import (
    correlation_matrix,
    detect_outliers,
    numeric_summary,
    schema_overview,
    top_value_counts,
)


def _safe_json(fn: Callable[[], Any]) -> str:
    """Run `fn`, JSON-encode the result; on failure return a `{"error": ...}`
    string instead of raising — lets a tool-calling loop see the failure
    and retry with different arguments rather than crashing the turn.
    """
    try:
        return json.dumps(fn(), indent=2, default=str)
    except Exception as e:
        return json.dumps({"error": str(e)})


# ── eda ─────────────────────────────────────────


def eda_tools(df: pd.DataFrame) -> list:
    """Descriptive-statistics and profiling tools."""

    @tool
    def get_schema_overview() -> str:
        """Column names, dtypes, missing-value counts, and cardinality for the current dataset."""
        return _safe_json(lambda: schema_overview(df).to_dict("records"))

    @tool
    def get_numeric_summary() -> str:
        """Descriptive statistics (count, mean, std, min, max, quartiles) for every numeric column."""
        return _safe_json(
            lambda: numeric_summary(df)
            .reset_index()
            .rename(columns={"index": "column"})
            .to_dict("records")
        )

    @tool
    def get_correlation_matrix() -> str:
        """Pearson correlation matrix between all numeric columns."""
        return _safe_json(lambda: correlation_matrix(df).round(3).to_dict())

    @tool
    def detect_column_outliers(column: str) -> str:
        """Detect outliers in a numeric column using the IQR method. Returns outlier count/pct and fences."""
        return _safe_json(lambda: detect_outliers(df, column))

    @tool
    def get_top_value_counts(column: str, limit: int = 10) -> str:
        """Most frequent values in a column (any dtype) and their counts."""
        return _safe_json(lambda: top_value_counts(df, column, limit).to_dict())

    return [
        get_schema_overview,
        get_numeric_summary,
        get_correlation_matrix,
        detect_column_outliers,
        get_top_value_counts,
    ]


# ── hypothesis ─────────────────────────────────────────


def hypothesis_tools(df: pd.DataFrame) -> list:
    """Hypothesis-test tools."""

    @tool
    def compare_two_groups(numeric_column: str, group_column: str) -> str:
        """Compare a numeric column across exactly 2 groups. Auto-picks Welch's t-test
        (both groups roughly normal) or Mann-Whitney U otherwise, and reports the result
        with an effect size and the assumption checks that decided which test ran.
        """
        return _safe_json(lambda: sx.compare_two_groups(df[numeric_column], df[group_column]))

    @tool
    def compare_many_groups(numeric_column: str, group_column: str) -> str:
        """Compare a numeric column across 3+ groups. Auto-picks one-way ANOVA (assumptions
        hold) or Kruskal-Wallis otherwise.
        """
        return _safe_json(lambda: sx.compare_many_groups(df[numeric_column], df[group_column]))

    @tool
    def compare_paired_samples(column_a: str, column_b: str) -> str:
        """Compare two numeric columns measured on the same subjects (e.g. before/after).
        Auto-picks a paired t-test or Wilcoxon signed-rank.
        """
        return _safe_json(lambda: sx.compare_paired(df[column_a], df[column_b]))

    @tool
    def test_correlation(column_a: str, column_b: str) -> str:
        """Test correlation between two numeric columns. Auto-picks Pearson (both roughly
        normal) or Spearman otherwise.
        """
        return _safe_json(lambda: sx.test_correlation(df[column_a], df[column_b]))

    @tool
    def test_categorical_association(column_a: str, column_b: str) -> str:
        """Test association between two categorical columns via a contingency table.
        Auto-picks chi-square independence, or Fisher's exact for small 2x2 tables.
        """
        return _safe_json(lambda: sx.test_categorical_association(df[column_a], df[column_b]))

    @tool
    def one_sample_test(column: str, hypothesized_value: float) -> str:
        """Test whether a numeric column's mean equals a hypothesized value. Auto-picks a
        one-sample t-test or Wilcoxon signed-rank.
        """
        return _safe_json(lambda: sx.one_sample_test(df[column], hypothesized_value))

    @tool
    def one_sample_proportion_test(count: int, nobs: int, hypothesized_value: float) -> str:
        """Z-test for whether an observed proportion (count out of nobs) equals a
        hypothesized value — e.g. is a conversion rate different from 5%.
        """
        return _safe_json(lambda: sx.one_sample_proportion_ztest(count, nobs, hypothesized_value))

    @tool
    def two_sample_proportion_test(count_a: int, nobs_a: int, count_b: int, nobs_b: int) -> str:
        """Z-test comparing two observed proportions — the core A/B test for a conversion-rate
        metric (e.g. control vs. treatment sign-up rate).
        """
        return _safe_json(lambda: sx.two_sample_proportion_ztest(count_a, nobs_a, count_b, nobs_b))

    return [
        compare_two_groups,
        compare_many_groups,
        compare_paired_samples,
        test_correlation,
        test_categorical_association,
        one_sample_test,
        one_sample_proportion_test,
        two_sample_proportion_test,
    ]


# ── glm ─────────────────────────────────────────


def glm_tools(df: pd.DataFrame) -> list:
    """GLM tools."""

    @tool
    def suggest_glm_family(target_column: str) -> str:
        """Suggest a GLM family (gaussian/binomial/poisson/gamma/tweedie) from the target
        column's shape, with the reason for the suggestion.
        """
        family, reason = glm.detect_family(df[target_column])
        return json.dumps({"family": family, "reason": reason})

    @tool
    def fit_glm_model(target_column: str, predictor_columns: list[str], family: str) -> str:
        """Fit a GLM (target ~ predictors) with the given family and return coefficients
        (estimate, std err, p-value, CI), fit statistics (AIC/BIC/deviance/pseudo-R²), and —
        for a poisson fit — an overdispersion check suggesting a negative-binomial upgrade.
        Call suggest_glm_family first if unsure which family to use.
        """

        def _run() -> dict:
            fit_result = glm.fit_glm(df, target_column, predictor_columns, family)
            summary = glm.summarize(fit_result, family)
            if family == "poisson":
                summary["overdispersion"] = glm.check_overdispersion(fit_result)
            return summary

        return _safe_json(_run)

    return [suggest_glm_family, fit_glm_model]


# ── bayesian ─────────────────────────────────────────


def bayesian_tools(df: pd.DataFrame) -> list:
    """Bayesian modeling tools."""

    @tool
    def suggest_bayesian_family(target_column: str) -> str:
        """Suggest a Bayesian model family (linear/logistic/poisson) from the target
        column's shape, with the reason for the suggestion.
        """
        family, reason = bys.suggest_family(df[target_column])
        return json.dumps({"family": family, "reason": reason})

    @tool
    def fit_bayesian_model(target_column: str, predictor_columns: list[str], family: str) -> str:
        """Fit a Bayesian model (target ~ predictors) via MCMC and return posterior
        coefficient summaries (mean, sd, 94% HDI) and convergence diagnostics (r-hat, ESS).
        Slower than fit_glm_model (several seconds) — prefer GLM unless a full posterior
        distribution is actually needed. Call suggest_bayesian_family first if unsure.
        """

        def _run() -> dict:
            idata = bys.fit_bayesian(df, target_column, predictor_columns, family)
            return bys.summarize(idata)

        return _safe_json(_run)

    return [suggest_bayesian_family, fit_bayesian_model]


# ── timeseries ─────────────────────────────────────────


def timeseries_tools(df: pd.DataFrame) -> list:
    """Time-series tools."""

    @tool
    def check_series_stationarity(column: str) -> str:
        """Run ADF and KPSS stationarity tests on a numeric column (treated as an
        ordered series by row order). Reports "stationary"/"non-stationary"/"inconclusive".
        """
        return _safe_json(lambda: ts.check_stationarity(df[column]))

    @tool
    def suggest_arima_differencing_order(column: str) -> str:
        """Suggest the ARIMA differencing order (d) needed to reach stationarity, with the
        stationarity check at each differencing step.
        """

        def _run() -> dict:
            d, checks = ts.suggest_differencing_order(df[column])
            return {"suggested_d": d, "checks": checks}

        return _safe_json(_run)

    @tool
    def decompose_series(column: str, period: int) -> str:
        """Decompose a numeric column into trend/seasonal/residual components (additive
        model). `period` is the seasonal cycle length (e.g. 12 for monthly data with yearly
        seasonality).
        """
        return _safe_json(
            lambda: ts.decompose(df[column], period)
            .reset_index(drop=True)
            .tail(20)
            .to_dict("records")
        )

    @tool
    def compute_autocorrelation(column: str, nlags: int = 24) -> str:
        """ACF and PACF values for a numeric column, up to `nlags` lags — used to pick
        ARIMA's p/q orders (PACF cutoff suggests p, ACF cutoff suggests q).
        """
        return _safe_json(lambda: ts.autocorrelation(df[column], nlags).to_dict("records"))

    @tool
    def test_series_whiteness(column: str, lags: int = 10) -> str:
        """Ljung-Box test: is there significant autocorrelation left in this column
        (raw series or model residuals), or does it look like white noise.
        """
        return _safe_json(lambda: ts.whiteness_test(df[column], lags))

    @tool
    def fit_arima_model(column: str, p: int, d: int, q: int, forecast_steps: int = 12) -> str:
        """Fit ARIMA(p,d,q) to a numeric column and return coefficients, fit stats
        (AIC/BIC), a residual whiteness check, and a forecast with 95% CIs. Call
        check_series_stationarity/suggest_arima_differencing_order and
        compute_autocorrelation first to pick sensible p/d/q.
        """
        return _safe_json(lambda: ts.fit_arima(df[column], (p, d, q), forecast_steps))

    return [
        check_series_stationarity,
        suggest_arima_differencing_order,
        decompose_series,
        compute_autocorrelation,
        test_series_whiteness,
        fit_arima_model,
    ]


# ── survival ─────────────────────────────────────────


def survival_tools(df: pd.DataFrame) -> list:
    """Survival-analysis tools."""

    @tool
    def compute_kaplan_meier(duration_column: str, event_column: str) -> str:
        """Kaplan-Meier survival curve for the whole dataset: median survival time, event
        count, and the survival function over time.
        """
        return _safe_json(lambda: sv.kaplan_meier(df[duration_column], df[event_column]))

    @tool
    def compare_survival_groups(duration_column: str, event_column: str, group_column: str) -> str:
        """Compare survival between exactly 2 groups: a Kaplan-Meier curve per group plus
        the log-rank test for whether their survival genuinely differs.
        """
        return _safe_json(
            lambda: sv.compare_groups(df, duration_column, event_column, group_column)
        )

    @tool
    def fit_cox_model(duration_column: str, event_column: str, covariate_columns: list[str]) -> str:
        """Fit a Cox proportional hazards model: hazard ratios with real inference
        (p-values, CIs) for each covariate, plus the concordance index (model discrimination,
        0.5 = chance, 1.0 = perfect).
        """
        return _safe_json(lambda: sv.fit_cox(df, duration_column, event_column, covariate_columns))

    return [compute_kaplan_meier, compare_survival_groups, fit_cox_model]
