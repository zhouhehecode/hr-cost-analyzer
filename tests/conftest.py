import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def sample_df():
    np.random.seed(42)
    n = 50
    return pd.DataFrame({
        "age": np.random.normal(35, 10, n).clip(18, 65).astype(int),
        "salary": np.random.lognormal(10, 0.5, n).round(2),
        "score": np.random.uniform(0, 100, n).round(1),
        "city": np.random.choice(["Beijing", "Shanghai", "Shenzhen", "Guangzhou"], n),
        "dept": np.random.choice(["Eng", "Sales", "HR"], n),
        "rating": np.random.choice([1, 2, 3, 4, 5], n),
    })


@pytest.fixture
def csv_file(tmp_path, sample_df):
    p = tmp_path / "test.csv"
    sample_df.to_csv(p, index=False)
    return p


@pytest.fixture
def excel_file(tmp_path, sample_df):
    p = tmp_path / "test.xlsx"
    sample_df.to_excel(p, index=False)
    return p
