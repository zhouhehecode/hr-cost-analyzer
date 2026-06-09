"""Statistics computation engine."""

from dataclasses import dataclass, field
from typing import List, Optional, Tuple

import numpy as np
import pandas as pd


@dataclass
class ColumnStats:
    name: str
    dtype: str
    count: int
    missing: int
    missing_pct: float
    unique: int
    mean: Optional[float] = None
    median: Optional[float] = None
    std: Optional[float] = None
    min: Optional[float] = None
    max: Optional[float] = None
    q25: Optional[float] = None
    q75: Optional[float] = None
    skewness: Optional[float] = None
    kurtosis: Optional[float] = None
    top_values: Optional[List[Tuple[str, int]]] = None


@dataclass
class AnalysisResult:
    filename: str
    num_rows: int
    num_columns: int
    columns: List[ColumnStats]
    correlation_matrix: Optional[pd.DataFrame] = None
    summary_text: str = ""


def classify_column(series: pd.Series, max_categories: int) -> str:
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"
    if pd.api.types.is_bool_dtype(series):
        return "categorical"
    if pd.api.types.is_numeric_dtype(series):
        if series.nunique() <= max_categories:
            return "categorical"
        return "numeric"
    # object or other types
    if series.nunique() <= max_categories:
        return "categorical"
    # try numeric conversion
    converted = pd.to_numeric(series, errors="coerce")
    if converted.notna().sum() / len(series) >= 0.8:
        return "numeric"
    return "text"


def compute_numeric_stats(series: pd.Series) -> dict:
    clean = series.dropna()
    if len(clean) == 0:
        return {}
    return {
        "mean": float(clean.mean()),
        "median": float(clean.median()),
        "std": float(clean.std()),
        "min": float(clean.min()),
        "max": float(clean.max()),
        "q25": float(clean.quantile(0.25)),
        "q75": float(clean.quantile(0.75)),
        "skewness": float(clean.skew()),
        "kurtosis": float(clean.kurtosis()),
    }


def compute_categorical_stats(series: pd.Series) -> dict:
    value_counts = series.dropna().value_counts().head(10)
    top_values = [(str(k), int(v)) for k, v in value_counts.items()]
    return {"top_values": top_values}


def compute_correlation(df: pd.DataFrame) -> Optional[pd.DataFrame]:
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    if len(numeric_cols) < 2:
        return None
    return df[numeric_cols].corr()


def generate_summary(result: "AnalysisResult") -> str:
    num_cols = sum(1 for c in result.columns if c.dtype == "numeric")
    cat_cols = sum(1 for c in result.columns if c.dtype == "categorical")
    dt_cols = sum(1 for c in result.columns if c.dtype == "datetime")
    txt_cols = sum(1 for c in result.columns if c.dtype == "text")
    total_missing = sum(c.missing for c in result.columns)
    missing_pct = (total_missing / (result.num_rows * result.num_columns)) * 100 if result.num_rows > 0 else 0

    parts = [f"Dataset has {result.num_rows} rows and {result.num_columns} columns."]
    type_parts = []
    if num_cols:
        type_parts.append(f"{num_cols} numeric")
    if cat_cols:
        type_parts.append(f"{cat_cols} categorical")
    if dt_cols:
        type_parts.append(f"{dt_cols} datetime")
    if txt_cols:
        type_parts.append(f"{txt_cols} text")
    parts.append(f"Column types: {', '.join(type_parts)}.")
    parts.append(f"Overall missing rate: {missing_pct:.1f}%.")

    if result.correlation_matrix is not None and len(result.correlation_matrix) >= 2:
        corr = result.correlation_matrix
        np.fill_diagonal(corr.values, np.nan)
        max_corr = corr.abs().max().max()
        if not np.isnan(max_corr):
            parts.append(f"Strongest correlation between numeric columns: {max_corr:.2f}.")

    return " ".join(parts)


def analyze(
    df: pd.DataFrame,
    columns: Optional[List[str]] = None,
    max_categories: int = 20,
) -> AnalysisResult:
    target_cols = columns if columns else df.columns.tolist()
    col_stats = []

    for col in target_cols:
        series = df[col]
        dtype = classify_column(series, max_categories)
        count = len(series)
        missing = int(series.isna().sum())
        missing_pct = missing / count if count > 0 else 0.0
        unique = int(series.nunique())

        stats = ColumnStats(
            name=col,
            dtype=dtype,
            count=count,
            missing=missing,
            missing_pct=missing_pct,
            unique=unique,
        )

        if dtype == "numeric":
            clean = pd.to_numeric(series, errors="coerce")
            nums = compute_numeric_stats(clean)
            for k, v in nums.items():
                setattr(stats, k, v)
        elif dtype == "categorical":
            cats = compute_categorical_stats(series.astype(str))
            stats.top_values = cats["top_values"]
        # datetime and text: only basic info (count, missing, unique)

        col_stats.append(stats)

    correlation_matrix = compute_correlation(df)

    result = AnalysisResult(
        filename="",
        num_rows=len(df),
        num_columns=len(target_cols),
        columns=col_stats,
        correlation_matrix=correlation_matrix,
    )
    result.summary_text = generate_summary(result)
    return result
