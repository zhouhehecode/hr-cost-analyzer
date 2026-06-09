"""Data Analyzer - CLI tool for statistical analysis and visualization."""

__version__ = "0.1.0"


class DataAnalyzerError(Exception):
    """Base exception for the data-analyzer package."""
    exit_code = 1


class FileReadError(DataAnalyzerError):
    """Raised when a file cannot be read."""
    exit_code = 2


class UnsupportedFormatError(DataAnalyzerError):
    """Raised when the file format is not supported."""
    exit_code = 3


class SheetNotFoundError(DataAnalyzerError):
    """Raised when the requested Excel sheet does not exist."""
    exit_code = 4


class AnalysisError(DataAnalyzerError):
    """Raised when analysis fails."""
    exit_code = 5
