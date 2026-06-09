import pytest

from data_analyzer import FileReadError, UnsupportedFormatError
from data_analyzer.reader import detect_type, load_file, read_csv_safe


def test_detect_type_csv():
    from pathlib import Path
    assert detect_type(Path("data.csv")) == "csv"


def test_detect_type_excel():
    from pathlib import Path
    assert detect_type(Path("data.xlsx")) == "excel"
    assert detect_type(Path("data.xls")) == "excel"


def test_detect_type_unsupported():
    from pathlib import Path
    with pytest.raises(UnsupportedFormatError):
        detect_type(Path("data.json"))


def test_read_csv_safe(csv_file):
    df = read_csv_safe(csv_file)
    assert len(df) == 50
    assert list(df.columns) == ["age", "salary", "score", "city", "dept", "rating"]


def test_read_csv_safe_encoding(csv_file):
    df = read_csv_safe(csv_file, encoding="utf-8")
    assert len(df) == 50


def test_read_csv_safe_bad_encoding(csv_file):
    with pytest.raises(FileReadError):
        read_csv_safe(csv_file, encoding="invalid-encoding-xyz")


def test_load_file_csv(csv_file):
    df = load_file(str(csv_file))
    assert len(df) == 50


def test_load_file_excel(excel_file):
    df = load_file(str(excel_file))
    assert len(df) == 50


def test_load_file_not_found():
    with pytest.raises(FileReadError, match="File not found"):
        load_file("/nonexistent/file.csv")


def test_load_file_with_sample(csv_file):
    df = load_file(str(csv_file), sample=10)
    assert len(df) == 10
