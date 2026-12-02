import math
import operator
from concurrent.futures import ThreadPoolExecutor

from qualifier.embeddings import embed
from qualifier.judge import judge
from qualifier.parser import parse_query

# ranking nudge: a company with a missing hard field sorts a little lower than an equally similar complete one
MISSING_PENALTY = 0.02

OPS = {">": operator.gt, ">=": operator.ge, "<": operator.lt, "<=": operator.le}


def _missing(v):
    return v is None or (isinstance(v, float) and math.isnan(v))


def gate(row, spec):
    """Checks the hard conditions. Returns (fails, missing): a missing field is not a fail."""
    checks = []
    if spec["countries"]:
        cc = row.address.get("country_code") if isinstance(row.address, dict) else None
        checks.append(("country", cc, lambda v: v in spec["countries"]))
    if spec["is_public"] is not None:
        checks.append(("is_public", row.is_public, lambda v: bool(v) == spec["is_public"]))
    for c in spec["numeric"]:
        checks.append((c["field"], getattr(row, c["field"]), lambda v, c=c: OPS[c["op"]](v, c["value"])))
    fails = [name for name, v, ok in checks if not _missing(v) and not ok(v)]
    missing = [name for name, v, ok in checks if _missing(v)]
    return fails, missing


def final_label(missing, judged):
    # a hard condition we couldn't confirm means it can't be a clear match
    return "partial" if missing and judged == "match" else judged


def qualify(query, df, vecs, max_judged=50, workers=2):
    """Returns the matching companies, best first, plus the parsed query and some counters."""
    spec = parse_query(query)
    gated = [(i, gate(r, spec)) for i, r in enumerate(df.itertuples())]
    passed = [(i, missing) for i, (fails, missing) in gated if not fails]

    # rank what passed by how close the company text is to the role, and judge only the top of that list
    sims = vecs @ embed([spec["role"]], "search_query: ")[0]
    passed.sort(key=lambda x: -(sims[x[0]] - MISSING_PENALTY * len(x[1])))
    to_judge = passed[:max_judged]

    with ThreadPoolExecutor(workers) as pool:
        verdicts = list(pool.map(lambda x: judge(query, spec, df.iloc[x[0]]), to_judge))

    results = []
    for (i, missing), v in zip(to_judge, verdicts):
        label = final_label(missing, v["label"])
        if label == "no":
            continue
        results.append({
            "id": df.id.iloc[i], "name": df.operational_name.iloc[i], "label": label,
            "reason": v["reason"], "field": v["field"], "missing": missing, "similarity": round(float(sims[i]), 3),
        })
    results.sort(key=lambda r: (r["label"] != "match", -r["similarity"]))
    stats = {"companies": len(df), "passed_gate": len(passed), "judged": len(to_judge),
             "rechecked": sum(v["rechecked"] for v in verdicts)}
    return results, spec, stats
