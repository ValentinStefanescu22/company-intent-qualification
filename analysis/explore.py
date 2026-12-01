import ast
import json
from collections import Counter

import pandas as pd

rows = [json.loads(line) for line in open("data/companies.jsonl")]
df = pd.DataFrame(rows)


def parse(v):
    # stored as strings, not JSON
    if isinstance(v, str) and v.startswith(("{", "[")):
        return ast.literal_eval(v)
    return v


for col in ("address", "primary_naics", "secondary_naics"):
    df[col] = df[col].map(parse)

print(f"companies: {len(df)}\n")

print("== field coverage (non-empty %) ==")
for col in df.columns:
    filled = df[col].map(lambda v: v not in (None, "", [], {}) and not (isinstance(v, float) and pd.isna(v)))
    print(f"  {col:18s} {filled.mean():6.1%}")

df["country"] = df["address"].map(lambda a: (a or {}).get("country_code"))
df["naics2"] = df["primary_naics"].map(lambda n: (n or {}).get("code", "")[:2] or None)
df["naics_label"] = df["primary_naics"].map(lambda n: (n or {}).get("label"))

print("\n== countries ==")
print(df["country"].value_counts(dropna=False).head(25).to_string())

print("\n== primary NAICS sector (2-digit) ==")
print(df["naics2"].value_counts(dropna=False).to_string())

print("\n== top primary NAICS labels ==")
print(df["naics_label"].value_counts().head(25).to_string())

print("\n== numeric fields ==")
print(df[["year_founded", "employee_count", "revenue"]].describe().to_string())
print("\nis_public:", df["is_public"].value_counts(dropna=False).to_dict())

print("\n== business_model values ==")
print(Counter(x for lst in df["business_model"].dropna() for x in lst).most_common(20))

print("\n== description length (chars) ==")
print(df["description"].fillna("").str.len().describe().to_string())

# rough candidate counts for some of the example queries
print("\n== quick probes ==")
probes = {
    "RO": df.country == "ro", "FR": df.country == "fr", "CH": df.country == "ch", "US": df.country == "us",
    "DE": df.country == "de", "Scandinavia (se/no/dk)": df.country.isin(["se", "no", "dk"]),
    "public": df.is_public == True,  # noqa: E712
    "founded > 2018": df.year_founded > 2018,
    "employees > 1000": df.employee_count > 1000,
    "revenue > 50M": df.revenue > 50e6,
    "'shopify' in text": df.description.fillna("").str.contains("shopify", case=False),
}
for name, mask in probes.items():
    print(f"  {name:25s} {int(mask.sum())}")

df.to_pickle("data/companies.pkl")
