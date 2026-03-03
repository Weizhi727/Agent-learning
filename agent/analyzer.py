"""
analyzer.py
-----------
Statistical analysis tools: correlation, distribution, and basic descriptive stats.
Returns structured result dicts that can be forwarded to visualizer or LLM.
"""

import pandas as pd
import numpy as np
from scipy import stats
from typing import Any


def correlation_analysis(
    df: pd.DataFrame, col_a: str, col_b: str, method: str = "pearson"
) -> dict[str, Any]:
    """
    Compute correlation between two numeric columns.

    Args:
        df: source DataFrame
        col_a: first column name
        col_b: second column name
        method: 'pearson', 'spearman', or 'kendall'

    Returns:
        dict with keys: method, col_a, col_b, coefficient, p_value, interpretation
    """
    _check_numeric(df, col_a, col_b)
    a = df[col_a].dropna()
    b = df[col_b].dropna()
    common_idx = a.index.intersection(b.index)
    a, b = a.loc[common_idx], b.loc[common_idx]

    if method == "pearson":
        coef, pval = stats.pearsonr(a, b)
    elif method == "spearman":
        coef, pval = stats.spearmanr(a, b)
    elif method == "kendall":
        coef, pval = stats.kendalltau(a, b)
    else:
        raise ValueError(f"Unknown method: {method}. Use pearson, spearman, or kendall.")

    strength = _correlation_strength(coef)
    direction = "positive" if coef > 0 else "negative"

    return {
        "type": "correlation",
        "method": method,
        "col_a": col_a,
        "col_b": col_b,
        "n": len(a),
        "coefficient": round(float(coef), 4),
        "p_value": round(float(pval), 6),
        "significant": pval < 0.05,
        "interpretation": f"{strength} {direction} correlation (r={coef:.3f}, p={pval:.4f})",
    }


def distribution_analysis(df: pd.DataFrame, col: str) -> dict[str, Any]:
    """
    Analyse distribution of a numeric column.

    Returns descriptive stats plus normality test (Shapiro-Wilk for n<=5000,
    otherwise D'Agostino).
    """
    _check_numeric(df, col)
    s = df[col].dropna()

    q1, q3 = s.quantile(0.25), s.quantile(0.75)
    iqr = q3 - q1
    fence_lo, fence_hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    outliers = s[(s < fence_lo) | (s > fence_hi)]

    # Normality test
    if len(s) <= 5000:
        stat, pval = stats.shapiro(s.sample(min(len(s), 5000), random_state=42))
        normality_test = "shapiro"
    else:
        stat, pval = stats.normaltest(s)
        normality_test = "dagostino"

    skewness = float(s.skew())
    kurtosis = float(s.kurtosis())

    return {
        "type": "distribution",
        "col": col,
        "n": int(len(s)),
        "mean": round(float(s.mean()), 4),
        "median": round(float(s.median()), 4),
        "std": round(float(s.std()), 4),
        "min": round(float(s.min()), 4),
        "max": round(float(s.max()), 4),
        "q1": round(float(q1), 4),
        "q3": round(float(q3), 4),
        "iqr": round(float(iqr), 4),
        "skewness": round(skewness, 4),
        "kurtosis": round(kurtosis, 4),
        "skew_description": _skew_label(skewness),
        "outlier_count": int(len(outliers)),
        "normality_test": normality_test,
        "normality_stat": round(float(stat), 4),
        "normality_p": round(float(pval), 6),
        "is_normal": pval > 0.05,
        "interpretation": _distribution_interpretation(skewness, kurtosis, pval, len(outliers)),
    }


def correlation_matrix(df: pd.DataFrame, method: str = "pearson") -> pd.DataFrame:
    """Return full correlation matrix for all numeric columns."""
    numeric_df = df.select_dtypes(include="number")
    return numeric_df.corr(method=method)


# ── helpers ───────────────────────────────────────────────────────────────────

def _check_numeric(df: pd.DataFrame, *cols: str) -> None:
    for col in cols:
        if col not in df.columns:
            raise ValueError(f"Column '{col}' not found. Available: {list(df.columns)}")
        if not pd.api.types.is_numeric_dtype(df[col]):
            raise ValueError(f"Column '{col}' is not numeric (dtype={df[col].dtype}).")


def _correlation_strength(r: float) -> str:
    r = abs(r)
    if r >= 0.9:
        return "very strong"
    if r >= 0.7:
        return "strong"
    if r >= 0.5:
        return "moderate"
    if r >= 0.3:
        return "weak"
    return "very weak"


def _skew_label(skew: float) -> str:
    if skew > 1:
        return "heavily right-skewed"
    if skew > 0.5:
        return "moderately right-skewed"
    if skew < -1:
        return "heavily left-skewed"
    if skew < -0.5:
        return "moderately left-skewed"
    return "approximately symmetric"


def _distribution_interpretation(skew: float, kurt: float, norm_p: float, n_outliers: int) -> str:
    parts = [_skew_label(skew)]
    if abs(kurt) > 1:
        parts.append("leptokurtic (heavy tails)" if kurt > 0 else "platykurtic (light tails)")
    if norm_p <= 0.05:
        parts.append("non-normal distribution")
    else:
        parts.append("approximately normal")
    if n_outliers > 0:
        parts.append(f"{n_outliers} outlier(s) detected (IQR method)")
    return "; ".join(parts)
