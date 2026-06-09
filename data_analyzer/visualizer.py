"""Chart generation using matplotlib and seaborn."""

import base64
import io
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import seaborn as sns  # noqa: E402
from pandas import DataFrame  # noqa: E402

from data_analyzer.analyzer import AnalysisResult

FIGSIZE = (8, 5)
DPI = 100


def set_style():
    sns.set_theme(style="whitegrid", palette="muted")
    plt.rcParams["figure.dpi"] = DPI
    plt.rcParams["savefig.dpi"] = DPI
    plt.rcParams["savefig.bbox"] = "tight"
    # Use CJK-capable font for Chinese characters
    plt.rcParams["font.sans-serif"] = ["STHeiti", "Heiti TC", "PingFang HK", "Songti SC", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False


def _fig_to_base64(fig: plt.Figure) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("utf-8")


def histogram(series, col_name: str) -> str:
    clean = series.dropna()
    fig, ax = plt.subplots(figsize=FIGSIZE)
    ax.hist(clean, bins=min(50, max(10, len(clean) // 20)), color="#4C72B0", edgecolor="white", alpha=0.85)
    ax.axvline(clean.mean(), color="#C44E52", linestyle="--", linewidth=1.5, label=f"Mean: {clean.mean():.2f}")
    ax.axvline(clean.median(), color="#55A868", linestyle="--", linewidth=1.5, label=f"Median: {clean.median():.2f}")
    ax.set_title(f"Distribution of {col_name}", fontsize=13, fontweight="bold")
    ax.set_xlabel(col_name)
    ax.set_ylabel("Frequency")
    ax.legend()
    return _fig_to_base64(fig)


def box_plot(series, col_name: str) -> str:
    clean = series.dropna()
    fig, ax = plt.subplots(figsize=(FIGSIZE[0] * 0.5, FIGSIZE[1]))
    bp = ax.boxplot(clean, vert=True, patch_artist=True, widths=0.4)
    bp["boxes"][0].set_facecolor("#4C72B0")
    bp["boxes"][0].set_alpha(0.7)
    ax.set_title(f"Box Plot of {col_name}", fontsize=13, fontweight="bold")
    ax.set_ylabel(col_name)
    ax.set_xticklabels([])
    return _fig_to_base64(fig)


def bar_chart(series, col_name: str) -> str:
    counts = series.astype(str).value_counts().head(15)
    fig, ax = plt.subplots(figsize=FIGSIZE)
    colors = sns.color_palette("muted", len(counts))
    bars = ax.barh(range(len(counts)), counts.values, color=colors)
    ax.set_yticks(range(len(counts)))
    ax.set_yticklabels(counts.index)
    ax.invert_yaxis()
    ax.set_title(f"Top Values of {col_name}", fontsize=13, fontweight="bold")
    ax.set_xlabel("Count")
    for bar, val in zip(bars, counts.values):
        ax.text(bar.get_width() + max(counts.values) * 0.01, bar.get_y() + bar.get_height() / 2,
                str(val), va="center", fontsize=8)
    return _fig_to_base64(fig)


def correlation_heatmap(corr_df: DataFrame) -> str:
    mask = np.triu(np.ones_like(corr_df, dtype=bool), k=1)
    fig, ax = plt.subplots(figsize=(max(6, len(corr_df) * 1.1), max(5, len(corr_df) * 0.9)))
    sns.heatmap(corr_df, mask=mask, annot=True, fmt=".2f", cmap="RdBu_r",
                center=0, vmin=-1, vmax=1, square=True,
                linewidths=0.5, cbar_kws={"shrink": 0.8}, ax=ax)
    ax.set_title("Correlation Matrix", fontsize=14, fontweight="bold")
    return _fig_to_base64(fig)


def scatter_plot(df: DataFrame, col_x: str, col_y: str, corr_val: float) -> str:
    fig, ax = plt.subplots(figsize=FIGSIZE)
    ax.scatter(df[col_x], df[col_y], alpha=0.5, s=20, color="#4C72B0")
    ax.set_xlabel(col_x)
    ax.set_ylabel(col_y)
    ax.set_title(f"{col_x} vs {col_y} (r = {corr_val:.3f})", fontsize=13, fontweight="bold")
    return _fig_to_base64(fig)


def generate_all_charts(
    df: DataFrame,
    result: AnalysisResult,
    embed: bool = True,
) -> dict[str, str]:
    set_style()
    charts: dict[str, str] = {}

    for col in result.columns:
        if col.dtype == "numeric":
            series = pd.to_numeric(df[col.name], errors="coerce")
            charts[f"hist_{col.name}"] = histogram(series, col.name)
            charts[f"box_{col.name}"] = box_plot(series, col.name)
        elif col.dtype == "categorical":
            charts[f"bar_{col.name}"] = bar_chart(df[col.name], col.name)

    if result.correlation_matrix is not None and len(result.correlation_matrix) >= 2:
        charts["corr_heatmap"] = correlation_heatmap(result.correlation_matrix)

        # Top 3 correlated pairs
        corr = result.correlation_matrix.copy()
        np.fill_diagonal(corr.values, np.nan)
        pairs = []
        for i in range(len(corr.columns)):
            for j in range(i + 1, len(corr.columns)):
                val = corr.iloc[i, j]
                if not np.isnan(val):
                    pairs.append((corr.columns[i], corr.columns[j], val))
        pairs.sort(key=lambda x: abs(x[2]), reverse=True)

        for col_x, col_y, val in pairs[:3]:
            if abs(val) > 0.15:
                charts[f"scatter_{col_x}_{col_y}"] = scatter_plot(df, col_x, col_y, val)

    return charts


import pandas as pd  # noqa: E402
