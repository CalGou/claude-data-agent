"""Tools the agent can call. Plain Python functions, no API calls, so they are easy to test."""

import pandas as pd

ALLOWED_AGGS = {"sum", "mean", "min", "max", "count"}


def _plain(value):
    """Convert numpy types to plain Python so json.dumps works."""
    return value.item() if hasattr(value, "item") else value


def describe_dataset(df: pd.DataFrame) -> dict:
    """Return column names, types, row count and a few sample rows."""
    return {
        "rows": len(df),
        "columns": {col: str(dtype) for col, dtype in df.dtypes.items()},
        "sample": df.head(3).to_dict(orient="records"),
    }


def query_dataset(df: pd.DataFrame, group_by: str | None = None,
                  column: str | None = None, agg: str = "count",
                  filter_column: str | None = None,
                  filter_value: str | None = None) -> dict:
    """Run a restricted query: optional equality filter, optional group-by, one aggregation.

    Deliberately structured (no eval / free-form code) so the model can't run arbitrary code.
    Raises ValueError for bad input; the agent loop turns that into an is_error tool_result.
    """
    if agg not in ALLOWED_AGGS:
        raise ValueError(f"agg must be one of {sorted(ALLOWED_AGGS)}, got '{agg}'")
    for name in (group_by, column, filter_column):
        if name is not None and name not in df.columns:
            raise ValueError(f"Unknown column '{name}'. Available: {list(df.columns)}")
    if agg != "count" and column is None:
        raise ValueError(f"agg '{agg}' needs a column")

    data = df
    if filter_column is not None:
        data = data[data[filter_column].astype(str) == str(filter_value)]

    target = column or data.columns[0]
    if group_by:
        result = data.groupby(group_by)[target].agg(agg)
        return {"result": {str(k): _plain(v) for k, v in result.items()}}
    return {"result": _plain(data[target].agg(agg))}

def compare_periods(df: pd.DataFrame, column: str, period_column: str,
                    period_a: str, period_b: str, group_by: str | None=None) -> dict:
    """Sum `column` in two periods (e.g. two years) and return the change and % change.

    Doing the arithmetic here, not in the model, means the % in the answer is computed, not guessed.
    """
    for name in (column, period_column, group_by):
        if name is not None and name not in df.columns:
            raise ValueError(f"Unknown column '{name}'. Available: {list(df.columns)}")
        if not pd.api.types.is_numeric_dtype(df[column]):
            raise ValueError(f"Column '{column}' is not numeric, so it can't be compared.")

        periods = df[period_column].astype(str)
        available = sorted(periods.unique())
        for period in (period_a, period_b):
            if str(period) not in available:
                raise ValueError(f"No rows where {period_column} = '{period}'. Available: {available}")

        def change(rows_a: pd.DataFrame, rows_b: pd.DataFrame) -> dict:
            a, b = _plain(rows_a[column].sum()), _plain(rows_b[column].sum())
            pct = round((b - a) / a * 100, 2) if a else None # None rather than divide by zero
            return {str(period_a): a, str(period_b): b, "change": b - a, "pct_change": pct}

        rows_a = df[periods == str(period_a)]
        rows_b = df[periods == str(period_b)]
        if group_by is None:
            return {"result": change(rows_a, rows_b)}
        groups = sorted(set(rows_a[group_by].astype(str)) | set(rows_b[group_by].astype(str)))
        return {"result": {g: change(rows_a[rows_a[group_by].astype(str) == g],
                                     rows_b[rows_b[group_by].astype(str) == g]) for g in groups}}


# JSON schemas sent to Claude. The descriptions matter: they are how the model decides when to call each tool.
TOOL_SCHEMAS = [
    {
        "name": "describe_dataset",
        "description": "Get the dataset's columns, their types, the row count and 3 sample rows. "
                       "Call this first if you don't know the column names.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "query_dataset",
        "description": "Aggregate the dataset. Optionally filter rows where filter_column equals filter_value, "
                       "optionally group by one column, then apply one aggregation (sum, mean, min, max, count) "
                       "to one column. Use exact column names from describe_dataset.",
        "input_schema": {
            "type": "object",
            "properties": {
                "group_by": {"type": "string", "description": "Column to group by (optional)."},
                "column": {"type": "string", "description": "Column to aggregate. Required unless agg is count."},
                "agg": {"type": "string", "enum": sorted(ALLOWED_AGGS)},
                "filter_column": {"type": "string", "description": "Column to filter on (optional)."},
                "filter_value": {"type": "string", "description": "Value filter_column must equal."},
            },
            "required": ["agg"],
        },
    },
    {
        "name": "compare_periods",
        "description": "Compare a numeric column between two periods (e.g. two years). Sums the column in each "
                       "period and returns both totals, the absolute change and the % change. Optionally "
                       "breaks the comparison down by one column. Use this for growth or % change questions "
                       "instead of working out percentages yourself.",
        "input_schema": {
            "type": "object",
            "properties": {
                "column": {"type": "string", "description": "Numeric column to sum, e.g. passengers."},
                "period_column": {"type": "string", "description": "Column holding the period, e.g. year."},
                "period_a": {"type": "string", "description": "Earlier period, e.g. 2023."},
                "period_b": {"type": "string", "description": "Later period, e.g. 2024."},
                "group_by": {"type": "string", "description": "Column to break the comparison down by (optional)."},
            },
            "required": ["column", "period_column", "period_a", "period_b"],
        },
    }
]

# Name -> function. The agent loop and the MCP server both dispatch through this one table,
# so adding a tool means: write the function, add its schema above, add it here.
TOOLS = {
    "describe_dataset": describe_dataset,
    "query_dataset": query_dataset,
    "compare_periods": compare_periods,
}