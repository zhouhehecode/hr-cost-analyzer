import numpy as np
import pandas as pd

from data_analyzer.analyzer import (
    AnalysisResult,
    ColumnStats,
    analyze,
    classify_column,
    compute_categorical_stats,
    compute_correlation,
    compute_numeric_stats,
    generate_summary,
)


def test_classify_column_numeric():
    s = pd.Series([1.0, 2.5, 3.7, 4.0, 5.2, 6.1, 7.8, 8.0, 9.3, 10.0, 11.5, 12.0,
                   13.1, 14.0, 15.5, 16.0, 17.2, 18.0, 19.7, 20.0, 21.3])
    assert classify_column(s, max_categories=20) == "numeric"


def test_classify_column_categorical_from_numeric():
    s = pd.Series([1, 2, 3, 1, 2, 3, 1, 2, 3, 1])
    assert classify_column(s, max_categories=20) == "categorical"


def test_classify_column_categorical_string():
    s = pd.Series(["a", "b", "c", "a", "b"])
    assert classify_column(s, max_categories=20) == "categorical"


def test_classify_column_text():
    s = pd.Series(["long text " + str(i) for i in range(100)])
    assert classify_column(s, max_categories=20) == "text"


def test_compute_numeric_stats():
    s = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
    stats = compute_numeric_stats(s)
    assert stats["mean"] == 3.0
    assert stats["median"] == 3.0
    assert stats["min"] == 1.0
    assert stats["max"] == 5.0
    assert stats["q25"] == 2.0
    assert stats["q75"] == 4.0


def test_compute_numeric_stats_empty():
    s = pd.Series([np.nan, np.nan])
    stats = compute_numeric_stats(s)
    assert stats == {}


def test_compute_categorical_stats():
    s = pd.Series(["a", "a", "b", "c", "a", "b", "b", "b"])
    stats = compute_categorical_stats(s)
    top = stats["top_values"]
    assert top[0] == ("b", 4)
    assert top[1] == ("a", 3)


def test_compute_correlation(sample_df):
    corr = compute_correlation(sample_df)
    assert corr is not None
    assert "age" in corr.columns
    assert "salary" in corr.columns


def test_compute_correlation_single_numeric():
    df = pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]})
    corr = compute_correlation(df)
    assert corr is None


def test_analyze(sample_df):
    result = analyze(sample_df)
    assert isinstance(result, AnalysisResult)
    assert result.num_rows == 50
    assert len(result.columns) == 6
    assert result.correlation_matrix is not None
    assert len(result.summary_text) > 0


def test_analyze_selected_columns(sample_df):
    result = analyze(sample_df, columns=["age", "salary"])
    assert len(result.columns) == 2
    assert {c.name for c in result.columns} == {"age", "salary"}


def test_generate_summary(sample_df):
    result = analyze(sample_df)
    s = generate_summary(result)
    assert "50 rows" in s
    assert "6 columns" in s
