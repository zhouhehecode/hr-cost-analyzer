from pathlib import Path

from data_analyzer.analyzer import analyze
from data_analyzer.reporter import generate_report
from data_analyzer.visualizer import generate_all_charts


def test_generate_report(sample_df, tmp_path):
    result = analyze(sample_df)
    charts = generate_all_charts(sample_df, result)
    output = tmp_path / "report.html"
    out_path = generate_report(result, charts, output, title="Test Report")
    assert out_path.exists()
    html = out_path.read_text()
    assert "Test Report" in html
    assert "age" in html
    assert "salary" in html
    assert "data:image/png;base64," in html
