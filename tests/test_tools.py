import pandas as pd
import pytest

from agent.tools import describe_dataset, query_dataset


@pytest.fixture
def df():
    return pd.DataFrame({"airport": ["A", "A", "B"], "year": [2023, 2024, 2024], "passengers": [10, 20, 5]})


def test_describe_reports_rows_and_columns(df):
    out = describe_dataset(df)
    assert out["rows"] == 3
    assert set(out["columns"]) == {"airport", "year", "passengers"}


def test_group_by_sum(df):
    assert query_dataset(df, group_by="airport", column="passengers", agg="sum") == {"result": {"A": 30, "B": 5}}


def test_filter_then_sum(df):
    # filter_value arrives from the model as a string, even for numeric columns
    assert query_dataset(df, column="passengers", agg="sum", filter_column="year", filter_value="2024") == {"result": 25}


def test_unknown_column_raises(df):
    with pytest.raises(ValueError, match="Unknown column"):
        query_dataset(df, column="nope", agg="sum")


def test_disallowed_agg_raises(df):
    with pytest.raises(ValueError, match="agg must be one of"):
        query_dataset(df, column="passengers", agg="drop_table")