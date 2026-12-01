"""Prints the four cheap signals side by side for three example queries.

The query specs are hand-written for now, since there is no query parser yet.
"""
import pandas as pd

from qualifier.data import load_companies
from qualifier.embeddings import company_vectors, embed

df = load_companies()
df["country"] = df.address.map(lambda a: (a or {}).get("country_code"))
df["naics_label"] = df.primary_naics.map(lambda n: (n or {}).get("label"))

SPECS = {
    "Pharmaceutical companies in Switzerland": dict(
        countries={"ch"},
        naics=("3254",),
        role="pharmaceutical company that develops or manufactures drugs and medicines",
        keywords=["pharma", "drug", "medicine"],
    ),
    "Logistic companies in Romania": dict(
        countries={"ro"},
        naics=("48", "49"),
        role="logistics company providing freight transport, forwarding, shipping, warehousing and distribution services",
        keywords=["logistic", "freight", "transport", "warehous", "shipping"],
    ),
    "Companies that could supply packaging materials for a direct-to-consumer cosmetics brand": dict(
        countries=None,
        naics=("3222", "32616", "326199", "327213", "332431"),
        role="manufacturer or supplier of packaging materials such as bottles, jars, tubes, containers and boxes",
        keywords=["packag", "bottle", "container", "jar"],
    ),
}


doc_vecs = company_vectors(df)

text_lower = (df.description.fillna("") + " " + df.core_offerings.astype(str)).str.lower()
pd.set_option("display.width", 220)
pd.set_option("display.max_colwidth", 48)

for query, spec in SPECS.items():
    print("\n" + "=" * 100 + f"\nQUERY: {query}\n" + "=" * 100)

    # signal 1: field gate
    gate = df.country.isin(spec["countries"]) if spec["countries"] else pd.Series(True, index=df.index)
    # signal 2: industry code
    naics_yes = df.primary_naics.map(lambda n: (n or {}).get("code", "").startswith(spec["naics"]))
    # signal 3: embedding similarity, for the raw query and for the role description
    sim_raw = doc_vecs @ embed([query], "search_query: ")[0]
    sim_role = doc_vecs @ embed([spec["role"]], "search_query: ")[0]
    # signal 4: keyword hits
    kw = text_lower.map(lambda t: sum(k in t for k in spec["keywords"]))

    t = pd.DataFrame({
        "company": df.operational_name, "naics_label": df.naics_label,
        "naics": naics_yes.map({True: "YES", False: "no"}), "emb": sim_role.round(3),
        "kw": kw, "emb_raw": sim_raw.round(3),
    })[gate]
    print(f"{gate.sum()} of {len(df)} companies pass the field gate\n")

    # "high" = top 25% within this query; raw scores don't compare across queries
    emb_high = t.emb >= t.emb.quantile(0.75)
    votes = (t.naics == "YES").astype(int) + emb_high.astype(int) + (t.kw > 0).astype(int)
    t["verdict"] = votes.map({3: "all agree YES", 0: "all agree no"}).fillna("MIXED")
    t = t.sort_values("emb", ascending=False)
    print(t.drop(columns="emb_raw").head(25).to_string(index=False))
    print("\nverdict counts:", t.verdict.value_counts().to_dict())

    print("\nTop 8 by embedding of the RAW query (no parser):")
    print(t.sort_values("emb_raw", ascending=False)[["company", "naics_label", "emb_raw"]].head(8).to_string(index=False))
