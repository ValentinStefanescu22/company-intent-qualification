"""Finds the companies that match a natural-language query.

    python solution.py "Pharmaceutical companies in Switzerland"
    python solution.py "..." --json
    python solution.py              # every query in evaluation/queries.json, saved to results/
"""
import argparse
import json
import time
from pathlib import Path

from qualifier import llm
from qualifier.data import load_companies
from qualifier.embeddings import company_vectors
from qualifier.pipeline import qualify


def run(query, df, vecs, max_judged):
    start, calls, asked = time.time(), llm.calls, llm.asked.copy()
    results, spec, stats = qualify(query, df, vecs, max_judged)
    # llm_requests is what the query costs; llm_calls only counts the ones not already in the cache
    stats.update(llm_requests=dict(llm.asked - asked), llm_calls=llm.calls - calls, seconds=round(time.time() - start, 1))
    return {"query": query, "spec": spec, "stats": stats, "results": results}


def show(out):
    spec = out["spec"]
    print(f"{out['query']}\n{out['stats']}\n")
    if spec["unverifiable"]:
        print(f"Can't be checked from company profiles: {', '.join(spec['unverifiable'])}\n")
    if spec["unchecked_regions"]:
        print(f"Location not filtered, region not known: {', '.join(spec['unchecked_regions'])}\n")
    for r in out["results"]:
        missing = f" (missing: {', '.join(r['missing'])})" if r["missing"] else ""
        print(f"{r['label']:7}  {r['name']}  [{r['id']}]{missing}\n         {r['reason']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("query", nargs="?", help="leave out to run every query in evaluation/queries.json")
    ap.add_argument("--data", default="data/companies.jsonl")
    ap.add_argument("--max-judged", type=int, default=50, help="most companies sent to the LLM judge")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    df = load_companies(args.data)
    vecs = company_vectors(df)

    if args.query is None:
        Path("results").mkdir(exist_ok=True)
        for q in json.loads(Path("evaluation/queries.json").read_text()):
            out = run(q["query"], df, vecs, args.max_judged)
            # these two only describe this run, which may have come from the cache
            del out["stats"]["llm_calls"], out["stats"]["seconds"]
            Path(f"results/{q['id']}.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))
            labels = [r["label"] for r in out["results"]]
            print(f"{q['id']}  {labels.count('match')} match, {labels.count('partial')} partial  {q['query']}")
        return

    out = run(args.query, df, vecs, args.max_judged)
    if args.json:
        print(json.dumps(out, indent=2, ensure_ascii=False))
    else:
        show(out)


if __name__ == "__main__":
    main()
