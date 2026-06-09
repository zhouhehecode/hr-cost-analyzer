# Data Analyzer

CLI tool for quick statistical analysis and visualization of CSV and Excel data. Generates self-contained HTML reports with charts.

## Installation

```bash
cd data-analyzer
python3 -m venv venv
source venv/bin/activate
pip install -e .
```

## Usage

### Preview file columns

```bash
data-analyzer info sales_data.csv
data-analyzer info data.xlsx --sheet "Sheet2"
```

### Generate analysis report

```bash
# Analyze all columns
data-analyzer analyze sales.csv -o report.html

# Analyze specific columns
data-analyzer analyze sales.csv -c "price,quantity,region" -o report.html

# Text-only summary (no charts)
data-analyzer analyze sales.csv --no-charts

# Sample large files
data-analyzer analyze big_data.csv --sample 1000

# Custom report title
data-analyzer analyze sales.csv --title "Q3 Sales Analysis"
```

### Options for `analyze`

| Option | Description | Default |
|--------|-------------|---------|
| `-c, --columns` | Comma-separated column names | All columns |
| `-o, --output` | Output HTML path | `report.html` |
| `--max-categories` | Max unique values for categorical detection | 20 |
| `--sample` | Randomly sample N rows | None |
| `--no-charts` | Skip chart generation | False |
| `--sheet` | Excel sheet name/index | First sheet |
| `--encoding` | CSV encoding | Auto-detect |
| `--title` | Custom report title | Filename |

## Output

A single self-contained HTML file with:
- Summary statistics (mean, median, std, quartiles, etc.)
- Histograms and box plots for numeric columns
- Bar charts for categorical columns
- Correlation heatmap
- Scatter plots for top correlated pairs

Charts are embedded as base64, so the HTML file can be shared and opened in any browser.

## Supported formats

- CSV (.csv)
- Excel (.xlsx)
- Legacy .xls (limited support — convert to .xlsx or .csv)

## Requirements

Python 3.9+
