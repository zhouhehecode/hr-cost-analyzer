from data_analyzer.analyzer import analyze
from data_analyzer.visualizer import (
    bar_chart,
    box_plot,
    correlation_heatmap,
    generate_all_charts,
    histogram,
    scatter_plot,
)


def test_histogram(sample_df):
    img = histogram(sample_df["age"], "age")
    assert isinstance(img, str)
    assert len(img) > 100


def test_box_plot(sample_df):
    img = box_plot(sample_df["salary"], "salary")
    assert isinstance(img, str)
    assert len(img) > 100


def test_bar_chart(sample_df):
    img = bar_chart(sample_df["city"], "city")
    assert isinstance(img, str)
    assert len(img) > 100


def test_correlation_heatmap(sample_df):
    corr = sample_df[["age", "salary", "score"]].corr()
    img = correlation_heatmap(corr)
    assert isinstance(img, str)
    assert len(img) > 100


def test_scatter_plot(sample_df):
    img = scatter_plot(sample_df, "age", "salary", 0.5)
    assert isinstance(img, str)
    assert len(img) > 100


def test_generate_all_charts(sample_df):
    result = analyze(sample_df)
    charts = generate_all_charts(sample_df, result, embed=True)
    assert len(charts) > 0
    for v in charts.values():
        assert isinstance(v, str)
        assert len(v) > 100
