import pandas as pd
import pytest

from agent.tools import TOOL_SCHEMAS, TOOLS, compare_periods, describe_dataset, query_dataset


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


def test_compate_periods_total(df):
    # 2023: 10, 2024: 20 + 5 = 25 -> +15, +150%
    assert compare_periods(df, "passengers", "year", "2023", "2024") == {
        "result": {"2023": 10, "2024": 25, "change": 15, "pct_change": 150.0}}


def test_compare_periods_grouped(df):
    out = compare_periods(df, "passengers", "year", "2023", "2024", group_by="airport")["result"]
    assert out["A"]["pct_change"] == 100.0
    # B has no 2023 rows: its base is 0, so % change is None rather than a divide-by-zero
    assert out["B"] == {"2023": 0, "2024": 5, "change": 5, "pct_change": None}


def test_compare_periods_unknown_period_lists_available(df):
    with pytest.raises(ValueError, match=r"No rows where year = '1999'.*2023"):
        compare_periods(df, "passengers", "year", "1999", "2024")


def test_compare_periods_rejects_text_column(df):
    with pytest.raises(ValueError, match="not numeric"):
        compare_periods(df, "airport", "year", "2023", "2024")


def test_every_schema_has_a_function_and_vice_versa():
    assert {s["name"] for s in TOOL_SCHEMAS} == set(TOOLS)