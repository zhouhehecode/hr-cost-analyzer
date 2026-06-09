"""File reader for CSV and Excel files with encoding fallback."""

from pathlib import Path
from typing import Optional, Union

import pandas as pd

from data_analyzer import FileReadError, SheetNotFoundError, UnsupportedFormatError


def detect_type(path: Path) -> str:
    ext = path.suffix.lower()
    if ext == ".csv":
        return "csv"
    if ext in (".xlsx", ".xls"):
        return "excel"
    raise UnsupportedFormatError(
        f"Unsupported file format: '{ext}'. Supported formats: .csv, .xlsx, .xls"
    )


def read_csv_safe(path: Path, encoding: Optional[str] = None) -> pd.DataFrame:
    if encoding:
        try:
            return pd.read_csv(path, encoding=encoding)
        except (UnicodeDecodeError, LookupError) as e:
            raise FileReadError(f"Failed to read '{path}' with encoding '{encoding}': {e}") from e

    for enc in ("utf-8", "latin-1", "cp1252"):
        try:
            return pd.read_csv(path, encoding=enc)
        except UnicodeDecodeError:
            continue
    raise FileReadError(
        f"Could not determine encoding for '{path}'. "
        "Try specifying one with --encoding."
    )


def read_excel_safe(
    path: Path, sheet: Union[str, int, None] = None
) -> pd.DataFrame:
    try:
        xl = pd.ExcelFile(path)
    except Exception as e:
        raise FileReadError(f"Failed to open Excel file '{path}': {e}") from e

    sheets = xl.sheet_names

    if sheet is not None:
        if isinstance(sheet, str) and sheet not in sheets:
            raise SheetNotFoundError(
                f"Sheet '{sheet}' not found. Available sheets: {', '.join(sheets)}"
            )
        if isinstance(sheet, int):
            if sheet < 0 or sheet >= len(sheets):
                raise SheetNotFoundError(
                    f"Sheet index {sheet} out of range. "
                    f"Available indices: 0-{len(sheets) - 1} ({', '.join(sheets)})"
                )
            sheet = sheets[sheet]
    else:
        sheet = sheets[0]

    try:
        df = pd.read_excel(path, sheet_name=sheet)
    except Exception as e:
        raise FileReadError(f"Failed to read sheet '{sheet}' from '{path}': {e}") from e

    if df.empty:
        raise FileReadError(f"File '{path}' contains no data.")
    return df


def load_file(
    path: Union[str, Path],
    sheet: Union[str, int, None] = None,
    encoding: Optional[str] = None,
    sample: Optional[int] = None,
) -> pd.DataFrame:
    p = Path(path).expanduser().resolve()
    if not p.exists():
        raise FileReadError(f"File not found: '{p}'")
    if not p.is_file():
        raise FileReadError(f"Path is not a file: '{p}'")

    file_type = detect_type(p)

    if file_type == "csv":
        df = read_csv_safe(p, encoding=encoding)
    else:
        if p.suffix.lower() == ".xls" and file_type == "excel":
            try:
                df = read_excel_safe(p, sheet=sheet)
            except FileReadError:
                raise FileReadError(
                    "Legacy .xls format is not fully supported. "
                    "Please convert the file to .xlsx or .csv first."
                )
        else:
            df = read_excel_safe(p, sheet=sheet)

    if sample and sample < len(df):
        df = df.sample(n=sample, random_state=42)

    return df
