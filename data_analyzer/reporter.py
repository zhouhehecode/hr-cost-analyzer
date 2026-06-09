"""HTML report generation using Jinja2."""

from pathlib import Path
from typing import Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

from data_analyzer.analyzer import AnalysisResult

TEMPLATE_DIR = Path(__file__).parent / "templates"


def _format_number(value, precision=2):
    if value is None:
        return "N/A"
    return f"{value:,.{precision}f}"


def _pct(value):
    if value is None:
        return "N/A"
    return f"{value * 100:.1f}%"


def generate_report(
    result: AnalysisResult,
    charts: dict[str, str],
    output_path: Path,
    title: Optional[str] = None,
) -> Path:
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=select_autoescape(["html"]),
    )
    env.filters["fmt"] = _format_number
    env.filters["pct"] = _pct

    template = env.get_template("report.html")
    report_title = title or "Data Analysis Report"

    scatter_charts = {k: v for k, v in charts.items() if k.startswith("scatter_")}

    html = template.render(
        title=report_title,
        result=result,
        charts=charts,
        scatter_charts=scatter_charts,
    )

    output_path = Path(output_path).resolve()
    output_path.write_text(html, encoding="utf-8")
    return output_path
