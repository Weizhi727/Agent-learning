"""
visualizer.py
-------------
Chart generation tools. Each function saves a PNG to the outputs/ directory
and returns the file path so the agent can reference it.
"""

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")  # non-interactive backend
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
from typing import Optional, Any

OUTPUT_DIR = Path(__file__).parent.parent / "outputs"
OUTPUT_DIR.mkdir(exist_ok=True)

sns.set_theme(style="whitegrid", palette="muted")


def scatter_plot(
    df: pd.DataFrame,
    col_a: str,
    col_b: str,
    factory: str = "",
    corr_result: Optional[dict[str, Any]] = None,
    output_name: Optional[str] = None,
) -> str:
    """
    Scatter plot of col_a vs col_b with optional regression line.
    Returns output file path.
    """
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.scatter(df[col_a], df[col_b], alpha=0.5, s=20, label="Data")

    # Regression line
    valid = df[[col_a, col_b]].dropna()
    if len(valid) > 1:
        m, b = np.polyfit(valid[col_a], valid[col_b], 1)
        x_line = np.linspace(valid[col_a].min(), valid[col_a].max(), 200)
        ax.plot(x_line, m * x_line + b, color="crimson", lw=1.5, label="Trend line")

    title = f"{factory + ' · ' if factory else ''}{col_a} vs {col_b}"
    if corr_result:
        title += f"\n{corr_result['interpretation']}"
    ax.set_title(title, fontsize=11)
    ax.set_xlabel(col_a)
    ax.set_ylabel(col_b)
    ax.legend()

    out_path = _save(fig, output_name or f"scatter_{col_a}_vs_{col_b}_{factory}")
    return out_path


def histogram(
    df: pd.DataFrame,
    col: str,
    factory: str = "",
    dist_result: Optional[dict[str, Any]] = None,
    bins: int = 30,
    output_name: Optional[str] = None,
) -> str:
    """
    Histogram + KDE of a single column.
    Returns output file path.
    """
    fig, ax = plt.subplots(figsize=(8, 5))
    s = df[col].dropna()
    ax.hist(s, bins=bins, density=True, alpha=0.6, color="steelblue", label="Histogram")

    # KDE
    try:
        from scipy.stats import gaussian_kde
        kde = gaussian_kde(s)
        x = np.linspace(s.min(), s.max(), 300)
        ax.plot(x, kde(x), color="crimson", lw=2, label="KDE")
    except Exception:
        pass

    title = f"{factory + ' · ' if factory else ''}Distribution of {col}"
    if dist_result:
        title += f"\n{dist_result['interpretation']}"
    ax.set_title(title, fontsize=11)
    ax.set_xlabel(col)
    ax.set_ylabel("Density")
    ax.legend()

    out_path = _save(fig, output_name or f"hist_{col}_{factory}")
    return out_path


def boxplot(
    df: pd.DataFrame,
    col: str,
    group_col: Optional[str] = None,
    factory: str = "",
    output_name: Optional[str] = None,
) -> str:
    """
    Box plot. Optional grouping by a categorical column.
    Returns output file path.
    """
    fig, ax = plt.subplots(figsize=(8, 5))
    if group_col and group_col in df.columns:
        groups = [df[df[group_col] == g][col].dropna() for g in df[group_col].unique()]
        labels = list(df[group_col].unique())
        ax.boxplot(groups, labels=labels)
        ax.set_xlabel(group_col)
    else:
        ax.boxplot(df[col].dropna())
        ax.set_xticklabels([col])

    title = f"{factory + ' · ' if factory else ''}Boxplot of {col}"
    ax.set_title(title, fontsize=11)
    ax.set_ylabel(col)

    out_path = _save(fig, output_name or f"box_{col}_{factory}")
    return out_path


def correlation_heatmap(
    df: pd.DataFrame,
    factory: str = "",
    method: str = "pearson",
    output_name: Optional[str] = None,
) -> str:
    """
    Heatmap of correlation matrix for all numeric columns.
    Returns output file path.
    """
    numeric_df = df.select_dtypes(include="number")
    corr = numeric_df.corr(method=method)

    fig, ax = plt.subplots(figsize=(max(6, len(corr) * 0.8), max(5, len(corr) * 0.7)))
    sns.heatmap(
        corr,
        annot=True,
        fmt=".2f",
        cmap="coolwarm",
        center=0,
        square=True,
        ax=ax,
        linewidths=0.5,
    )
    ax.set_title(f"{factory + ' · ' if factory else ''}Correlation Heatmap ({method})", fontsize=12)

    out_path = _save(fig, output_name or f"heatmap_{factory}_{method}")
    return out_path


def time_series(
    df: pd.DataFrame,
    time_col: str,
    value_cols: list[str],
    factory: str = "",
    output_name: Optional[str] = None,
) -> str:
    """
    Line chart for time-series data.
    Returns output file path.
    """
    fig, ax = plt.subplots(figsize=(12, 5))
    df_sorted = df.sort_values(time_col)
    for col in value_cols:
        ax.plot(df_sorted[time_col], df_sorted[col], label=col, lw=1.5)

    ax.set_title(f"{factory + ' · ' if factory else ''}Time Series", fontsize=11)
    ax.set_xlabel(time_col)
    ax.legend()
    plt.xticks(rotation=30)

    out_path = _save(fig, output_name or f"ts_{factory}_{'_'.join(value_cols)}")
    return out_path


# ── helpers ───────────────────────────────────────────────────────────────────

def _save(fig: plt.Figure, name: str) -> str:
    # Sanitise name
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in name)
    path = OUTPUT_DIR / f"{safe}.png"
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return str(path)
