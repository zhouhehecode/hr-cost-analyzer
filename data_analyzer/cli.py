"""CLI entry point with Click commands."""

import sys
from pathlib import Path

import click

from data_analyzer import __version__, DataAnalyzerError
from data_analyzer.reader import load_file


@click.group()
@click.version_option(__version__, prog_name="data-analyzer")
def main():
    """Data Analyzer - Statistical analysis and visualization for CSV and Excel files."""


@main.command()
@click.argument("file", type=click.Path(exists=True))
@click.option("--sheet", default=None, help="Excel sheet name or index.")
@click.option("--encoding", default=None, help="CSV file encoding (default: auto-detect).")
def info(file, sheet, encoding):
    """Print column names, types, and summary info from a data file."""
    try:
        df = load_file(file, sheet=sheet, encoding=encoding)
    except DataAnalyzerError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(e.exit_code)

    click.echo(f"\nColumns in {Path(file).name} ({len(df.columns)} columns, {len(df)} rows):\n")
    click.echo(f"  {'#':<4} {'Column Name':<25} {'Dtype':<15} {'Non-Null':<10} {'Unique':<10}")
    click.echo(f"  {'-' * 4} {'-' * 25} {'-' * 15} {'-' * 10} {'-' * 10}")

    for i, col in enumerate(df.columns, 1):
        dtype = str(df[col].dtype)
        non_null = df[col].count()
        unique = df[col].nunique()
        click.echo(f"  {i:<4} {col:<25} {dtype:<15} {non_null:<10} {unique:<10}")


@main.command()
@click.argument("file", type=click.Path(exists=True))
@click.option(
    "-c", "--columns", default=None,
    help="Comma-separated column names to analyze (default: all numeric + categorical)."
)
@click.option(
    "-o", "--output", default="report.html",
    type=click.Path(), help="Output HTML report path (default: report.html)."
)
@click.option(
    "--max-categories", default=20, show_default=True,
    help="Max unique values for treating a column as categorical."
)
@click.option(
    "--sample", type=int, default=None,
    help="Randomly sample N rows (useful for large files)."
)
@click.option(
    "--no-charts", is_flag=True, default=False,
    help="Skip chart generation (text-only summary to stdout)."
)
@click.option(
    "--sheet", default=None, help="Excel sheet name or index."
)
@click.option(
    "--encoding", default=None, help="CSV file encoding (default: auto-detect)."
)
@click.option(
    "--title", default=None, help="Custom report title (default: derived from filename)."
)
def analyze(file, columns, output, max_categories, sample, no_charts, sheet, encoding, title):
    """Analyze a data file and generate an HTML report."""
    click.echo(f"Loading {file}...")
    try:
        df = load_file(file, sheet=sheet, encoding=encoding, sample=sample)
    except DataAnalyzerError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(e.exit_code)

    click.echo(f"Loaded {len(df)} rows, {len(df.columns)} columns.")

    col_list = [c.strip() for c in columns.split(",")] if columns else None

    # Validate columns
    if col_list:
        missing = [c for c in col_list if c not in df.columns]
        if missing:
            click.echo(f"Error: columns not found: {', '.join(missing)}", err=True)
            click.echo(f"Available columns: {', '.join(df.columns)}", err=True)
            sys.exit(1)

    from data_analyzer.analyzer import analyze as run_analysis
    result = run_analysis(df, columns=col_list, max_categories=max_categories)

    # Print summary to console
    click.echo(f"\n{result.summary_text}\n")

    if no_charts:
        _print_text_summary(result)
        return

    click.echo("Generating charts...")
    from data_analyzer.visualizer import generate_all_charts
    charts = generate_all_charts(df, result, embed=True)

    click.echo("Rendering report...")
    from data_analyzer.reporter import generate_report
    output_path = generate_report(result, charts, Path(output), title=title)

    click.echo(f"\nReport generated: {output_path.resolve()}")


def _print_text_summary(result):
    """Print a text-only summary when --no-charts is used."""
    for col in result.columns:
        click.echo(f"\n{'=' * 60}")
        click.echo(f"  {col.name} ({col.dtype})")
        click.echo(f"{'=' * 60}")
        click.echo(f"  Count: {col.count}  Missing: {col.missing} ({col.missing_pct:.1%})  Unique: {col.unique}")
        if col.dtype == "numeric":
            click.echo(f"  Mean: {col.mean:.4f}  Median: {col.median:.4f}  Std: {col.std:.4f}")
            click.echo(f"  Min: {col.min:.4f}  Max: {col.max:.4f}")
            click.echo(f"  Q25: {col.q25:.4f}  Q75: {col.q75:.4f}")
            if col.skewness is not None:
                click.echo(f"  Skewness: {col.skewness:.4f}  Kurtosis: {col.kurtosis:.4f}")
        elif col.dtype == "categorical" and col.top_values:
            click.echo("  Top values:")
            for val, count in col.top_values[:10]:
                click.echo(f"    {val}: {count}")
