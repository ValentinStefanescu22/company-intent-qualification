import ast

import pandas as pd

# stored as strings like "{'country_code': 'ro'}", not as JSON
DICT_FIELDS = ("address", "primary_naics", "secondary_naics")


def _parse(value):
    if isinstance(value, str) and value.startswith(("{", "[")):
        try:
            return ast.literal_eval(value)
        except (ValueError, SyntaxError):
            return None
    return value


def load_companies(path="data/companies.jsonl"):
    df = pd.read_json(path, lines=True)
    # only exact copies: 38 rows have no website, and Rompetrol shows up under both .ro and .com
    df = df[~df.astype(str).duplicated()].reset_index(drop=True)
    for col in DICT_FIELDS:
        if col in df:
            df[col] = df[col].map(_parse)
    # website is the natural key; 38 companies have none, so fall back to the name
    df["id"] = df.website.fillna(df.operational_name)
    if df.id.isna().any() or df.id.duplicated().any():
        raise ValueError("company id (website or name) is missing or not unique")
    return df
